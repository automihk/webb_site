from __future__ import annotations

from datetime import date
from typing import List

from .base import BaseScraper, ScrapeContext


class TreasuryAccountsScraper(BaseScraper):
    key = "treasury_accounts"
    description = "HKSAR Treasury accounts summary (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if not ctx.mock:
            print(f"[{self.key}] Live mode not implemented yet; generating mock rows for {f}..{t}")
        y = f.year
        rows = [{"year": y, "revenue_hkd_bn": 650.0, "expenditure_hkd_bn": 700.0, "deficit_hkd_bn": 50.0}]
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"treasury_{y}.csv", rows)
        return [out]
