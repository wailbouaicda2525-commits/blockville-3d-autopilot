#!/usr/bin/env python3
"""Perceptual visual-uniqueness checks for Watch Block Ville miniatures.

Cryptographic hashes prove that files differ.  They do not prove that two covers
look different.  This module deliberately fingerprints the centered 9:16 design,
blurs away wording-level details, and compares layout, luminance, edges, and
spatial colour before any platform upload is allowed.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from PIL import Image, ImageFilter, ImageOps

FINGERPRINT_VERSION = "blockville-visual-v1"
NORMALIZED_SIZE = (144, 256)
HASH_BITS = 16 * 16

# These thresholds intentionally reject template copies whose only meaningful
# changes are words, an episode number, JPEG encoding, or a small colour tweak.
MAX_VISUAL_SCORE = 0.900
MAX_LAYOUT_SIMILARITY = 0.960
MAX_STRICT_LAYOUT_SIMILARITY = 0.985
MIN_COLOUR_FOR_LAYOUT_MATCH = 0.66


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalized_cover(image: Image.Image, composition: str) -> Image.Image:
    """Normalize either the centered Shorts core or the complete 16:9 poster."""
    image = image.convert("RGB")
    if composition == "full-16x9":
        return ImageOps.fit(image, (256, 144), method=Image.Resampling.LANCZOS)
    if composition != "center-9x16":
        raise RuntimeError(f"Unknown miniature fingerprint composition: {composition}")
    width, height = image.size
    target_ratio = 9.0 / 16.0
    ratio = width / float(max(1, height))
    if ratio > target_ratio:
        crop_width = max(1, int(round(height * target_ratio)))
        left = max(0, (width - crop_width) // 2)
        image = image.crop((left, 0, left + crop_width, height))
    elif ratio < target_ratio:
        crop_height = max(1, int(round(width / target_ratio)))
        top = max(0, (height - crop_height) // 2)
        image = image.crop((0, top, width, top + crop_height))
    return ImageOps.fit(image, NORMALIZED_SIZE, method=Image.Resampling.LANCZOS)


def _pixels(image: Image.Image):
    getter = getattr(image, "get_flattened_data", None)
    return list(getter() if getter else image.getdata())


def _bits_to_hex(bits: list[bool]) -> str:
    value = 0
    for bit in bits:
        value = (value << 1) | int(bool(bit))
    return f"{value:0{(len(bits) + 3) // 4}x}"


def _average_hash(image: Image.Image, *, blur: float = 0.0) -> str:
    gray = image.convert("L")
    if blur:
        gray = gray.filter(ImageFilter.GaussianBlur(radius=blur))
    gray = gray.resize((16, 16), Image.Resampling.LANCZOS)
    pixels = _pixels(gray)
    average = sum(pixels) / float(len(pixels))
    return _bits_to_hex([pixel >= average for pixel in pixels])


def _difference_hash(image: Image.Image) -> str:
    gray = image.convert("L").filter(ImageFilter.GaussianBlur(radius=2.2))
    gray = gray.resize((17, 16), Image.Resampling.LANCZOS)
    pixels = _pixels(gray)
    bits: list[bool] = []
    for y in range(16):
        row = y * 17
        for x in range(16):
            bits.append(pixels[row + x] >= pixels[row + x + 1])
    return _bits_to_hex(bits)


def _colour_grid(image: Image.Image) -> str:
    # Preserve the normalized orientation while ignoring text/JPEG noise.
    grid_size = (12, 8) if image.width > image.height else (8, 12)
    grid = image.filter(ImageFilter.GaussianBlur(radius=4.0)).resize(
        grid_size, Image.Resampling.BILINEAR
    )
    return bytes(channel for pixel in _pixels(grid) for channel in pixel).hex()


def build_visual_fingerprint(
    path: str | Path, composition: str = "center-9x16"
) -> dict[str, Any]:
    """Build a compact, JSON-safe perceptual fingerprint for a cover image."""
    source = Path(path)
    with Image.open(source) as opened:
        original_size = list(opened.size)
        normalized = _normalized_cover(opened, composition)
    return {
        "version": FINGERPRINT_VERSION,
        "normalized": composition,
        "source_size": original_size,
        "layout_hash": _average_hash(normalized, blur=10.0),
        "luminance_hash": _average_hash(normalized),
        "difference_hash": _difference_hash(normalized),
        "colour_grid": _colour_grid(normalized),
    }


def _hamming_similarity(left: str, right: str, bits: int = HASH_BITS) -> float:
    try:
        distance = (int(left, 16) ^ int(right, 16)).bit_count()
    except (TypeError, ValueError):
        raise RuntimeError("Malformed miniature perceptual hash")
    return max(0.0, min(1.0, 1.0 - (distance / float(bits))))


def _colour_similarity(left: str, right: str) -> float:
    try:
        left_bytes = bytes.fromhex(left)
        right_bytes = bytes.fromhex(right)
    except (TypeError, ValueError):
        raise RuntimeError("Malformed miniature spatial-colour fingerprint")
    if not left_bytes or len(left_bytes) != len(right_bytes):
        raise RuntimeError("Incompatible miniature spatial-colour fingerprints")
    mean_difference = sum(abs(a - b) for a, b in zip(left_bytes, right_bytes)) / (
        len(left_bytes) * 255.0
    )
    return max(0.0, min(1.0, 1.0 - mean_difference))


def visual_similarity(candidate: dict, prior: dict) -> dict[str, float | bool]:
    """Compare two v1 fingerprints and report whether they are template copies."""
    if not isinstance(candidate, dict) or not isinstance(prior, dict):
        raise RuntimeError("Miniature visual fingerprint is missing")
    if candidate.get("version") != FINGERPRINT_VERSION or prior.get("version") != FINGERPRINT_VERSION:
        raise RuntimeError(
            f"Unsupported miniature fingerprint version: {candidate.get('version')!r} / {prior.get('version')!r}"
        )
    layout = _hamming_similarity(candidate.get("layout_hash", ""), prior.get("layout_hash", ""))
    luminance = _hamming_similarity(
        candidate.get("luminance_hash", ""), prior.get("luminance_hash", "")
    )
    difference = _hamming_similarity(
        candidate.get("difference_hash", ""), prior.get("difference_hash", "")
    )
    colour = _colour_similarity(candidate.get("colour_grid", ""), prior.get("colour_grid", ""))
    score = 0.52 * layout + 0.18 * luminance + 0.10 * difference + 0.20 * colour
    near_duplicate = bool(
        score >= MAX_VISUAL_SCORE
        or layout >= MAX_STRICT_LAYOUT_SIMILARITY
        or (layout >= MAX_LAYOUT_SIMILARITY and colour >= MIN_COLOUR_FOR_LAYOUT_MATCH)
        # Same dominant colours + same blurred composition catches the exact
        # EP02–EP04 defect even when changing the wording perturbs edge hashes.
        or (colour >= 0.95 and layout >= 0.86 and luminance >= 0.84)
    )
    return {
        "score": round(score, 6),
        "layout_similarity": round(layout, 6),
        "luminance_similarity": round(luminance, 6),
        "difference_similarity": round(difference, 6),
        "colour_similarity": round(colour, 6),
        "near_duplicate": near_duplicate,
    }
