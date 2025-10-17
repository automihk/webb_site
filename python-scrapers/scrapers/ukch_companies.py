from __future__ import annotations

from datetime import date
from typing import List

from .base import BaseScraper, ScrapeContext


class UKCHCompaniesScraper(BaseScraper):
    key = "ukch_companies"
    description = "UK Companies House (mock counts by type)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if not ctx.mock:
            print(f"[{self.key}] Live mode not implemented yet; generating mock rows for {f}..{t}")
        d = f.strftime("%Y-%m")
        rows = [
            {"month": d, "incorporations": 50000, "dissolutions": 42000},
        ]
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"ukch_{d}.csv", rows)
        return [out]
