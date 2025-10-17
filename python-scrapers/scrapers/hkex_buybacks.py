from __future__ import annotations

from datetime import date, timedelta
import os
from pathlib import Path
from typing import List, Optional, Tuple

import httpx
import pandas as pd

from .base import BaseScraper, ScrapeContext


class HKEXBuybacksScraper(BaseScraper):
    key = "hkex_buybacks"
    description = "HKEX daily buybacks (live via XLS when configured, else mock)"

    MB_ENV = "WEBB_MB_BUYBACKS_BASEURL"  # e.g. https://example/hkex/mb/
    GEM_ENV = "WEBB_GEM_BUYBACKS_BASEURL"  # e.g. https://example/hkex/gem/

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        rows = []
        if ctx.mock:
            # Mock rows resemble legacy output used by buybacks.asp
            d = f
            while d <= t:
                rows.append(
                    {
                        "effDate": d.isoformat(),
                        "stockCode": 1234,
                        "issueID": "",
                        "shares": 100000,
                        "value": 250000.0,
                        "currency": "HKD",
                        "method": "Exchange",
                    }
                )
                d += timedelta(days=1)
        else:
            print(f"[hkex_buybacks] Live mode from {f} to {t}")
            live_rows = self._run_live(f, t)
            print(f"[hkex_buybacks] Parsed total {len(live_rows)} rows from live files")
            rows.extend(live_rows)

        out = self.write_csv(ctx, "hkex_buybacks.csv", rows)
        return [out]

    def _run_live(self, f: date, t: date) -> List[dict]:
        mb_base = os.environ.get(self.MB_ENV) or None
        gem_base = os.environ.get(self.GEM_ENV) or None
        # Provide sensible defaults when not configured explicitly.
        # Both Main Board and GEM reports are served under the same documents path.
        default_documents_base = "https://www3.hkexnews.hk/reports/sharerepur/documents"
        if not mb_base:
            mb_base = default_documents_base
        if not gem_base:
            gem_base = default_documents_base
        print(f"[hkex_buybacks] MB base: {mb_base}")
        print(f"[hkex_buybacks] GEM base: {gem_base}")
        # At least one base will be present due to defaults above

        all_rows: List[dict] = []
        d = f
        while d <= t:
            ymd = d.strftime("%Y%m%d")
            # MB file: SRRPTYYYYMMDD.xls; GEM file: SRGemRptYYYYMMDD.xls (per legacy)
            targets: List[Tuple[str, str]] = []
            if mb_base:
                mb_url = f"{mb_base.rstrip('/')}/SRRPT{ymd}.xls"
                targets.append(("MB", mb_url))
            if gem_base:
                gem_url = f"{gem_base.rstrip('/')}/SRGemRpt{ymd}.xls"
                targets.append(("GEM", gem_url))
            for board, url in targets:
                try:
                    print(f"[hkex_buybacks] Fetching {board} {url}")
                    content = self._fetch(url)
                except httpx.HTTPStatusError as e:
                    # 404 is common when there is no report for that day
                    if e.response.status_code == 404:
                        print(f"[hkex_buybacks] {url} -> 404 (no report)")
                        continue
                    print(f"[hkex_buybacks] {url} -> HTTP {e.response.status_code}")
                    # Other HTTP errors: skip but continue
                    continue
                except Exception as ex:
                    print(f"[hkex_buybacks] {url} -> fetch error: {ex}")
                    # Network or other errors: continue to next
                    continue

                try:
                    parsed = self._parse_xls(content, target_date=d)
                    print(f"[hkex_buybacks] Parsed {len(parsed)} rows from {url}")
                    for r in parsed:
                        r["board"] = board
                    all_rows.extend(parsed)
                except Exception as ex:
                    # Parsing failure: continue but don't crash entire run
                    print(f"[hkex_buybacks] Parse failed for {url}: {ex}")
                    continue
            d += timedelta(days=1)

        return all_rows

    def _fetch(self, url: str) -> bytes:
        # Basic GET with a desktop UA and short timeout
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
            "Accept": "application/vnd.ms-excel,application/octet-stream,*/*",
        }
        with httpx.Client(timeout=30.0, headers=headers) as client:
            r = client.get(url)
            r.raise_for_status()
            return r.content

    def _parse_xls(self, content: bytes, target_date: date) -> List[dict]:
        # Use pandas to read the first sheet; engine 'xlrd' supports legacy .xls (requires xlrd>=2.0.1 with pandas>=2.0)
        # We avoid guessing header row: scan for the header line containing 'Company' then map columns.
        import io

        df = pd.read_excel(io.BytesIO(content), engine="xlrd", header=None)
        # Find header row: the one that contains 'Company' text in any cell
        header_row_idx: Optional[int] = None
        for idx, row in df.iterrows():
            if row.astype(str).str.contains("Company", case=False, na=False).any():
                header_row_idx = idx
                break
        if header_row_idx is None:
            # Fallback: assume row 0 is header
            header_row_idx = 0

        header = df.iloc[header_row_idx].astype(str).fillna("")
        # Build name->index map
        def find_col(sub: str) -> Optional[int]:
            hits = [i for i, v in enumerate(header) if sub.lower() in v.lower()]
            return hits[0] if hits else None

        stock_col = find_col("Stock")
        date_col = find_col("Trading date") or find_col("Date")
        num_col = find_col("purchased") or find_col("No.")
        highest_col = find_col("highest") or find_col("Average")
        value_col = find_col("Total paid") or find_col("Aggregate price")
        method_col = find_col("Method")

        # Data begins on next row after header
        data = df.iloc[header_row_idx + 1 :].reset_index(drop=True)

        out: List[dict] = []
        for _, row in data.iterrows():
            # Terminator row
            joined = " ".join(str(v) for v in row.tolist())
            if "End of Report" in joined:
                break

            # Extract fields
            try:
                stock_code_raw = str(row[stock_col]) if stock_col is not None else ""
                stock_code_raw = stock_code_raw.strip().split(".")[0]
                if not stock_code_raw.isdigit():
                    continue
                stock_code = int(stock_code_raw)

                shares_raw = str(row[num_col]) if num_col is not None else ""
                shares_raw = shares_raw.replace(",", "").strip()
                if not shares_raw or not shares_raw.replace(".", "", 1).isdigit():
                    continue
                shares = int(float(shares_raw))

                eff_date = target_date.isoformat()

                # Value/currency parsing
                value_cell = str(row[value_col]) if value_col is not None else ""
                value, currency = self._parse_value_or_avg(value_cell)
                if value is None:
                    # fallback to highest price * shares
                    hp_cell = str(row[highest_col]) if highest_col is not None else ""
                    hp, currency = self._parse_value_or_avg(hp_cell)
                    if hp is not None:
                        value = hp * shares
                if value is None:
                    # Still unknown
                    value = 0.0
                    currency = currency or ""

                method = str(row[method_col]).strip() if method_col is not None else ""
                if method.endswith(")") and "(" in method:
                    method = method[: method.rfind("(")].strip()

                out.append(
                    {
                        "effDate": eff_date,
                        "stockCode": stock_code,
                        "issueID": "",
                        "shares": shares,
                        "value": float(value),
                        "currency": currency or "",
                        "method": method or "",
                    }
                )
            except Exception:
                # Skip problematic row but continue
                continue

        return out

    def _parse_value_or_avg(self, cell: str) -> Tuple[Optional[float], Optional[str]]:
        s = (cell or "").strip()
        if not s or s == "-":
            return None, None
        # Expect formats like "HKD 1,234.56" or "USD 12.34"
        parts = s.split()
        if len(parts) >= 2 and len(parts[0]) in (3, 4):
            curr = parts[0][:3]
            try:
                val = float(parts[1].replace(",", ""))
                return val, curr
            except ValueError:
                return None, curr
        # Fallback if number only
        try:
            return float(s.replace(",", "")), None
        except ValueError:
            return None, None
