"""Bounded local cache with optional short-lived Redis entries."""

import hashlib
import json
import logging
from collections import OrderedDict
from threading import Lock
from time import monotonic
from uuid import uuid4

from redis import Redis
from redis.exceptions import RedisError

logger = logging.getLogger("folio.cache")


class Cache:
    def __init__(self, url=None, capacity=256, ttl=300):
        self.remote = (
            Redis.from_url(
                url,
                socket_timeout=0.25,
                socket_connect_timeout=0.25,
                retry_on_timeout=False,
            )
            if url
            else None
        )
        self.lock = Lock()
        self.entries = OrderedDict()
        self.ttl = ttl
        self.capacity = capacity
        self.generation = uuid4().hex

    def invalidate(self):
        with self.lock:
            self.generation = uuid4().hex
            self.entries.clear()

    def key(self, kind, *parts):
        fingerprint = hashlib.sha256(
            json.dumps(parts, sort_keys=True).encode()
        ).hexdigest()
        return f"folio:{self.generation}:{kind}:{fingerprint}"

    def get(self, key):
        with self.lock:
            if key in self.entries:
                expiry, value = self.entries.pop(key)
                if monotonic() < expiry:
                    self.entries[key] = (expiry, value)
                    return json.loads(value)
        if self.remote:
            try:
                raw = self.remote.get(key)
                if raw:
                    return json.loads(raw)
            except (RedisError, ValueError):
                logger.warning("Cache read failed, recomputing locally.")
        return None

    def put(self, key, data):
        raw = json.dumps(data, separators=(",", ":"))
        with self.lock:
            self.entries[key] = (monotonic() + self.ttl, raw)
            self.entries.move_to_end(key)
            while len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
        if self.remote:
            try:
                self.remote.setex(key, self.ttl, raw)
            except RedisError:
                logger.warning("Cache write failed, using local storage.")

    def close(self):
        if self.remote:
            self.remote.close()
