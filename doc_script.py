#!/usr/bin/env python3
"""BLOCKVILLE DOCUMENTARY — doc_script.py

Stage ② of the long-form pipeline: turn a *reviewed* evidence dossier into a
**beat sheet and a cut plan**.

The storytelling rules are mechanical on purpose. "Write a good script" is not a
rule an agent can follow; "every beat cites a claim, no beat runs over 140 words,
acted in six acts, every open loop closes later" is.

Story craft encoded here (English narration, 150 wpm):

* six acts — cold open · before · the spark · the machine · the turn · meaning
* the cold open is at most 45 s and the first beat is always act 1
* one sentence = one idea, ≤ 18 words (longer is a warning: it reads badly)
* an open loop is declared by ``"loop": "q1"`` and must be closed later by
  ``"closes": "q1"``; a loop that is never closed is refused
* a loop that waits more than 45 s for its next sibling is a warning

Montage craft encoded here (``plan_shots``):

* one beat = one idea = one claim, cut into shots of ~4.5 s
* no shot shorter than 2 s (a document nobody can read is not a shot)
* Ken Burns push alternates in/out from shot to shot
* hard cuts inside an act, a dip to black between acts
* a beat with no archival asset becomes a typographic card, never a black frame

Stdlib only. Output: ``state/doc_topics/<slug>/timeline.json``::

    python3 doc_script.py --build state/doc_topics/hitler-1933/dossier.json
    python3 doc_script.py --build ... --out /tmp/timeline.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import doc_evidence as evidence

SCHEMA_VERSION = 1
WPM = 150.0
MIN_SHOT_SECONDS = 2.0
TARGET_SHOT_SECONDS = 4.5
MAX_BEAT_WORDS = 140
MAX_SENTENCE_WORDS = 18
COLD_OPEN_MAX_SECONDS = 45.0
LOOP_GAP_WARN_SECONDS = 45.0
MIN_BEAT_SECONDS = 2.0

ACTS = {
    1: "cold-open",
    2: "before",
    3: "the-spark",
    4: "the-machine",
    5: "the-turn",
    6: "meaning",
}
REQUIRED_ACTS = (1, 2, 3, 4, 5)

SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


class ScriptRejected(RuntimeError):
    """Raised when a dossier cannot be cut into a professional timeline."""


# --------------------------------------------------------------------------- #
# text utilities
# --------------------------------------------------------------------------- #
def words(text: str) -> int:
    return len([w for w in re.split(r"\s+", str(text or "").strip()) if w])


def sentences(text: str) -> list[str]:
    return [s for s in SENTENCE_RE.split(str(text or "").strip()) if s.strip()]


def speak_seconds(text: str, wpm: float = WPM) -> float:
    """Narration duration at the series pace, never below one readable beat."""
    return max(MIN_BEAT_SECONDS, round(words(text) / wpm * 60.0, 2))


def _beat_seconds(line: dict) -> float:
    explicit = line.get("seconds")
    if isinstance(explicit, (int, float)) and explicit > 0:
        return round(float(explicit), 2)
    return speak_seconds(line.get("text") or "")


# --------------------------------------------------------------------------- #
# montage plan
# --------------------------------------------------------------------------- #
def _split_seconds(total: float, parts: int) -> list[float]:
    parts = max(1, parts)
    base = round(total / parts, 2)
    lengths = [base] * parts
    drift = round(total - sum(lengths), 2)
    lengths[-1] = round(lengths[-1] + drift, 2)
    return lengths


def shot_kind(asset: dict | None) -> str:
    if not asset:
        return "card"
    kind = str(asset.get("type") or "photo")
    return {
        "photo": "photo-ken-burns",
        "document": "document-push",
        "map": "map-draw",
        "chart": "chart-build",
        "footage": "clip",
        "artwork": "photo-ken-burns",
        "audio": "card",
    }.get(kind, "photo-ken-burns")


def plan_shots(beat: dict, assets_by_id: dict[str, dict], push_start: str = "in") -> list[dict]:
    """Cut one beat into readable shots, alternating the camera push."""
    seconds = beat["seconds"]
    asset_ids = [a for a in (beat.get("assets") or [])]
    count = max(1, int(round(seconds / TARGET_SHOT_SECONDS)))
    count = max(1, min(count, int(seconds // MIN_SHOT_SECONDS) or 1))
    lengths = _split_seconds(seconds, count)

    shots: list[dict] = []
    push = push_start
    for index, length in enumerate(lengths):
        asset_id = asset_ids[index % len(asset_ids)] if asset_ids else None
        asset = assets_by_id.get(asset_id) if asset_id else None
        kind = shot_kind(asset)
        shots.append(
            {
                "index": index,
                "asset": asset_id,
                "kind": kind,
                "seconds": length,
                "push": push if kind in {"photo-ken-burns", "document-push"} else None,
                # cue the editor hears, not decoration: one accent per document
                "accent": "stamp" if kind == "document-push" else "",
            }
        )
        push = "out" if push == "in" else "in"
    return shots


# --------------------------------------------------------------------------- #
# the beat sheet
# --------------------------------------------------------------------------- #
def build_timeline(dossier: dict) -> dict:
    """Dossier -> acts, beats, shots. Raises ``ScriptRejected`` when unusable."""
    report = evidence.assert_renderable(dossier)  # the dossier gate comes first
    script = dossier.get("script") or []
    assets_by_id = {str(a.get("id")): a for a in (dossier.get("assets") or [])}
    claims_by_id = {str(c.get("id")): c for c in (dossier.get("claims") or [])}

    errors: list[str] = []
    warnings: list[str] = []
    beats: list[dict] = []
    clock = 0.0
    opened: dict[str, float] = {}
    closed: set[str] = set()
    push = "in"
    act_start: dict[int, float] = {}
    act_end: dict[int, float] = {}

    for index, line in enumerate(script):
        label = f"script[{index}]"
        text = str(line.get("text") or "").strip()
        if not text:
            errors.append(f"E_BEAT_EMPTY: {label} has no narration")
            continue

        act = line.get("act")
        if act not in ACTS:
            errors.append(f"E_BEAT_ACT: {label} act={act!r} must be 1..6 ({', '.join(ACTS.values())})")
            continue

        if words(text) > MAX_BEAT_WORDS:
            errors.append(
                f"E_BEAT_TOO_LONG: {label} is {words(text)} words; a beat is at most {MAX_BEAT_WORDS}"
            )

        for sentence in sentences(text):
            if words(sentence) > MAX_SENTENCE_WORDS:
                warnings.append(
                    f"W_SENTENCE_LONG: {label} has a {words(sentence)}-word sentence "
                    f"(≤ {MAX_SENTENCE_WORDS} reads aloud better)"
                )

        seconds = _beat_seconds(line)
        if seconds > 90:
            warnings.append(f"W_BEAT_LONG: {label} runs {seconds}s; consider splitting the idea")

        loop = str(line.get("loop") or "").strip()
        if loop:
            if loop in opened and loop not in closed:
                warnings.append(f"W_LOOP_GAP: {loop} reopened before it was closed")
            opened.setdefault(loop, clock)
        closes = str(line.get("closes") or "").strip()
        if closes:
            if closes not in opened:
                errors.append(f"E_LOOP_UNKNOWN: {label} closes {closes!r} which was never opened")
            else:
                closed.add(closes)
                gap = clock - opened[closes]
                if gap > LOOP_GAP_WARN_SECONDS:
                    warnings.append(
                        f"W_LOOP_WAIT: {closes} stayed open {gap:.0f}s (target ≤ {LOOP_GAP_WARN_SECONDS:.0f}s)"
                    )

        beat = {
            "id": str(line.get("id") or f"b{index + 1:02d}"),
            "act": int(act),
            "act_name": ACTS[int(act)],
            "text": text,
            "words": words(text),
            "seconds": seconds,
            "start": round(clock, 2),
            "end": round(clock + seconds, 2),
            "claims": [str(c) for c in (line.get("claims") or [])],
            "assets": [str(a) for a in (line.get("assets") or [])],
            "loop": loop or None,
            "closes": closes or None,
        }
        if not beat["claims"]:
            errors.append(f"E_BEAT_NO_CLAIM: {label} narrates without a claim")
        if not beat["assets"]:
            warnings.append(f"W_BEAT_NO_ASSET: {label} has no archival asset; it becomes a type card")

        beat["shots"] = plan_shots(beat, assets_by_id, push_start=push)
        push = "out" if push == "in" else "in"
        beats.append(beat)

        act_start.setdefault(int(act), round(clock, 2))
        act_end[int(act)] = round(clock + seconds, 2)
        clock = round(clock + seconds, 2)

    if not beats:
        errors.append("E_SCRIPT_EMPTY: no usable beat in the script")
        raise ScriptRejected("no beats:\n  - " + "\n  - ".join(errors))

    if beats[0]["act"] != 1:
        errors.append("E_COLD_OPEN: the first beat must be act 1 (the cold open)")
    cold_open = sum(b["seconds"] for b in beats if b["act"] == 1)
    if cold_open > COLD_OPEN_MAX_SECONDS:
        warnings.append(f"W_COLD_OPEN_LONG: cold open runs {cold_open:.0f}s (≤ {COLD_OPEN_MAX_SECONDS:.0f}s)")

    present = {b["act"] for b in beats}
    missing = [a for a in REQUIRED_ACTS if a not in present]
    if missing:
        errors.append(
            "E_ACTS_MISSING: no beat for "
            + ", ".join(f"act {a} ({ACTS[a]})" for a in missing)
        )

    if not any(b["closes"] for b in beats) and len(beats) > 8:
        warnings.append("W_NO_LOOP: nothing is opened and closed; the episode has no spine")

    for loop_id, opened_at in opened.items():
        if loop_id not in closed:
            errors.append(f"E_LOOP_UNCLOSED: {loop_id!r} opened at {opened_at:.0f}s is never closed")

    # ordering: acts must not ping-pong
    order = [b["act"] for b in beats]
    if order != sorted(order):
        warnings.append("W_ACT_ORDER: acts are not in narrative order")

    total = round(clock, 2)
    target = float((dossier.get("topic") or {}).get("target_minutes") or 12)
    if total < target * 60 * 0.5:
        errors.append(f"E_RUNTIME_SHORT: {total:.0f}s is under half of the {target:.0f}-minute target")
    elif total > target * 60 * 1.15:
        warnings.append(f"W_RUNTIME_LONG: {total:.0f}s is over the {target:.0f}-minute target")

    if errors:
        raise ScriptRejected("the script cannot be cut:\n  - " + "\n  - ".join(errors))

    shots = [shot for beat in beats for shot in beat["shots"]]
    total_shot_seconds = sum(s["seconds"] for s in shots) or 1.0
    acts = [
        {
            "act": act,
            "name": ACTS[act],
            "start": act_start.get(act),
            "end": act_end.get(act),
            "beats": sum(1 for b in beats if b["act"] == act),
            "transition_out": "dip-to-black" if act != max(present) else "end-card",
        }
        for act in sorted(present)
    ]

    timeline = {
        "schema_version": SCHEMA_VERSION,
        "slug": (dossier.get("topic") or {}).get("slug"),
        "title": (dossier.get("topic") or {}).get("title"),
        "thesis": (dossier.get("topic") or {}).get("thesis"),
        "language": (dossier.get("topic") or {}).get("language"),
        "dossier_fingerprint": report["stats"]["fingerprint"],
        "wpm": WPM,
        "total_seconds": total,
        "total_words": sum(b["words"] for b in beats),
        "acts": acts,
        "beats": beats,
        "stats": {
            "beats": len(beats),
            "shots": len(shots),
            "avg_shot_seconds": round(total_shot_seconds / len(shots), 2),
            "shortest_shot_seconds": min(s["seconds"] for s in shots),
            "cold_open_seconds": cold_open,
            "loops_opened": len(opened),
            "loops_closed": len(closed),
        },
        "warnings": warnings,
    }
    return timeline


def assert_cuttable(dossier: dict) -> dict:
    """Fail closed: a rejected script never reaches the renderer."""
    try:
        return build_timeline(dossier)
    except ScriptRejected:
        raise


def timeline_path(slug: str) -> Path:
    return evidence.TOPICS_DIR / slug / "timeline.json"


def write_timeline(timeline: dict, path: Path | None = None) -> Path:
    target = path or timeline_path(str(timeline.get("slug")))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(timeline, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def load_timeline(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def summarise(timeline: dict) -> str:
    stats = timeline["stats"]
    lines = [
        f"{timeline['title']} — {timeline['total_seconds'] / 60:.1f} min, "
        f"{stats['beats']} beats, {stats['shots']} shots "
        f"(avg {stats['avg_shot_seconds']}s, min {stats['shortest_shot_seconds']}s)",
        f"cold open {stats['cold_open_seconds']}s · loops {stats['loops_closed']}/{stats['loops_opened']} closed",
    ]
    for act in timeline["acts"]:
        lines.append(
            f"  act {act['act']} {act['name']:<11} {act['start']:>7.1f}s → {act['end']:>7.1f}s "
            f"({act['beats']} beats, {act['transition_out']})"
        )
    for warning in timeline["warnings"]:
        lines.append(f"  ! {warning}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Beat sheet + cut plan from a dossier")
    parser.add_argument("--build", metavar="DOSSIER", help="dossier.json to cut")
    parser.add_argument("--out", metavar="PATH", help="where to write timeline.json")
    parser.add_argument("--json", action="store_true", help="print the timeline instead of a summary")
    args = parser.parse_args(argv)

    if not args.build:
        parser.print_help()
        return 2

    dossier = evidence.load_dossier(args.build)
    try:
        timeline = build_timeline(dossier)
    except evidence.DossierRejected as exc:
        print(f"[DOC] DOSSIER REFUSED\n{exc}", file=sys.stderr)
        return 1
    except ScriptRejected as exc:
        print(f"[DOC] SCRIPT REFUSED\n{exc}", file=sys.stderr)
        return 1

    path = write_timeline(timeline, Path(args.out) if args.out else None)
    if args.json:
        print(json.dumps(timeline, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(summarise(timeline))
        print(f"[DOC] timeline written: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
