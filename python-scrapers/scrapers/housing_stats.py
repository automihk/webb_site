from __future__ import annotations

from datetime import date
import httpx
from typing import List
from pathlib import Path

from .base import BaseScraper, ScrapeContext


class HousingStatsScraper(BaseScraper):
    key = "housing_stats"
    description = "HK housing statistics (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if ctx.mock:
            m = f.strftime("%Y-%m")
            rows = [{"month": m, "private_starts": 1200, "private_completions": 900, "public_completions": 1100}]
        else:
            print(f"[{self.key}] Live mode {f}..{t}")
            # HA PSI dataset segments ha_prhs_a..ha_prhs_r (VB: ha_prhs_`<letter>`)
            rows = []
            try:
                with httpx.Client(timeout=30.0) as client:
                    for letter in "abcdefghijklmnopqr":
                        url = f"https://data.housingauthority.gov.hk/psi/rest/export/ha_prhs/ha_prhs_{letter}/en/json"
                        r = client.get(url)
                        if r.status_code != 200:
                            continue
                        data = r.json() or []
                        for item in data if isinstance(data, list) else []:
                            rows.append({
                                "month": item.get("month", ""),
                                "private_starts": item.get("private_starts", 0),
                                "private_completions": item.get("private_completions", 0),
                                "public_completions": item.get("public_completions", 0),
                            })
            except Exception as ex:
                print(f"[{self.key}] Live fetch failed: {ex}")
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"housing_{f.strftime('%Y-%m')}.csv", rows)
        return [out]
