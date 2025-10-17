from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional
import json

import httpx


DEFAULT_HKEX_BASE = "https://www1.hkexnews.hk"


def _client() -> httpx.Client:
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17 Safari/605.1.15",
        "Accept": "application/json, text/plain, */*",
    }
    return httpx.Client(timeout=30.0, headers=headers)


def fetch_title_search(
    *,
    f: date,
    t: date,
    t1code: Optional[str] = None,
    t2code: Optional[str] = None,
    documentType: Optional[str] = None,
    category: int = 0,
    market: str = "SEHK",
    lang: str = "E",
    base: str = DEFAULT_HKEX_BASE,
) -> List[Dict[str, Any]]:
    """
    Query HKEX titleSearchServlet.do and return the parsed array of filing dicts.
    You should set either (t1code + t2code) or documentType, mirroring the legacy endpoints.
    """
    params: Dict[str, Any] = {
        "sortDir": "0",  # reverse chronological
        "sortByOptions": "DateTime",
        "market": market,
        "lang": lang,
        "fromDate": f.strftime("%Y%m%d"),
        "toDate": t.strftime("%Y%m%d"),
        "category": str(category),
    }
    if documentType:
        params.update({"searchType": "2", "documentType": documentType})
    elif t1code and t2code:
        params.update({"searchType": "1", "t1code": t1code, "t2code": t2code})
    else:
        raise ValueError("Must provide either documentType or (t1code and t2code)")

    url = base.rstrip("/") + "/search/titleSearchServlet.do"
    with _client() as client:
        # Probe for record count
        probe = client.get(url, params={**params, "rowRange": "1"})
        probe.raise_for_status()
        j = probe.json()
        record_cnt = int(j.get("recordCnt") or 0)
        if record_cnt == 0:
            return []
        full = client.get(url, params={**params, "rowRange": str(record_cnt)})
        full.raise_for_status()
        fj = full.json()
        result = fj.get("result")
        if not result:
            return []
        # The "result" value is a JSON-encoded list with extra escaping
        try:
            arr = json.loads(result)
            if isinstance(arr, list):
                return arr
        except Exception:
            # Try to sanitize common escape sequences as in legacy VB code
            s = (result or "").replace('\\"', '"').replace("\\\n", " ").replace("\\\r", " ").replace("\\\\", "\\")
            try:
                arr = json.loads(s)
                if isinstance(arr, list):
                    return arr
            except Exception:
                return []
    return []
