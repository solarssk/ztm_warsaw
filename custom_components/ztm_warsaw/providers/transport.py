"""Async provider I/O with a borrowed session. Callers own its lifetime and retries."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import aiohttp

type Fetch = Callable[[str, dict[str, str]], Awaitable[object]]

_MAX_BYTES = 8_000_000  # a two-day timetable at a busy station, not an unrestricted download


class TransitousError(Exception):
    """Distinguish a failed request or malformed timetable from a valid empty board."""


class ResponseTooLarge(TransitousError):
    """Only a size limit warrants splitting a timetable into smaller requests."""


class StopNotFound(TransitousError):
    """Only an explicit stop lookup may treat a missing resource as no match."""


class ServiceUnavailable(TransitousError):
    """Keep a temporary outage local to the service that returned a retry instruction."""

    def __init__(self, retry_after: str) -> None:
        """Pass the delay to the caller without putting provider text in logs."""
        super().__init__("HTTP 503 (service temporarily unavailable, retry requested)")
        self.retry_after = retry_after


class RateLimited(TransitousError):
    """Preserve the server's retry instruction for the caller without retrying here."""

    def __init__(self, retry_after: str | None) -> None:
        """Keep both HTTP-date and seconds forms intact."""
        super().__init__("HTTP 429 (too many requests, Transitous rate limit reached)")
        self.retry_after = retry_after


class FeedError(Exception):
    """Expose a short, controlled reason and an optional server-requested pause."""

    def __init__(self, reason: str, delay: float = 0) -> None:
        """Never retain the response body, headers, URL or native exception text."""
        super().__init__(reason)
        self.delay = delay


def retry_seconds(value: str | None) -> float:
    """Accept both Retry-After formats and back off for a minute on malformed input."""
    if value:
        try:
            if value.isascii() and value.isdigit():
                return max(1, float(value))
            return max(1, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            pass
    return 60


PORTAL = "https://dane.um.warszawa.pl/"
_LIMIT = 32768
UNKNOWN = "unknown"


async def _notice(response: aiohttp.ClientResponse) -> str:
    """Recognize only the municipal maintenance page, including its HTTP 200 variant."""
    if response.status not in (200, 503) or response.content_type != "text/html":
        return UNKNOWN
    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
        return UNKNOWN
    body = bytearray()
    async for chunk in response.content.iter_chunked(8192):
        if len(body) + len(chunk) > _LIMIT:
            return UNKNOWN
        body.extend(chunk)
    text = " ".join(body.decode("utf-8", errors="replace").casefold().split())
    if "</html>" not in text:
        return UNKNOWN
    if (
        "<title>niedostępność serwisu</title>" in text
        and "serwis chwilowo niedostępny" in text
        and "aktualnie prowadzone są prace serwisowe" in text
    ):
        return "maintenance"
    return "no_notice" if response.status == 200 else UNKNOWN


@dataclass(frozen=True, slots=True)
class Transport:
    """Share the caller's connection pool and identify the software consistently."""

    session: aiohttp.ClientSession
    agent: str

    def _no_cache(self) -> dict[str, str]:
        """Request fresh fleet data and maintenance notices without transparent decoding."""
        return {"User-Agent": self.agent, "Accept-Encoding": "identity", "Cache-Control": "no-cache"}

    async def get_json(self, url: str, params: dict[str, str]) -> object:
        """Fetch JSON from fixed provider endpoints with no redirects or city credentials."""
        provider = "Zbiorkom" if url.startswith("https://api.zbiorkom.live/") else "Transitous"
        headers = {"User-Agent": self.agent, "Accept-Encoding": "identity"}
        try:
            async with (
                asyncio.timeout(12),
                self.session.get(url, params=params, headers=headers, allow_redirects=False, auto_decompress=False) as response,
            ):
                if response.status == 404:
                    raise StopNotFound("HTTP 404 (requested stop or timetable not found)")
                if response.status == 429:
                    raise RateLimited(response.headers.get("Retry-After"))
                if response.status == 503 and (delay := response.headers.get("Retry-After")):
                    raise ServiceUnavailable(delay)
                if response.status != 200:
                    raise TransitousError(f"HTTP {response.status} instead of 200 from the provider")
                if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                    raise TransitousError("Unexpected response encoding. The provider did not send uncompressed data")
                if response.content_type != "application/json":
                    raise TransitousError("Provider returned a non-JSON content type")
                body = bytearray()
                async for chunk in response.content.iter_chunked(32768):
                    if len(body) + len(chunk) > _MAX_BYTES:
                        raise ResponseTooLarge("Provider response too large (over 8 MB)")
                    body.extend(chunk)
                return await asyncio.to_thread(json.loads, body)
        except TimeoutError:
            raise TransitousError(f"{provider} request failed: timed out (12 s limit)") from None
        except aiohttp.ClientError as err:
            raise TransitousError(
                f"{provider} request failed ({type(err).__name__}). Check Home Assistant's network connection"
            ) from None
        except (ValueError, RecursionError):
            raise TransitousError(f"{provider} request failed: the response was not readable JSON") from None

    async def download(self, url: str, limit: int) -> bytes:
        """Enforce the per-feed byte budget before passing bytes to the parser."""
        async with asyncio.timeout(12), self.session.get(
            url, headers=self._no_cache(), allow_redirects=False, auto_decompress=False,
        ) as response:
            if response.status != 200:
                delay = retry_seconds(response.headers.get("Retry-After")) if response.status in (429, 503) else 0
                raise FeedError(f"HTTP {response.status}", delay)
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise FeedError("unexpected encoding")
            body = bytearray()
            async for part in response.content.iter_chunked(32768):
                if len(body) + len(part) > limit:
                    raise FeedError("response too large")
                body.extend(part)
            return bytes(body)

    async def city_notice(self, defer_retry: Callable[[float], None]) -> str:
        """Report Retry-After before reading a body that can time out or disconnect."""
        async with self.session.get(
            PORTAL, headers=self._no_cache(), allow_redirects=False, auto_decompress=False,
        ) as response:
            if response.status in (429, 503):
                defer_retry(retry_seconds(response.headers.get("Retry-After")))
            return await _notice(response)
