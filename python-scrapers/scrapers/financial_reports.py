from __future__ import annotations

from datetime import date
from os import environ
from typing import List

from .base import BaseScraper, ScrapeContext
from .hkex import fetch_title_search, DEFAULT_HKEX_BASE


class FinancialReportsScraper(BaseScraper):
    key = "financial_reports"
    description = "Issuer financial reports metadata (mock)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if ctx.mock:
            d = f.isoformat()
            rows = [
                {"issueID": 99999, "fy_end": "2024-12-31", "report_type": "Annual", "url": "https://example.com/annual.pdf", "published": d},
                {"issueID": 99999, "fy_end": "2025-06-30", "report_type": "Interim", "url": "https://example.com/interim.pdf", "published": d},
            ]
        else:
            print(f"[{self.key}] Live mode {f}..{t}")
            base = environ.get("WEBB_HKEX_BASE") or DEFAULT_HKEX_BASE
            rows: List[dict] = []
            # Annual(40100), Interim(40200), Quarterly(40300) under t1code=40000
            types = [("Annual", "40100"), ("Interim", "40200"), ("Quarterly", "40300")]
            for label, t2 in types:
                filings = fetch_title_search(f=f, t=t, t1code="40000", t2code=t2, base=base)
                for tr in filings:
                    # Extract fields similar to VB ProcRow
                    filed = tr.get("DATE_TIME", "")
                    file_link = tr.get("FILE_LINK", "") or ""
                    # Some links may be HTML wrappers; keep as-is for now
                    url = (base.rstrip("/") + file_link) if file_link.startswith("/") else (base.rstrip("/") + "/" + file_link)
                    stock_code = (tr.get("STOCK_CODE") or "").split("<br/>")[0].strip()
                    # issueID not directly available here; leave blank for now
                    rows.append({
                        "issueID": "",
                        "fy_end": "",
                        "report_type": label,
                        "url": url,
                        "published": filed[:10],
                        "stockCode": stock_code,
                        "title": tr.get("TITLE") or "",
                    })
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "financial_reports.csv", rows)
        return [out]
