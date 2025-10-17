from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import os
import re

import httpx
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential
from urllib.parse import urljoin, urlparse, parse_qs

from .base import BaseScraper, ScrapeContext


class SDIDirectorDealingsScraper(BaseScraper):
    key = "sdi_director_dealings"
    description = "SFC SDI director dealings (Form 3A details via daily summary)"

    def run(self, ctx: ScrapeContext) -> List[Path]:
        f = ctx.from_date or date.today()
        t = ctx.to_date or f
        if ctx.mock:
            rows = []
            d = f
            while d <= t:
                rows.append({
                    "effDate": d.isoformat(),
                    "personID": 1001,
                    "issueID": 99999,
                    "tradeType": "Purchase",
                    "shares": 50000,
                    "price": 5.12,
                    "value": 256000.0,
                    "currency": "HKD",
                })
                d += timedelta(days=1)
            print(f"[{self.key}] [mock] Generated {len(rows)} rows")
            out = self.write_csv(ctx, "sdi_director_dealings.csv", rows)
            return [out]

        print(f"[{self.key}] Live mode: daily summary (C2/C4) -> Form3A pages, {f}..{t}")
        rows: List[Dict[str, object]] = []
        d = f
        while d <= t:
            try:
                ymd = d.strftime("%Y%m%d")
                serials: List[Tuple[str, str]] = []
                for cand in self._candidate_summary_urls(ymd):
                    summary_url = self._try_get_summary(cand)
                    if not summary_url:
                        continue
                    serials = self._fetch_daily_form3a(summary_url)
                    if serials:
                        print(f"[{self.key}] {d} using summary: {summary_url} -> {len(serials)} serials")
                        break
                if not serials:
                    print(f"[{self.key}] {d} no serials found from any summary candidate")
                for ser_no, filing_url in serials:
                    detail = self._fetch_and_parse_form3a(ser_no, filing_url)
                    if detail:
                        detail["pubDate"] = d.isoformat()
                        rows.append(detail)
            except Exception as e:
                print(f"[{self.key}] {d} fetch failed: {e}")
            d += timedelta(days=1)
        print(f"[{self.key}] Generated {len(rows)} rows")
        out = self.write_csv(ctx, "sdi_form3a.csv", rows)
        return [out]

    def _candidate_summary_urls(self, ymd: str) -> List[str]:
        year = ymd[0:4]
        urls: List[str] = [
            # Prefer C2 (shares, Form 3A) first
            f"https://di.hkex.com.hk/di/summary/DSM{ymd}C2.htm",
            f"https://di.hkex.com.hk/di/summary/DID{ymd}C2.htm",
            # Then consider C4 (debentures, Form 3D)
            f"https://di.hkex.com.hk/di/summary/DSM{ymd}C4.htm",
            f"https://di.hkex.com.hk/di/summary/DID{ymd}C4.htm",
        ]
        base = os.getenv("WEBB_SDI3SUM_BASE", "")
        if base:
            if not base.endswith("/"):
                base += "/"
            urls.append(f"{base}{ymd}C2.htm")
        urls += [
            f"https://www1.hkexnews.hk/reports/sdi/did/{ymd}C2.htm",
            f"https://www3.hkexnews.hk/reports/sdi/did/{ymd}C2.htm",
            f"https://www.hkexnews.hk/reports/sdi/did/{ymd}C2.htm",
            f"https://www1.hkexnews.hk/reports/sdi/did/{year}/{ymd}C2.htm",
            f"https://www3.hkexnews.hk/reports/sdi/did/{year}/{ymd}C2.htm",
            f"https://www.hkexnews.hk/reports/sdi/did/{year}/{ymd}C2.htm",
        ]
        return urls

    def _try_get_summary(self, url: str) -> str:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; WebbSiteScraper/1.0; +https://webb-site.com)",
            "Referer": "https://www.hkexnews.hk/",
        }
        try:
            with httpx.Client(timeout=20, headers=headers, follow_redirects=True) as client:
                r = client.get(url)
                if r.status_code == 200:
                    return str(r.url)
        except Exception:
            pass
        return ""

    @retry(wait=wait_exponential(multiplier=0.5, min=0.5, max=8), stop=stop_after_attempt(4))
    def _fetch_daily_form3a(self, url: str) -> List[Tuple[str, str]]:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; WebbSiteScraper/1.0; +https://webb-site.com)",
            "Referer": "https://www1.hkexnews.hk/",
        }
        with httpx.Client(timeout=30, headers=headers) as client:
            r = client.get(url)
            if r.status_code == 404:
                return []
            r.raise_for_status()
            html = r.text
        soup = BeautifulSoup(html, "lxml")
        serials: List[Tuple[str, str]] = []
        anchors = list(soup.find_all("a", href=True))

        # Primary: direct Form3A links
        for a in anchors:
            href = a.get("href", "")
            lower = href.lower()
            if "form3a.aspx" in lower or "nsform3a" in lower:
                filing_url = href if href.startswith("http") else urljoin(url, href)
                ser_no = None
                txt = (a.text or "").strip()
                if txt.isdigit():
                    ser_no = txt
                if not ser_no:
                    try:
                        q = parse_qs(urlparse(filing_url).query)
                        if q.get("serNo"):
                            ser_no = q.get("serNo")[0]
                        elif q.get("serno"):
                            ser_no = q.get("serno")[0]
                        elif q.get("sid"):
                            # DI summary often uses sid, not serNo; carry it as placeholder
                            ser_no = q.get("sid")[0]
                    except Exception:
                        pass
                # Even if ser_no is not available yet, keep the link and derive ser_no later from the page
                serials.append((ser_no or "", filing_url))

        # Secondary: follow DI links and extract serNo (only follow links that likely lead to Form 3A)
        if not serials:
            di_candidates = []
            for a in anchors:
                href = a.get("href", "")
                text = (a.text or "").strip()
                if any(k in href.lower() for k in ["nsform3a", "form3a"]) or "Form 3A" in text:
                    di_candidates.append(a)
            follow_headers = {
                "User-Agent": "Mozilla/5.0 (compatible; WebbSiteScraper/1.0; +https://webb-site.com)",
                "Referer": url,
            }
            with httpx.Client(timeout=30, headers=follow_headers, follow_redirects=True) as client:
                for a in di_candidates:
                    href = a.get("href", "")
                    cand = href if href.startswith("http") else urljoin(url, href)
                    try:
                        rr = client.get(cand)
                        if rr.status_code != 200:
                            continue
                        ser_no = None
                        try:
                            q = parse_qs(urlparse(str(rr.url)).query)
                            if q.get("serNo"):
                                ser_no = q.get("serNo")[0]
                            elif q.get("serno"):
                                ser_no = q.get("serno")[0]
                        except Exception:
                            pass
                        if not ser_no:
                            m = re.search(r"serNo=(\d+)", rr.text, re.IGNORECASE)
                            if m:
                                ser_no = m.group(1)
                        if not ser_no and "lblDSerialNo" in rr.text:
                            try:
                                soup2 = BeautifulSoup(rr.text, "lxml")
                                el = soup2.find(id="lblDSerialNo")
                                if el:
                                    txt2 = (el.get_text(" ") or "").strip()
                                    m2 = re.search(r"\b(\d{5,7})\b", txt2)
                                    if m2:
                                        ser_no = m2.group(1)
                            except Exception:
                                pass
                        if ser_no:
                            serials.append((ser_no, cand))
                    except Exception:
                        continue

        # Tertiary: heuristic on table text
        if not serials:
            for tr in soup.find_all("tr"):
                t = " ".join(tr.get_text(" ").split())
                if "Form 3A" in t:
                    m = re.search(r"\b(\d{5,7})\b", t)
                    if m:
                        serials.append((m.group(1), ""))

        # Dedup
        seen = set()
        out: List[Tuple[str, str]] = []
        for s, link in serials:
            k = (s, link)
            if k in seen:
                continue
            seen.add(k)
            out.append((s, link))
        return out

    def _fetch_and_parse_form3a(self, ser_no: str, link_from_summary: str) -> Optional[Dict[str, object]]:
        candidates = [link_from_summary] if link_from_summary else []
        sdi_root = os.getenv("WEBB_SDI3ROOT_BASE", "")
        if sdi_root:
            if "?" in sdi_root:
                candidates.append(f"{sdi_root}{ser_no}")
            else:
                candidates.append(f"{sdi_root}?serNo={ser_no}")
        for base in [
            "https://www1.hkexnews.hk/sdireg/Form3A.aspx",
            "https://www3.hkexnews.hk/sdireg/Form3A.aspx",
            "https://www.hkexnews.hk/sdireg/Form3A.aspx",
            "https://www1.hkexnews.hk/sdireg/form3a.aspx",
            "https://www3.hkexnews.hk/sdireg/form3a.aspx",
            "https://www.hkexnews.hk/sdireg/form3a.aspx",
        ]:
            candidates.append(f"{base}?serNo={ser_no}")

        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; WebbSiteScraper/1.0; +https://webb-site.com)",
            "Referer": "https://www.hkexnews.hk/",
        }
        html = None
        final_url = None
        with httpx.Client(timeout=30, headers=headers, follow_redirects=True) as client:
            for u in candidates:
                if not u:
                    continue
                try:
                    r = client.get(u)
                    if r.status_code == 200 and ("Form3A" in r.text or "lblDSerialNo" in r.text or "lblDEventDate" in r.text):
                        html = r.text
                        final_url = str(r.url)
                        break
                except Exception:
                    continue
        if not html:
            return None
        return self._parse_form3a_html(html, final_url or "", ser_no)

    def _get_text_by_id(self, soup: BeautifulSoup, id_: str) -> str:
        el = soup.find(id=id_)
        if not el:
            return ""
        return (el.get_text(" ") or "").strip()

    def _parse_number(self, s: str) -> Optional[float]:
        if not s:
            return None
        s2 = s.replace(",", "").strip()
        try:
            return float(s2)
        except Exception:
            return None

    def _parse_form3a_html(self, html: str, url: str, ser_no: str) -> Dict[str, object]:
        soup = BeautifulSoup(html, "lxml")

        serial_block = self._get_text_by_id(soup, "lblDSerialNo")
        amend_to = ""
        superseded_by = ""
        # If the serial number wasn't known, derive it from the serial block text
        if not ser_no and serial_block:
            m0 = re.search(r"\b(\d{5,7})\b", serial_block)
            if m0:
                ser_no = m0.group(1)
        if "Amendment to" in serial_block:
            m = re.search(r"Amendment to\s*:\s*(\d+)", serial_block)
            if m:
                amend_to = m.group(1)
        if "Superseded by" in serial_block:
            m = re.search(r"Superseded by\s*:\s*(\d+)", serial_block)
            if m:
                superseded_by = m.group(1)

        name1 = self._get_text_by_id(soup, "lblDSurname")
        name2 = self._get_text_by_id(soup, "lblDFirstname")
        cname = self._get_text_by_id(soup, "lblDChiName").replace(" ", "")
        ccc = self._get_text_by_id(soup, "lblDCharCode")

        stock_code = self._get_text_by_id(soup, "lblDStockCode")
        stock_name = self._get_text_by_id(soup, "lblViewCorpName").replace("&amp;", "&")
        shs_out = self._parse_number(self._get_text_by_id(soup, "lblDIssued"))

        rel_date = self._get_text_by_id(soup, "lblDEventDate")
        aw_date = self._get_text_by_id(soup, "lblDAwareDate")
        sign_date = self._get_text_by_id(soup, "lblDSignDate")

        curr = self._get_text_by_id(soup, "lblDEvtCurrency")
        hi_price = self._parse_number(self._get_text_by_id(soup, "lblDEvtHPrice"))
        av_price = self._parse_number(self._get_text_by_id(soup, "lblDEvtAPrice"))
        av_con = self._parse_number(self._get_text_by_id(soup, "lblDEvtAConsider"))

        nat_cons_text = self._get_text_by_id(soup, "lblDEvtNatConsider")
        con_code = None
        if nat_cons_text:
            try:
                val = int(nat_cons_text)
                con_code = max(val - 3100, 0)
            except Exception:
                con_code = None

        def parse_grid(grid_id: str) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[float]]:
            tbl = soup.find(id=grid_id)
            if not tbl:
                return (None, None, None, None)
            nums: List[Optional[float]] = []
            for td in tbl.find_all(["td", "th"]):
                v = self._parse_number((td.get_text(" ") or "").strip())
                if v is not None:
                    nums.append(v)
            while len(nums) < 4:
                nums.append(None)
            return (nums[0], nums[1], nums[2], nums[3])

        longShs1, longStk1, shortShs1, shortStk1 = parse_grid("grdSh_BEvt")
        longShs2, longStk2, shortShs2, shortStk2 = parse_grid("grdSh_AEvt")

        return {
            "ser_no": ser_no,
            "url": url,
            "amend_to": amend_to,
            "superseded_by": superseded_by,
            "name1": name1 or None,
            "name2": name2 or None,
            "cName": cname or None,
            "ccc": ccc or None,
            "stockCode": stock_code or None,
            "stockName": stock_name or None,
            "shsOut": shs_out,
            "relDate": rel_date or None,
            "awDate": aw_date or None,
            "signDate": sign_date or None,
            "curr": curr or None,
            "hiPrice": hi_price,
            "avPrice": av_price,
            "avCon": av_con,
            "conCode": con_code,
            "longShs1": longShs1,
            "longStk1": longStk1,
            "shortShs1": shortShs1,
            "shortStk1": shortStk1,
            "longShs2": longShs2,
            "longStk2": longStk2,
            "shortShs2": shortShs2,
            "shortStk2": shortStk2,
        }
