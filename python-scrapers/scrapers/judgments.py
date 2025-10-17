from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List

import httpx
from bs4 import BeautifulSoup

from .base import BaseScraper, ScrapeContext


JUD_BASE = "https://www.judiciary.hk"


class JudgmentsScraper(BaseScraper):
    key = "judgments"
    description = "HK Judiciary judgments metadata"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if ctx.mock:
            rows = []
            d = f
            while d <= t:
                rows.append({"date": d.isoformat(), "court": "CFI", "case_no": "HCAL 123/2024", "title": "ABC v SFC", "url": "https://example.com/judgment"})
                d += timedelta(days=1)
            print(f"[{self.key}] [mock] Generated {len(rows)} rows")
            out = self.write_csv(ctx, "judgments.csv", rows)
            return [out]

        print(f"[{self.key}] Live mode: scraping Judiciary latest judgments for {f}..{t}")
        rows: List[Dict[str, str]] = []
        # The Judiciary site lists latest judgments; we'll fetch by days and filter by the date string.
        d = f
        while d <= t:
            try:
                date_str = d.strftime("%Y-%m-%d")
                # Latest judgments pages (paths sometimes vary). Try several known locations.
                urls = [
                    f"{JUD_BASE}/en/court-services/judgments.html",
                    f"{JUD_BASE}/en/court-services/judgments.html#latest",
                    f"{JUD_BASE}/en/court-services/latest-judgments.html",
                ]
                entries: List[Dict[str, str]] = []
                for u in urls:
                    try:
                        entries = self._fetch_judgments(u)
                        if entries:
                            break
                    except Exception:
                        continue
                # Filter by date match in the entry
                for e in entries:
                    if e.get("date") == date_str:
                        rows.append(e)
                print(f"[{self.key}] {d}: {sum(1 for e in entries if e.get('date') == date_str)} entries")
            except Exception as e:
                print(f"[{self.key}] {d} fetch failed: {e}")
            d += timedelta(days=1)
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "judgments.csv", rows)
        return [out]

    def _fetch_judgments(self, url: str) -> List[Dict[str, str]]:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; WebbSiteScraper/1.0; +https://webb-site.com)",
            "Referer": JUD_BASE,
        }
        with httpx.Client(timeout=30, headers=headers) as client:
            r = client.get(url)
            r.raise_for_status()
            html = r.text
        soup = BeautifulSoup(html, "lxml")
        rows: List[Dict[str, str]] = []
        # The structure may change; attempt a generic parse looking for table rows or list items
        # that contain a date, case number, and link.
        # Strategy: find all links within the judgments list container.
        container = (
            soup.find(id="judgments")
            or soup.find(class_="judgments")
            or soup.find(id="latest-judgments")
            or soup
        )
        for li in container.find_all(["li", "tr", "div"]):
            a = li.find("a", href=True)
            if not a:
                continue
            title = (a.text or "").strip()
            href = a["href"]
            if not href.startswith("http"):
                url = httpx.URL(JUD_BASE).join(href).human_repr()
            else:
                url = href
            # attempt to find date and case number in sibling text
            text = " ".join(li.get_text(" ").split())
            # Very loose extraction patterns
            date_str = None
            court = None
            case_no = None
            # Find a date pattern YYYY-MM-DD within the text
            import re
            m = re.search(r"(20\d{2}-\d{2}-\d{2})", text)
            if m:
                date_str = m.group(1)
            else:
                # try DD/MM/YYYY
                m = re.search(r"(\d{2}/\d{2}/20\d{2})", text)
                if m:
                    dmy = m.group(1)
                    dd, mm, yyyy = dmy.split("/")
                    date_str = f"{yyyy}-{mm}-{dd}"
            # Basic case number pattern like HCAL 123/2024
            m2 = re.search(r"([A-Z]{2,5}\s*\d{1,4}/\d{4})", text)
            if m2:
                case_no = m2.group(1)
            # Court may be present as uppercase token like CFI, CA, CFA
            m3 = re.search(r"\b(CFI|CA|CFA|DC|LDT|LT|HKCFI|HKCFA|HKCA|HKDC)\b", text)
            if m3:
                court = m3.group(1)
            rows.append({
                "date": date_str or "",
                "court": court or "",
                "case_no": case_no or "",
                "title": title,
                "url": url,
            })
        return rows
