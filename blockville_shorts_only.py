#!/usr/bin/env python3
"""Owner policy: Watch Block Ville publishes **Shorts only**. Long-form is off.

Every long-form entry point (12–15 min movies, full-season complete movies and the
``--mode longform`` run) calls :func:`assert_shorts_only` and fails closed.  The
guard can only be bypassed intentionally by exporting
``BLOCKVILLE_LONGFORM_ENABLED=1``, which no workflow sets.
"""
from __future__ import annotations

import os

LONGFORM_FLAG = "BLOCKVILLE_LONGFORM_ENABLED"
POLICY_NOTE = (
    "Long-form publishing is permanently disabled (owner policy 2026-12-01): "
    "Watch Block Ville publishes Shorts/Reels/TikTok only."
)


def longform_enabled() -> bool:
    return os.environ.get(LONGFORM_FLAG, "").strip() == "1"


def assert_shorts_only(entry_point: str) -> None:
    """Raise unless the owner explicitly re-enabled long-form."""
    if longform_enabled():
        print(f"[SHORTS ONLY] Long-form explicitly enabled for {entry_point}.", flush=True)
        return
    raise RuntimeError(f"[SHORTS ONLY] {entry_point} blocked. {POLICY_NOTE}")


if __name__ == "__main__":
    print(POLICY_NOTE)
    raise SystemExit(0 if not longform_enabled() else 1)
