"""Polite HTTP client: robots.txt checks, rate limiting, retries, honest User-Agent."""
from __future__ import annotations

import os
import time
import urllib.robotparser
from urllib.parse import urlparse

import requests

# Contact is read from the environment so no personal details live in the repo.
CONTACT = os.environ.get("SCRAPER_CONTACT", "contact-not-set")
USER_AGENT = f"PublicConstructionDataBot/1.0 (public data research; contact: {CONTACT})"


class PoliteClient:
    def __init__(self, min_delay: float = 2.0, timeout: float = 30.0, max_retries: int = 3):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json, text/html;q=0.9"})
        self.min_delay = min_delay
        self.timeout = timeout
        self.max_retries = max_retries
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def _robots_for(self, url: str) -> urllib.robotparser.RobotFileParser | None:
        parts = urlparse(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                resp = self.session.get(f"{origin}/robots.txt", timeout=self.timeout)
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                    self._robots[origin] = rp
                elif resp.status_code in (401, 403):
                    self._robots[origin] = None  # treat as disallowed
                else:
                    self._robots[origin] = rp  # no robots.txt: allowed
            except requests.RequestException:
                self._robots[origin] = None
        return self._robots[origin]

    def allowed(self, url: str) -> bool:
        rp = self._robots_for(url)
        if rp is None:
            return False
        return rp.can_fetch(USER_AGENT, url)

    def _throttle(self, host: str) -> None:
        last = self._last_request.get(host)
        if last is not None:
            wait = self.min_delay - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
        self._last_request[host] = time.monotonic()

    def get(self, url: str, params: dict | None = None) -> requests.Response | None:
        """Return the response, or None if robots.txt disallows it or retries are exhausted."""
        if not self.allowed(url):
            print(f"[skip] robots.txt disallows or blocks: {url}")
            return None
        host = urlparse(url).netloc
        for attempt in range(1, self.max_retries + 1):
            self._throttle(host)
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                print(f"[retry {attempt}] {url}: {exc}")
                time.sleep(2 ** attempt)
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                print(f"[retry {attempt}] {url}: HTTP {resp.status_code}")
                time.sleep(2 ** attempt * 5)
                continue
            if resp.status_code >= 400:
                print(f"[error] {url}: HTTP {resp.status_code}")
                return None
            return resp
        return None
