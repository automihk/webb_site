from __future__ import annotations

from datetime import date, timedelta
import os
import httpx
from typing import List

from .base import BaseScraper, ScrapeContext


class ListingsQuotesScraper(BaseScraper):
    key = "listings_quotes"
    description = "HKEX listings and quotes (mock daily OHLCV)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        rows = []
        if ctx.mock:
            d = f
            while d <= t:
                rows.append({
                    "date": d.isoformat(),
                    "issueID": 99999,
                    "stockCode": 1234,
                    "open": 5.00,
                    "high": 5.20,
                    "low": 4.95,
                    "close": 5.12,
                    "volume": 1200000,
                    "turnover": 6120000.0,
                })
                d += timedelta(days=1)
        else:
            print(f"[{self.key}] Live mode {f}..{t}")
            # Minimal live: fetch a single equity quote using hkexwidget endpoint (historical aggregation TBD)
            q_code = os.environ.get("WEBB_QUOTE_CODE", "0005")  # e.g., HSBC
            params = {
                "lang": "en",
                "qid": "1",
                "token": "",
                "stockcode": q_code,
            }
            url = "https://www1.hkex.com.hk/hkexwidget/data/getequityquote"
            try:
                headers = {
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17 Safari/605.1.15",
                    "Accept": "application/json, text/javascript, */*; q=0.01",
                    "Referer": "https://www.hkex.com.hk/Market-Data/Securities-Prices/Equities?sc_lang=en",
                }
                with httpx.Client(timeout=20.0, headers=headers) as client:
                    r = client.get(url, params=params)
                    r.raise_for_status()
                    j = r.json()
                    data = (j.get("data") or {}).get("quote") or {}
                    if data:
                        rows.append({
                            "date": f.isoformat(),
                            "issueID": "",
                            "stockCode": q_code,
                            "open": float(data.get("op")) if data.get("op") else 0.0,
                            "high": float(data.get("hi")) if data.get("hi") else 0.0,
                            "low": float(data.get("lo")) if data.get("lo") else 0.0,
                            "close": float(data.get("np")) if data.get("np") else 0.0,
                            "volume": int(data.get("vo") or 0),
                            "turnover": float(data.get("tv") or 0.0),
                        })
            except Exception as ex:
                print(f"[{self.key}] Live fetch failed: {ex}")
            if not rows:
                print(f"[{self.key}] No live quote data returned")
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "quotes_daily.csv", rows)
        return [out]
