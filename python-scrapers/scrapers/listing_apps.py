from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import List, Dict, Any, Set
import httpx
import json

from .base import BaseScraper, ScrapeContext


STATE_FILE = "listing_apps_state.json"


def _norm_name(s: str) -> str:
    t = s or ""
    for k in [
        " Company",
        " Corporation",
        "Corp.,",
        "Corp.",
        " Group",
        " (Group)",
        " Holdings",
        " (Holdings)",
        " Holding",
        " (Holding)",
        "Inc.,",
        "Inc.",
        " Inc",
        " International",
        " Investment",
        " Limited",
        " Pte.",
        "Co.,",
        "Co.",
        "Ltd.",
        " Ltd",
    ]:
        t = t.replace(k, "")
    t = t.replace(" )", ")").replace("),", ")")
    t = t.strip().rstrip(",")
    return " ".join(t.split())


@dataclass
class _State:
    seen_urls: Set[str]

    @classmethod
    def load(cls, p: Path) -> "_State":
        try:
            with p.open("r", encoding="utf-8") as f:
                d = json.load(f)
                return cls(seen_urls=set(d.get("seen_urls", [])))
        except FileNotFoundError:
            return cls(seen_urls=set())
        except Exception:
            return cls(seen_urls=set())

    def save(self, p: Path) -> None:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8") as f:
            json.dump({"seen_urls": sorted(self.seen_urls)}, f, ensure_ascii=False, indent=2)


class ListingAppsScraper(BaseScraper):
    key = "listing_apps"
    description = "Listing applications and PHIPs via HKEX app JSON indexes"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        # Scope: current and previous year, sehk + gem (VB behavior)
        today = date.today()
        years = [today.year - 1, today.year]
        boards = ["sehk", "gem"]

        st = _State.load(ctx.out_dir / STATE_FILE)
        rows: List[Dict[str, Any]] = []

        if ctx.mock:
            rows = [
                {
                    "company": _norm_name("Example Holdings Limited"),
                    "board": "sehk",
                    "fileDate": today.isoformat(),
                    "type": "app",
                    "url": "https://www1.hkexnews.hk/app/test_app.pdf",
                },
                {
                    "company": _norm_name("Example Holdings Limited"),
                    "board": "sehk",
                    "fileDate": today.isoformat(),
                    "type": "phip",
                    "url": "https://www1.hkexnews.hk/app/test_phip.pdf",
                },
            ]
        else:
            with httpx.Client(timeout=30.0) as client:
                for y in years:
                    for board in boards:
                        url = f"https://www1.hkexnews.hk/ncms/json/eds/app_{y}_{board}_e.json"
                        try:
                            r = client.get(url)
                            r.raise_for_status()
                            j = r.json()
                        except Exception:
                            continue
                        for app in j.get("app", []):
                            co = _norm_name(app.get("a") or "")
                            for s in app.get("ls", []) or []:
                                nF = s.get("nF") or ""
                                u1 = s.get("u1") or ""
                                d = s.get("d") or ""
                                doc_type = ""
                                if "Application Proof" in nF:
                                    doc_type = "app"
                                elif "PHIP" in nF:
                                    doc_type = "phip"
                                if doc_type and u1 and u1 != "#":
                                    full_url = "https://www1.hkexnews.hk/app/" + u1.lstrip("/")
                                    if full_url not in st.seen_urls:
                                        rows.append(
                                            {
                                                "company": co,
                                                "board": board,
                                                "fileDate": d,
                                                "type": doc_type,
                                                "url": full_url,
                                            }
                                        )
                                        st.seen_urls.add(full_url)

        out = self.write_csv(ctx, "listing_apps.csv", rows)
        st.save(ctx.out_dir / STATE_FILE)
        return [out]
