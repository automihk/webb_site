from __future__ import annotations

from datetime import date, datetime, timedelta
from os import environ
from typing import List, Dict, Any, Tuple
import re
import httpx
from pathlib import Path

from .base import BaseScraper, ScrapeContext
from .hkex import fetch_title_search, DEFAULT_HKEX_BASE


_CUTOFF = date(2007, 6, 25)


def _prev_trading_day(d: date) -> date:
    # Approx: weekends only (VB uses trading days + holidays)
    nd = d - timedelta(days=1)
    while nd.weekday() >= 5:
        nd -= timedelta(days=1)
    return nd


def _normalize_fsize_kb(file_info: str) -> str:
    if not file_info:
        return ""
    s = file_info.strip()
    if s == "Multi-Files":
        return ""
    m = re.match(r"^(\d+)(KB|MB)$", s, re.I)
    if not m:
        return ""
    n = int(m.group(1))
    unit = m.group(2).upper()
    if unit == "MB":
        n *= 1024
    return str(n)


def _trim_docloc(file_link: str) -> str:
    # VB stores after 'conews/'
    if not file_link:
        return ""
    i = file_link.find("conews/")
    if i >= 0:
        return file_link[i + len("conews/"):]
    return file_link.lstrip("/")


def _forward_single_pdf(url: str) -> str:
    # If url ends with .htm, fetch and if exactly one PDF link exists, forward to it
    try:
        if not url.lower().endswith(".htm"):
            return url
        with httpx.Client(timeout=20.0) as client:
            r = client.get(url)
            r.raise_for_status()
            html = r.text
        pdfs = re.findall(r"href=\"([^\"]+\.pdf)\"", html, flags=re.I)
        pdfs = [p for p in pdfs if not p.lower().startswith("http://") and not p.lower().startswith("https://")]
        if len(pdfs) == 1:
            base = url.rsplit("/", 1)[0] + "/"
            return base + pdfs[0].lstrip("./")
    except Exception:
        pass
    return url


def _doc_type_from_text(d1: str, d2: str) -> int:
    # VB mapping pre-2007 based on LONG_TEXT/title
    head = (d1 or "")[:4]
    d1l = (d1 or "").lower()
    d2l = (d2 or "").lower()
    if head.startswith("Annu") or "annual" in d1l:
        return 0
    if head.startswith("Inte") or "interim" in d1l or "2nd quarterly" in d1:
        return 1
    if head.startswith("Quar") or "quarterly" in d1l:
        return 6
    if head.startswith("Envi"):
        return 8
    return -1


def _proc_row(tr: Dict[str, Any], fdate: date, base: str) -> Tuple[Dict[str, Any], int]:
    # Returns record dict (VB repfilings-like) and initial docType (may be -1)
    news_id = int(tr.get("NEWS_ID") or 0)
    filed_raw = tr.get("DATE_TIME") or ""
    file_time = filed_raw[-5:] if len(filed_raw) >= 5 else "00:00"
    lunch = file_time > "11:59" and file_time < "13:31"
    file_date = (filed_raw[:10] or fdate.isoformat())
    if file_time < "09:30":
        try:
            fd = datetime.strptime(file_date, "%Y-%m-%d").date()
            file_date = _prev_trading_day(fd).isoformat()
        except Exception:
            pass
    codes = (tr.get("STOCK_CODE") or "").split("<br/>")
    names = (tr.get("STOCK_NAME") or "").split("<br/>")
    d1 = (tr.get("LONG_TEXT") or "")
    d2 = (tr.get("TITLE") or "")
    doc_loc = (tr.get("FILE_LINK") or "")
    # Forward single-PDF if HTML wrapper
    full_url = (base.rstrip("/") + doc_loc) if doc_loc.startswith("/") else (base.rstrip("/") + "/" + doc_loc.lstrip("/"))
    full_url = _forward_single_pdf(full_url)
    # Trim back for storage
    if full_url.startswith(base):
        rel = full_url[len(base):]
    else:
        rel = full_url
    rel = _trim_docloc(rel)
    fsize = _normalize_fsize_kb(tr.get("FILE_INFO") or "")
    rec = {
        "newsID": news_id,
        "filed": f"{file_date} {file_time}",
        "fileDate": file_date,
        "lunch": 1 if lunch else 0,
        "url": rel,
        "fsizeKB": fsize,
        "descrip": d1,
        "descrip2": d2,
        "stockCodes": ";".join([c for c in (x.strip() for x in codes) if c]),
        "stockNames": ";".join([n for n in (x.strip() for x in names) if n]),
    }
    # Provisional doc type (pre-2007 uses text)
    doc_type = _doc_type_from_text(d1, d2) if fdate < _CUTOFF else -1
    return rec, doc_type


