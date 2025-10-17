from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional
import csv
from datetime import date


@dataclass
class ScrapeContext:
    out_dir: Path
    from_date: Optional[date] = None
    to_date: Optional[date] = None
    mock: bool = True


class BaseScraper:
    key: str = "base"
    description: str = ""

    def run(self, ctx: ScrapeContext) -> List[Path]:
        """Execute the scraper and return the list of output files."""
        raise NotImplementedError

    # helpers
    def write_csv(self, ctx: ScrapeContext, filename: str, rows: Iterable[dict]) -> Path:
        out = ctx.out_dir / filename
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = list(rows)
        headers = list(rows[0].keys()) if rows else []
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=headers)
            if headers:
                w.writeheader()
            for r in rows:
                w.writerow(r)
        print(f"[write_csv] {self.__class__.__name__}: wrote {len(rows)} rows to {out}")
        return out
