"""HTTP client sederhana dengan rate-limit + retry."""
import random
import threading
import time

import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


class RateLimited:
    """Jaga jarak antar request (thread-safe)."""

    def __init__(self, min_interval: float, jitter: float = 0.15):
        self.min_interval = min_interval
        self.jitter = jitter
        self._next = 0.0
        self._lock = threading.Lock()
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA})

    def _wait_slot(self):
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next)
            self._next = slot + self.min_interval + random.uniform(0, self.jitter)
        delay = slot - time.monotonic()
        if delay > 0:
            time.sleep(delay)

    def get(self, url, *, params=None, headers=None, timeout=20, retries=2, backoff=8.0):
        last = None
        for attempt in range(retries + 1):
            self._wait_slot()
            try:
                r = self.session.get(url, params=params, headers=headers, timeout=timeout)
                if r.status_code == 429:
                    time.sleep(backoff * (attempt + 1))
                    last = r
                    continue
                if r.status_code >= 500:
                    time.sleep(1.5 * (attempt + 1))
                    last = r
                    continue
                return r
            except requests.RequestException as e:  # noqa: BLE001
                last = e
                time.sleep(1.5 * (attempt + 1))
        return last

    def post(self, url, *, json=None, timeout=20, retries=1):
        last = None
        for attempt in range(retries + 1):
            try:
                r = self.session.post(url, json=json, timeout=timeout)
                if r.status_code in (429, 502, 503):
                    time.sleep(2 * (attempt + 1))
                    last = r
                    continue
                return r
            except requests.RequestException as e:  # noqa: BLE001
                last = e
                time.sleep(1.0)
        return last


# GeckoTerminal free ~30 req/menit -> jarak 2.05s
GT_CLIENT = RateLimited(2.05, jitter=0.2)
# DexScreener ~300 req/menit -> jarak longgar
DS_CLIENT = RateLimited(0.30, jitter=0.1)
# Misc (pump.fun / RPC / jina)
MISC_CLIENT = RateLimited(0.5, jitter=0.2)
