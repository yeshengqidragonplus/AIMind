"""Hot content / hot result cache — deliberately a no-op for now.

The interface exists so a real cache (keyed by content git-hash, driven by the
same access_count hotness signal as collection promotion) can slot in when
retrieval is measurably slow. Do not wire this up preemptively.
"""

from __future__ import annotations


class NoopCache:
    def get(self, key: str):
        return None

    def put(self, key: str, value) -> None:
        pass
