from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, List, Set
import json
import os

from .base import BaseScraper, ScrapeContext
from .hkex import fetch_title_search, DEFAULT_HKEX_BASE


STATE_FILENAME = "hkex_dod_state.json"


def _daterange(f: date, t: date) -> Iterable[date]:
    d = f
    while d <= t:
        yield d
        d += timedelta(days=1)


@dataclass
class _State:
    seen_news_ids: Set[int]

    @classmethod
    def load(cls, p: Path) -> "_State":
        try:
            with p.open("r", encoding="utf-8") as f:
                data = json.load(f)
                ids = set(int(x) for x in data.get("seen_news_ids", []))
                return cls(seen_news_ids=ids)
        except FileNotFoundError:
            return cls(seen_news_ids=set())
        except Exception:
            # Corrupt state; start fresh
            return cls(seen_news_ids=set())

    def save(self, p: Path) -> None:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = {"seen_news_ids": sorted(self.seen_news_ids)}
        with p.open("w", encoding="utf-8") as f:
            json.dump(tmp, f, ensure_ascii=False, indent=2)


class HKEXDoDScraper(BaseScraper):
    key = "hkex_dod"
    description = "HKEX Documents on Display (DoD) metadata via titleSearch (t1code=56000)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f

        # load seen-state in output directory
        state_path = ctx.out_dir / STATE_FILENAME
        st = _State.load(state_path)

        rows: List[dict] = []
        if ctx.mock:
            # Stable mock rows
            rows = [
                {
                    "newsID": 123456789,
                    "filed": f.isoformat() + " 10:30",
                    "stockCodes": "0011",
                    "stockNames": "HSBC",
                    "title": "Announcement pursuant to the Takeovers Code",
                    "longText": "Offer for Company X",
                    "fileLink": "/listedco/listconews/sehk/2025/10/17/20251017abcdef.pdf",
                    "fileInfo": "120KB",
                }
            ]
        else:
            base = os.environ.get("WEBB_HKEX_BASE") or DEFAULT_HKEX_BASE
            print(f"[hkex_dod] Live mode {f}..{t}")
            for d in _daterange(f, t):
                filings = fetch_title_search(f=d, t=d, t1code="56000", t2code=None, base=base)
                for tr in filings:
                    news_id = int(tr.get("NEWS_ID") or 0)
                    file_link = (tr.get("FILE_LINK") or "")
                    # Skip expired DoD pages (files already removed)
                    if file_link.endswith("dod/en.html"):
                        continue
                    # file info and path normalization
                    file_info = tr.get("FILE_INFO") or ""
                    stock_codes = (tr.get("STOCK_CODE") or "").replace("<br/>", ";").strip(";")
                    stock_names = (tr.get("STOCK_NAME") or "").replace("<br/>", ";").strip(";")
                    filed = tr.get("DATE_TIME") or ""
                    long_text = tr.get("LONG_TEXT") or ""
                    title = tr.get("TITLE") or ""

                    # Only include if not seen before
                    if news_id and news_id not in st.seen_news_ids:
                        rows.append(
                            {
                                "newsID": news_id,
                                "filed": filed[:16],
                                "stockCodes": stock_codes,
                                "stockNames": stock_names,
                                "title": title,
                                "longText": long_text,
                                "fileLink": file_link,
                                "fileInfo": file_info,
                            }
                        )
                        st.seen_news_ids.add(news_id)

        print(f"[hkex_dod] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "hkex_dod.csv", rows)
        # Save state at end of a successful run
        _ = st.save(state_path)
        return [out]
