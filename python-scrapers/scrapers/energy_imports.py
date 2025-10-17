from __future__ import annotations

from datetime import date
from typing import List

from .base import BaseScraper, ScrapeContext


class EnergyImportsScraper(BaseScraper):
    key = "energy_imports"
    description = "HK energy imports and prices (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if not ctx.mock:
            print(f"[{self.key}] Live mode not implemented yet; generating mock rows for {f}..{t}")
        d = f.strftime("%Y-%m")
        rows = [
            {"month": d, "coal_price_index": 120.5, "gas_price_index": 98.1, "oil_price_index": 132.3,
             "net_imports_coal_tonnes": 100000, "net_imports_gas_m3": 5000000, "net_imports_oil_barrels": 700000},
        ]
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"energy_imports_{d}.csv", rows)
        return [out]
