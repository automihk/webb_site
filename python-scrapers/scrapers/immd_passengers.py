from __future__ import annotations

from datetime import date, timedelta
from typing import List

from .base import BaseScraper, ScrapeContext


class ImmDPassengersScraper(BaseScraper):
    key = "immd_passengers"
    description = "HK Immigration daily passenger stats (mock)"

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
                "entries": 200000,
                "exits": 210000,
            })
            d += timedelta(days=1)
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "immd_passengers.csv", rows)
        return [out]
