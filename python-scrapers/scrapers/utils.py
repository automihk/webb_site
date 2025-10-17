from __future__ import annotations

from typing import Any, Dict, Optional
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

DEFAULT_TIMEOUT = 30.0


@retry(stop=stop_after_attempt(3), wait=wait_exponential_jitter(initial=1, max=10))
async def get_json(url: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> Any:
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=headers) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        return r.json()
