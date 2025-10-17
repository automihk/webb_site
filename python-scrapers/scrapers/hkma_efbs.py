from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import List

from .base import BaseScraper, ScrapeContext


class HKMAEFBSScraper(BaseScraper):
    key = "hkma_efbs"
    description = "HKMA Exchange Fund Balance Sheet (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if not ctx.mock:
            print(f"[{self.key}] Live mode not implemented yet; generating mock rows for {f}..{t}")
        rows = []
        d = f
        while d <= t:
            rows.append({
                "date": d.isoformat(),
                "total_assets_hkd_bn": 4000.0,
                "total_liabilities_hkd_bn": 3800.0,
            })
            d += timedelta(days=7)
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "hkma_efbs.csv", rows)
        return [out]
