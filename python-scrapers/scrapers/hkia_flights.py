from __future__ import annotations

from datetime import date, timedelta
import httpx
from pathlib import Path
from typing import List
from pathlib import Path

from .base import BaseScraper, ScrapeContext


class HKIAFlightsScraper(BaseScraper):
    key = "hkia_flights"
    description = "HK Airport daily flights and cancellations (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        rows = []
        if ctx.mock:
            d = f
            while d <= t:
                rows.append({
                    "date": d.isoformat(),
                    "arrivals": 500,
                    "departures": 500,
                    "cancellations": 5,
                })
                d += timedelta(days=1)
        else:
            print(f"[{self.key}] Live mode {f}..{t}")
            d = f
            with httpx.Client(timeout=30.0) as client:
                while d <= t:
                    # The endpoint expects date=YYYY-MM-DD
                    url = "https://www.hongkongairport.com/flightinfo-rest/rest/flights"
                    r = client.get(url, params={"lang": "en", "date": d.isoformat()})
                    r.raise_for_status()
                    flights = r.json() or []
                    arr = sum(1 for x in flights if (x.get("da") == "A"))
                    dep = sum(1 for x in flights if (x.get("da") == "D"))
                    cnx = sum(1 for x in flights if (x.get("cnl") == True))
                    rows.append({
                        "date": d.isoformat(),
                        "arrivals": arr,
                        "departures": dep,
                        "cancellations": cnx,
                    })
                    d += timedelta(days=1)
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "hkia_flights.csv", rows)
        return [out]
