from __future__ import annotations

from datetime import date, timedelta
from typing import List

from .base import BaseScraper, ScrapeContext


class CPIIndicesScraper(BaseScraper):
    key = "cpi_indices"
    description = "HK Consumer Price Indices (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today().replace(day=1)
        t = ctx.to_date or f
        if not ctx.mock:
            print(f"[{self.key}] Live mode not implemented (C&SD endpoint mapping TBD); generating mock rows for {f}..{t}")
        rows = []
        d = f
        while d <= t:
            rows.append({"month": d.strftime("%Y-%m"), "CPI_A": 105.2, "CPI_B": 106.8, "CPI_C": 107.9, "CPI_Composite": 106.3})
            # increment by one month
            if d.month == 12:
                d = d.replace(year=d.year + 1, month=1)
            else:
                d = d.replace(month=d.month + 1)
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "cpi_indices.csv", rows)
        return [out]