class FinancialReportsScraper(BaseScraper):
    key = "financial_reports"
    description = "Issuer financial reports/results metadata with VB-compatible logic"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f

        if ctx.mock:
            # Minimal realistic rows
            rep_rows = [
                {
                    "newsID": 101,
                    "filed": f.isoformat() + " 10:05",
                    "fileDate": f.isoformat(),
                    "lunch": 0,
                    "docType": 0,
                    "url": "sehk/2025/10/17/abcdef.pdf",
                    "fsizeKB": "512",
                    "descrip": "Annual Report",
                    "descrip2": "Annual Report 2025",
                    "stockCodes": "0005",
                    "stockNames": "HSBC HOLDINGS PLC",
                }
            ]
            res_rows = [
                {
                    "newsID": 201,
                    "filed": f.isoformat() + " 08:59",
                    "fileDate": (f - timedelta(days=1)).isoformat(),
                    "lunch": 0,
                    "docType": 9,
                    "url": "sehk/2025/10/17/ghijkl.pdf",
                    "fsizeKB": "1024",
                    "descrip": "Annual Results Announcement",
                    "descrip2": "Annual Results",
                    "stockCodes": "0005",
                    "stockNames": "HSBC HOLDINGS PLC",
                }
            ]
        else:
            print(f"[{self.key}] Live mode {f}..{t}")
            base = environ.get("WEBB_HKEX_BASE") or DEFAULT_HKEX_BASE
            rep_rows: List[Dict[str, Any]] = []
            res_rows: List[Dict[str, Any]] = []

            # Reports flow: pre-2007 uses documentType=11500; post-2007 use t1=40000 + t2 in 40100/40200/40300
            if t < _CUTOFF:
                reps = fetch_title_search(f=f, t=t, documentType="11500", base=base)
                for tr in reps:
                    rec, doc_type = _proc_row(tr, f, base)
                    rec["docType"] = doc_type
                    rep_rows.append(rec)
            else:
                for t2, dti in [("40100", 0), ("40200", 1), ("40300", 6)]:
                    reps = fetch_title_search(f=f, t=t, t1code="40000", t2code=t2, base=base)
                    for tr in reps:
                        rec, _ = _proc_row(tr, f, base)
                        rec["docType"] = dti
                        rep_rows.append(rec)

            # Results flow: post-2007 only (VB does not use earlier)
            for t2, dti in [("13300", 9), ("13400", 10), ("13600", 11)]:
                res = fetch_title_search(f=f, t=t, t1code="10000", t2code=t2, base=base)
                for tr in res:
                    rec, _ = _proc_row(tr, f, base)
                    # second quarter heuristic: if quarterly but title indicates 2nd quarter/six months, treat as interim
                    d2 = (tr.get("TITLE") or "").lower()
                    this_dti = dti
                    if dti == 11 and ("second quarter" in d2 or "2nd quarter" in d2 or "six months" in d2) and not (
                        "3 months" in d2 or "three months" in d2 or "9 months" in d2 or "nine months" in d2
                    ):
                        this_dti = 10
                    rec["docType"] = this_dti
                    res_rows.append(rec)

        print(f"[{self.key}] Reports rows: {len(rep_rows)} | Results rows: {len(res_rows)}")
        out1 = self.write_csv(ctx, "financial_reports.csv", rep_rows)
        out2 = self.write_csv(ctx, "financial_results.csv", res_rows)
        return [out1, out2]
