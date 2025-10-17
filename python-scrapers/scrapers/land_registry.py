from __future__ import annotations

from datetime import date
import httpx
from typing import List
from pathlib import Path

from .base import BaseScraper, ScrapeContext


class LandRegistryScraper(BaseScraper):
    key = "land_registry"
    description = "HK Land Registry transactions (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if ctx.mock:
            d = f.isoformat()
            rows = [
                {"date": d, "district": "Kowloon", "property_type": "Residential", "count": 1200, "value_hkd_mn": 15000.0},
                {"date": d, "district": "Hong Kong Island", "property_type": "Residential", "count": 900, "value_hkd_mn": 18000.0},
            ]
        else:
            print(f"[{self.key}] Live mode {f}..{t}")
            y = f.year
            m = f.month
            url = f"https://www.landreg.gov.hk/datagovhk/{y}{m:02d}_data.json"
            rows = []
            try:
                with httpx.Client(timeout=30.0) as client:
                    r = client.get(url)
                    r.raise_for_status()
                    data = r.json() or []
                    # Assume the JSON is a list of monthly aggregates; map minimally
                    for item in data if isinstance(data, list) else []:
                        rows.append({
                            "date": f.strftime("%Y-%m"),
                            "district": item.get("District", ""),
                            "property_type": item.get("PropertyType", ""),
                            "count": int(item.get("NoOfAssignments") or 0),
                            "value_hkd_mn": float(item.get("ConsiderationHKDmn") or 0.0),
                        })
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    print(f"[{self.key}] {url} -> 404 (no data for month)")
                else:
                    print(f"[{self.key}] HTTP error {e.response.status_code} for {url}")
            except Exception as ex:
                print(f"[{self.key}] Live fetch failed: {ex}")
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"land_registry_{f.strftime('%Y-%m')}.csv", rows)
        return [out]
