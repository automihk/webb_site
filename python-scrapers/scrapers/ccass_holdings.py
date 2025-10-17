from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import List

from .base import BaseScraper, ScrapeContext


class CCASSHoldingsScraper(BaseScraper):
    key = "ccass_holdings"
    description = "CCASS daily holdings snapshot (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if not ctx.mock:
            print(f"[{self.key}] Live mode not implemented yet; generating mock rows for {f}..{t}")
        d = f.isoformat()
        rows = [
            {"atDate": d, "issueID": 99999, "partID": 1323, "holding": 15000000},
            {"atDate": d, "issueID": 99999, "partID": 1456, "holding": 2000000},
        ]
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, f"ccass_holdings_{d}.csv", rows)
        return [out]
