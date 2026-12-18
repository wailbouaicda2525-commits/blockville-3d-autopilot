#!/usr/bin/env python3
"""BLOCKVILLE DOCUMENTARY — doc_evidence.py

The **Evidence Dossier** is the only way a historical documentary episode is
allowed to exist in this repository. A render may not start until every claim in
the script points at a source that a viewer could check, and every archival asset
carries a licence that permits a monetised YouTube upload.

That is the whole difference between a documentary and an AI slideshow: the
dossier is reviewed before the video exists, and it stays in git afterwards as
the audit trail for the episode.

Stdlib only, so a workflow can validate a dossier in a few seconds before any
renderer dependency is installed::

    python3 doc_evidence.py --init hitler-1933 --title "How Hitler Took Power" \\
        --period 1933-1934 --lang en
    python3 doc_evidence.py --check state/doc_topics/hitler-1933/dossier.json
    python3 doc_evidence.py --report state/doc_topics/hitler-1933/dossier.json

Policy (owner, 2026-12-04): long-form, English narration, institutional sources.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
TOPICS_DIR = Path("state/doc_topics")

# Tier 1 = institutional archives and memorial museums. A claim that matters must
# be backed by at least one of these (or by two independent tier-2 sources).
TIER1_DOMAINS = (
    "ushmm.org",
    "yadvashem.org",
    "bundesarchiv.de",
    "archives.gov",
    "iwm.org.uk",
    "loc.gov",
    "nationalarchives.gov.uk",
    "ushmm",
    "bundesarchiv",
)
TIER2_DOMAINS = (".edu", ".ac.uk", "jstor.org", "cambridge.org", "oup.com", "tandfonline.com")
ALLOWED_LICENSES = {
    "public-domain",
    "cc0",
    "cc-by",
    "cc-by-sa",
    "licensed-stock",
    "own-work",
    "permission-granted",
}
ASSET_TYPES = {"photo", "footage", "document", "map", "artwork", "audio", "chart"}
CONFIDENCE = {"high", "medium", "low"}
REQUIRED_TOPIC_FIELDS = ("slug", "title", "thesis", "period", "language")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")


class DossierRejected(RuntimeError):
    """Raised when the dossier is not allowed to become a video."""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- #
# scaffolding
# --------------------------------------------------------------------------- #
def new_dossier(slug: str, title: str, period: str, language: str = "en",
                thesis: str = "") -> dict:
    """An empty, explicitly *draft* dossier — never renderable by construction."""
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "draft",
        "topic": {
            "slug": slug,
            "title": title,
            "thesis": thesis,
            "period": period,
            "language": language,
            "format": "longform-16x9",
            "target_minutes": 12,
        },
        "ethics": {
            "reviewed_by": "",
            "reviewed_at": "",
            "denial_checked": False,
            "glorification_checked": False,
            "violence_warning": True,
            "educational_label": True,
        },
        "claims": [],
        "assets": [],
        "script": [],
        "created_at_utc": now_iso(),
        "notes": "Fill claims + assets from institutional sources, then run --check.",
    }


def dossier_path(slug: str) -> Path:
    return TOPICS_DIR / slug / "dossier.json"


def write_dossier(dossier: dict, path: Path | None = None) -> Path:
    target = path or dossier_path(dossier["topic"]["slug"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(dossier, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def load_dossier(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dossier_fingerprint(dossier: dict) -> str:
    """Stable hash of the dossier content — printed in the episode receipt."""
    payload = json.dumps(dossier, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# source grading
# --------------------------------------------------------------------------- #
def source_tier(url: str) -> str:
    """``tier1`` institutional archive · ``tier2`` academic · ``tier3`` anything else."""
    lowered = str(url or "").lower()
    if any(domain in lowered for domain in TIER1_DOMAINS):
        return "tier1"
    if any(domain in lowered for domain in TIER2_DOMAINS):
        return "tier2"
    return "tier3"


def _is_url(value: str) -> bool:
    return bool(re.match(r"^https?://[^\s]+\.[^\s]+", str(value or "").strip()))


# --------------------------------------------------------------------------- #
# the gate
# --------------------------------------------------------------------------- #
def audit_dossier(dossier: dict) -> dict:
    """Return ``{"errors": [...], "warnings": [...], "stats": {...}}``."""
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(dossier, dict):
        return {"errors": ["E_SCHEMA: dossier is not a JSON object"], "warnings": [], "stats": {}}
    if int(dossier.get("schema_version") or 0) != SCHEMA_VERSION:
        errors.append(f"E_SCHEMA: schema_version must be {SCHEMA_VERSION}")

    topic = dossier.get("topic") or {}
    for field in REQUIRED_TOPIC_FIELDS:
        if not str(topic.get(field) or "").strip():
            errors.append(f"E_TOPIC: topic.{field} is required")
    if topic.get("slug") and not SLUG_RE.match(str(topic["slug"])):
        errors.append("E_TOPIC: topic.slug must be lowercase letters, digits and dashes")
    if str(topic.get("language") or "en").lower() != "en":
        errors.append("E_TOPIC: this pipeline publishes English narration only")

    # ---- claims ---------------------------------------------------------- #
    claims = dossier.get("claims") or []
    if not claims:
        errors.append("E_CLAIMS: at least one sourced claim is required")
    seen_claim_ids: set[str] = set()
    tier1_claims = 0
    for index, claim in enumerate(claims):
        cid = str(claim.get("id") or "").strip()
        label = cid or f"claims[{index}]"
        if not cid:
            errors.append(f"E_CLAIM_ID: {label} has no id")
        elif cid in seen_claim_ids:
            errors.append(f"E_CLAIM_ID_DUP: {cid} appears twice")
        else:
            seen_claim_ids.add(cid)

        text = str(claim.get("text") or "").strip()
        if len(text) < 12:
            errors.append(f"E_CLAIM_TEXT: {label} needs a real sentence")

        if str(claim.get("confidence") or "") not in CONFIDENCE:
            errors.append(f"E_CLAIM_CONFIDENCE: {label} must be high, medium or low")

        sources = [s for s in (claim.get("sources") or []) if str(s).strip()]
        for url in sources:
            if not _is_url(url):
                errors.append(f"E_CLAIM_SOURCE_URL: {label} source is not a URL: {url}")
        tiers = [source_tier(url) for url in sources]
        has_tier1 = "tier1" in tiers
        if has_tier1:
            tier1_claims += 1
        if not sources:
            errors.append(f"E_CLAIM_NO_SOURCE: {label} has no source")
        elif not has_tier1 and tiers.count("tier2") < 2:
            errors.append(
                f"E_CLAIM_WEAK_SOURCES: {label} needs one institutional (tier 1) source "
                "or two independent academic sources"
            )
        if claim.get("quote") and not has_tier1:
            errors.append(f"E_CLAIM_QUOTE: {label} quotes a source that is not institutional")

    # ---- assets ---------------------------------------------------------- #
    assets = dossier.get("assets") or []
    seen_asset_ids: set[str] = set()
    for index, asset in enumerate(assets):
        aid = str(asset.get("id") or "").strip()
        label = aid or f"assets[{index}]"
        if not aid:
            errors.append(f"E_ASSET_ID: {label} has no id")
        elif aid in seen_asset_ids:
            errors.append(f"E_ASSET_ID_DUP: {aid} appears twice")
        else:
            seen_asset_ids.add(aid)
        if str(asset.get("type") or "") not in ASSET_TYPES:
            errors.append(f"E_ASSET_TYPE: {label} must be one of {sorted(ASSET_TYPES)}")
        if str(asset.get("license") or "") not in ALLOWED_LICENSES:
            errors.append(f"E_ASSET_LICENSE: {label} needs a known licence (got {asset.get('license')!r})")
        if not str(asset.get("attribution") or "").strip():
            errors.append(f"E_ASSET_ATTRIBUTION: {label} must credit its origin")
        if not _is_url(asset.get("source_url") or ""):
            errors.append(f"E_ASSET_SOURCE: {label} needs a source_url")
        if asset.get("usable_on_youtube") is not True:
            errors.append(f"E_ASSET_NOT_USABLE: {label} is not cleared for a monetised upload")

    # ---- script ---------------------------------------------------------- #
    script = dossier.get("script") or []
    if script:
        used_claims: set[str] = set()
        used_assets: set[str] = set()
        for index, line in enumerate(script):
            label = f"script[{index}]"
            narration = str(line.get("text") or "").strip()
            if not narration:
                errors.append(f"E_SCRIPT_EMPTY: {label} has no narration")
            refs = [str(c) for c in (line.get("claims") or [])]
            if not refs:
                errors.append(f"E_SCRIPT_LINE_UNLINKED: {label} cites no claim")
            for ref in refs:
                if ref not in seen_claim_ids:
                    errors.append(f"E_SCRIPT_LINE_UNKNOWN_CLAIM: {label} cites {ref} which does not exist")
                used_claims.add(ref)
            for asset_id in [str(a) for a in (line.get("assets") or [])]:
                if asset_id not in seen_asset_ids:
                    errors.append(f"E_SCRIPT_LINE_UNKNOWN_ASSET: {label} uses {asset_id} which does not exist")
                used_assets.add(asset_id)
        for cid in sorted(seen_claim_ids - used_claims):
            warnings.append(f"W_UNUSED_CLAIM: {cid} is never used by the script")
        for aid in sorted(seen_asset_ids - used_assets):
            warnings.append(f"W_UNUSED_ASSET: {aid} is never used by the script")
    else:
        errors.append("E_SCRIPT: the script is empty")

    # ---- ethics ---------------------------------------------------------- #
    ethics = dossier.get("ethics") or {}
    if not str(ethics.get("reviewed_by") or "").strip():
        errors.append("E_ETHICS_REVIEW: ethics.reviewed_by is empty")
    if not str(ethics.get("reviewed_at") or "").strip():
        errors.append("E_ETHICS_DATE: ethics.reviewed_at is empty")
    for flag, code in (
        ("denial_checked", "E_ETHICS_DENIAL"),
        ("glorification_checked", "E_ETHICS_GLORIFICATION"),
    ):
        if ethics.get(flag) is not True:
            errors.append(f"{code}: ethics.{flag} must be reviewed and set true")
    if tier1_claims < 2:
        errors.append(
            f"E_ETHICS_TIER1: only {tier1_claims} claim(s) cite an institutional source; 2 are required"
        )

    if str(dossier.get("status") or "") != "ready":
        errors.append("E_STATUS: dossier.status must be 'ready' before a render")

    stats = {
        "claims": len(claims),
        "claims_with_tier1": tier1_claims,
        "assets": len(assets),
        "script_lines": len(script),
        "fingerprint": dossier_fingerprint(dossier) if isinstance(dossier, dict) else "",
    }
    return {"errors": errors, "warnings": warnings, "stats": stats}


def assert_renderable(dossier: dict) -> dict:
    """Fail closed: no dossier that fails the audit may ever reach the renderer."""
    report = audit_dossier(dossier)
    if report["errors"]:
        raise DossierRejected(
            "the evidence dossier cannot become a video:\n  - "
            + "\n  - ".join(report["errors"])
        )
    return report


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evidence dossier for a documentary episode.")
    parser.add_argument("--init", metavar="SLUG", help="scaffold a new draft dossier")
    parser.add_argument("--title", default="")
    parser.add_argument("--period", default="")
    parser.add_argument("--thesis", default="")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--check", metavar="PATH", help="validate a dossier (exit 1 on errors)")
    parser.add_argument("--report", metavar="PATH", help="print a human summary")
    parser.add_argument("--force", action="store_true", help="overwrite an existing dossier")
    args = parser.parse_args(argv)

    if args.init:
        path = dossier_path(args.init)
        if path.exists() and not args.force:
            print(f"[DOC] {path} already exists (use --force to overwrite)", file=sys.stderr)
            return 2
        dossier = new_dossier(args.init, args.title or args.init, args.period or "unknown",
                              args.lang, args.thesis)
        write_dossier(dossier, path)
        print(f"[DOC] draft dossier created: {path}")
        print("[DOC] next: fill claims + assets from institutional sources, then --check")
        return 0

    if args.check or args.report:
        dossier = load_dossier(args.check or args.report)
        report = audit_dossier(dossier)
        if args.check:
            print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
            if report["errors"]:
                print(f"[DOC] REJECTED with {len(report['errors'])} error(s)", file=sys.stderr)
                return 1
            print("[DOC] dossier is renderable ✅")
            return 0
        stats = report["stats"]
        print(f"[DOC] {dossier.get('topic', {}).get('title', '?')} · {stats.get('claims', 0)} claims"
              f" ({stats.get('claims_with_tier1', 0)} institutional) · {stats.get('assets', 0)} assets"
              f" · {stats.get('script_lines', 0)} script lines")
        print(f"[DOC] status: {report['stats'].get('fingerprint', '')[:12]} · "
              f"{len(report['errors'])} error(s) · {len(report['warnings'])} warning(s)")
        for item in report["errors"]:
            print(f"  ✗ {item}")
        for item in report["warnings"]:
            print(f"  ⚠ {item}")
        return 1 if report["errors"] else 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
