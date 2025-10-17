from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Dict, List, Set, Tuple

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from .base import BaseScraper, ScrapeContext


DEFAULT_SFC_BASE = "https://apps.sfc.hk/publicregWeb"


class SFCLicenseesScraper(BaseScraper):
    key = "sfc_licensees"
    description = "SFC licensees (counts by RA type)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        d = f.isoformat()

        if ctx.mock:
            rows = [
                {"date": d, "type": "Type 1 - Dealing in securities", "licensees": 16700, "firms": 2300},
                {"date": d, "type": "Type 9 - Asset management", "licensees": 11500, "firms": 1400},
            ]
            print(f"[{self.key}] [mock] Generated {len(rows)} rows for {f}..{t}")
            out = self.write_csv(ctx, f"sfc_licensees_{d}.csv", rows)
            return [out]

        print(f"[{self.key}] Live mode: aggregating unique active licensees and firms by RA for {f}..{t}")

        # RA type mapping per SFC
        ra_map: Dict[int, str] = {
            1: "Dealing in securities",
            2: "Dealing in futures contracts",
            3: "Leveraged foreign exchange trading",
            4: "Advising on securities",
            5: "Advising on futures contracts",
            6: "Advising on corporate finance",
            7: "Providing automated trading services",
            8: "Securities margin financing",
            9: "Asset management",
            10: "Providing credit rating services",
        }

        rows: List[Dict[str, object]] = []

        # Query the SFC public register JSON endpoint and aggregate unique cerefs.
        def count_unique(ra: int, role_type: str) -> int:
            cerefs: Set[str] = set()
            for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
                items = self._sfc_search_items(ra, role_type, ch)
                for it in items:
                    cer = str(it.get("ceref") or "").strip()
                    if cer:
                        cerefs.add(cer)
            return len(cerefs)

        for ra, desc in ra_map.items():
            try:
                indiv = count_unique(ra, "individual")  # people
                corp = count_unique(ra, "corporation")  # firms (LCs and RIs)
                rows.append({
                    "date": d,
                    "type": f"Type {ra} - {desc}",
                    "licensees": indiv,
                    "firms": corp,
                })
                print(f"[{self.key}] RA{ra}: licensees={indiv} firms={corp}")
            except Exception as e:
                print(f"[{self.key}] RA{ra} fetch failed: {e}")

        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"sfc_licensees_{d}.csv", rows)
        return [out]

    @retry(wait=wait_exponential(multiplier=0.5, min=0.5, max=8), stop=stop_after_attempt(4))
    def _sfc_search_items(self, ra_type: int, role_type: str, letter: str) -> List[Dict[str, object]]:
        # Returns the 'items' array for the given search; we request a very large limit to avoid pagination.
        url = f"{DEFAULT_SFC_BASE}/searchByRaJson"
        # SFC expects form-encoded body
        data = {
            "licstatus": "active",
            "ratype": str(ra_type),
            "roleType": role_type,
            "nameStartLetter": letter,
            "page": "1",
            "start": "0",
            "limit": "99999",
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Origin": DEFAULT_SFC_BASE,
            "Referer": f"{DEFAULT_SFC_BASE}/",
            "User-Agent": "Mozilla/5.0 (compatible; WebbSiteScraper/1.0; +https://webb-site.com)",
        }
        with httpx.Client(timeout=30) as client:
            r = client.post(url, data=data, headers=headers)
            r.raise_for_status()
            js = r.json()
            items = js.get("items") or []
            if not isinstance(items, list):
                return []
            return items
