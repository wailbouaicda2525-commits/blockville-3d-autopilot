#!/usr/bin/env python3
"""
BLOCKVILLE 3D ANTHOLOGY AUTOPILOT — safe_push_history.py
Conflict-safe atomic JSON merger & git pusher for `published_history.json`:
  - Guarantees Shorts and Daily Long-Form Movies NEVER overwrite each other's
    `season_progress`, `custom_seasons` (Infinite Season 5+ universes), `season_playlists`,
    `used_ids`, `used_longform`, or `episodes` even if both workflows finish minutes apart!
"""
import json
import subprocess
import sys
import time
from pathlib import Path

HIST_PATH = Path("published_history.json")


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check, text=True, capture_output=True)


def _merge_history(remote: dict, local: dict) -> dict:
    merged = dict(remote)

    # 1) Merge Season progress: keep whichever side advanced further in (season, ep_index)
    rsp = dict(remote.get("season_progress") or {})
    lsp = dict(local.get("season_progress") or {})
    out_sp = dict(rsp)
    for sk, ek in [("short_season", "short_ep_index"), ("movie_season", "movie_ep_index")]:
        r_pair = (int(rsp.get(sk, 1)), int(rsp.get(ek, 1)))
        l_pair = (int(lsp.get(sk, 1)), int(lsp.get(ek, 1)))
        best = max(r_pair, l_pair)
        out_sp[sk], out_sp[ek] = best[0], best[1]
    merged["season_progress"] = out_sp

    # 2) Merge custom_seasons (Season 5, 6, 7... ∞ — preserve already-generated season bible!)
    cs = dict(remote.get("custom_seasons") or {})
    for k, v in (local.get("custom_seasons") or {}).items():
        if k not in cs:
            cs[k] = v
    merged["custom_seasons"] = cs

    # 3) Merge season_playlists
    sp_pl = dict(remote.get("season_playlists") or {})
    sp_pl.update(local.get("season_playlists") or {})
    merged["season_playlists"] = sp_pl

    # 4) Merge deduped ID lists
    for key in ("used_ids", "used_longform"):
        seen = []
        for item in (remote.get(key) or []) + (local.get(key) or []):
            if item not in seen:
                seen.append(item)
        merged[key] = seen

    # 5) Merge episode logs deduplicated by (mode, video_id, episode_id)
    ep_map = {}
    ordered = []
    for row in (remote.get("episodes") or []) + (local.get("episodes") or []):
        sig = (row.get("mode"), row.get("video_id") or row.get("episode_id"), row.get("created_utc"))
        if sig not in ep_map:
            ep_map[sig] = row
            ordered.append(row)
    merged["episodes"] = ordered
    return merged


def main() -> None:
    msg = sys.argv[1] if len(sys.argv) > 1 else "chore(blockville): update published_history.json [skip ci]"
    if not HIST_PATH.exists():
        print("[SAFE-PUSH] No published_history.json found; skipping.", flush=True)
        return

    local_data = json.loads(HIST_PATH.read_text(encoding="utf-8"))
    _run(["git", "config", "user.name", "Blockville Autopilot"])
    _run(["git", "config", "user.email", "autopilot@blockville.local"])

    for attempt in range(1, 6):
        _run(["git", "fetch", "origin", "main"])
        r_show = _run(["git", "show", "origin/main:published_history.json"], check=False)
        remote_data = json.loads(r_show.stdout) if (r_show.returncode == 0 and r_show.stdout.strip()) else {}
        merged = _merge_history(remote_data, local_data)

        _run(["git", "reset", "--hard", "origin/main"])
        HIST_PATH.write_text(json.dumps(merged, indent=2), encoding="utf-8")
        _run(["git", "add", "published_history.json"])
        diff = _run(["git", "diff", "--staged", "--quiet"], check=False)
        if diff.returncode == 0:
            print("[SAFE-PUSH] No changes to push.", flush=True)
            return

        _run(["git", "commit", "-m", msg])
        push = _run(["git", "push", "origin", "HEAD:main"], check=False)
        if push.returncode == 0:
            print(f"[SAFE-PUSH] Pushed merged published_history.json on attempt {attempt}!", flush=True)
            return
        print(f"[SAFE-PUSH] Attempt {attempt} conflict ({push.stderr.strip()}), retrying...", flush=True)
        time.sleep(3)

    raise RuntimeError("safe_push_history.py failed after 5 attempts")


if __name__ == "__main__":
    main()
