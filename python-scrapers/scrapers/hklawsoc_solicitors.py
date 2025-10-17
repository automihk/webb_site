from __future__ import annotations

from datetime import date
from typing import List

from .base import BaseScraper, ScrapeContext


class HKLawSocSolicitorsScraper(BaseScraper):
    key = "hklawsoc_solicitors"
    description = "HK Law Society solicitors & firms (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if not ctx.mock:
            print(f"[{self.key}] Live mode not implemented yet; generating mock rows for {f}..{t}")
        d = f.isoformat()
        rows = [
            {"date": d, "firm": "ABC & Co.", "solicitors": 45, "trainees": 8},
            {"date": d, "firm": "XYZ Chambers", "solicitors": 12, "trainees": 2},
        ]
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"hklawsoc_{d}.csv", rows)
        return [out]
