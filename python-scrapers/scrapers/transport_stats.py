from __future__ import annotations

from datetime import date
from typing import List

from .base import BaseScraper, ScrapeContext


class TransportStatsScraper(BaseScraper):
    key = "transport_stats"
    description = "HK vehicle registrations and traffic (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if not ctx.mock:
            print(f"[{self.key}] Live mode not implemented yet; generating mock rows for {f}..{t}")
        d = f.isoformat()
        rows = [
            {"month": d[:7], "class": "Private Car", "first_registrations": 2500, "total_registered": 590000},
            {"month": d[:7], "class": "Taxi", "first_registrations": 50, "total_registered": 18000},
        ]
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"transport_{d[:7]}.csv", rows)
        return [out]
