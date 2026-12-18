# Long-form documentary pipeline (English)

Owner decision (2026-12-04): the history documentaries are **long-form 16:9,
English narration**. This is a **separate pipeline** from the Blockville Shorts
stream — it has its own dossier, its own ledger, its own workflow, and it can
never publish through the Shorts path (and the Shorts path can never publish a
long-form).

## Why a separate pipeline

* The Shorts policy says "Shorts only, long-form disabled" — that rule stays true
  for Blockville. The documentary series gets its own approval token instead of
  weakening the existing guard.
* Different rhythm: a documentary is researched and reviewed, then rendered once.
  Blockville is a factory of 90-second episodes.
* Different risk: a wrong Short is a bad joke; a wrong history video is a
  defamation and a demonetisation problem. Hence the evidence gate below.

## The house skill

`skills/history-documentary/SKILL.md` is the working method: narration rules,
montage rules, design tokens, QA gates and the six-day production rhythm. The code
below is what enforces it.

Design previews (1920×1080, downscaled for the repo): `docs/preview/01-title.jpg`,
`02-lower-third.jpg`, `03-quote.jpg`, `04-stat.jpg`, `05-sources.jpg`.

## The five stages

```
① topic ──▶ ② Evidence Dossier ──▶ ③ script ──▶ ④ render ──▶ ⑤ QA + publish
            (doc_evidence.py)    (doc_script)   (doc_render)   (doc_qa)
```

### ① Topic
A slug + a thesis sentence. The thesis is what the episode proves or disproves —
without it there is no documentary, only a slideshow.

### ② Evidence Dossier — `state/doc_topics/<slug>/dossier.json`

The dossier is the episode's spine and its audit trail. Schema (v1):

```jsonc
{
  "schema_version": 1,
  "status": "draft | ready",              // "ready" is required to render
  "topic": {
    "slug": "hitler-1933",
    "title": "How Hitler Took Power in 11 Months",
    "thesis": "A democratic republic dismantled itself from the inside.",
    "period": "1933-1934",
    "language": "en",                     // English only (owner decision)
    "format": "longform-16x9",
    "target_minutes": 12
  },
  "ethics": {
    "reviewed_by": "name",                // human sign-off, required
    "reviewed_at": "2026-12-04T10:00:00Z",
    "denial_checked": true,
    "glorification_checked": true,
    "violence_warning": true,
    "educational_label": true
  },
  "claims": [
    {"id": "c01", "text": "…", "confidence": "high",
     "sources": ["https://encyclopedia.ushmm.org/…"], "quote": "…"}
  ],
  "assets": [
    {"id": "a01", "type": "photo", "license": "public-domain",
     "attribution": "Bundesarchiv, Bild 183-…", "source_url": "https://…",
     "usable_on_youtube": true}
  ],
  "script": [
    {"id": "s01", "act": 1, "text": "narration…", "claims": ["c01"], "assets": ["a01"]}
  ]
}
```

### ③ Script
Every script line cites at least one claim and, when it shows something, the
assets it uses. A line without a claim is rejected — that is the anti-hallucination
rule, enforced mechanically rather than by good intentions.

## The gate (fail closed)

`python3 doc_evidence.py --check <path>` returns 1 and prints every reason the
dossier may not become a video. The render step calls
`doc_evidence.assert_renderable()` and therefore cannot start on a bad dossier.

What it refuses (`E_*`):

| Code | Rule |
|---|---|
| `E_SCHEMA` | `schema_version` must be 1 |
| `E_TOPIC` | slug/title/thesis/period/language present; slug lowercase; language = `en` |
| `E_CLAIM_NO_SOURCE` | every claim has at least one URL |
| `E_CLAIM_WEAK_SOURCES` | one institutional source (tier 1) **or** two academic sources |
| `E_CLAIM_QUOTE` | a quoted sentence needs an institutional source |
| `E_CLAIM_CONFIDENCE` | high / medium / low, no blanks |
| `E_ASSET_LICENSE` | one of `public-domain, cc0, cc-by, cc-by-sa, licensed-stock, own-work, permission-granted` |
| `E_ASSET_ATTRIBUTION` | every asset credits its origin |
| `E_ASSET_NOT_USABLE` | `usable_on_youtube` must be true (monetised upload) |
| `E_SCRIPT_LINE_UNLINKED` | no narration without a claim |
| `E_ETHICS_*` | `reviewed_by`, `reviewed_at`, denial + glorification checks |
| `E_ETHICS_TIER1` | at least 2 claims cite an institutional source |
| `E_STATUS` | `status` must be `ready` |

Tier-1 domains (institutional archives / memorial museums): `ushmm.org`,
`yadvashem.org`, `bundesarchiv.de`, `archives.gov`, `iwm.org.uk`, `loc.gov`,
`nationalarchives.gov.uk`. Tier 2: academic (`.edu`, `.ac.uk`, JSTOR, CUP, OUP,
Taylor & Francis). Anything else is tier 3 and cannot carry a claim alone.

## Stage ③ — beat sheet and cut plan (`doc_script.py`)

`python3 doc_script.py --build state/doc_topics/<slug>/dossier.json` turns the
dossier into `timeline.json`: acts, beats, per-beat seconds at 150 wpm, and a shot
plan (4.5 s target, 2 s floor, alternating Ken Burns push, a stamp accent on every
document). It refuses a script that opens a loop it never closes, skips an act, or
runs under half the target runtime.

## Stage ④ — design system (`doc_visual_system.py`)

Six colours, six type sizes, one 12-column grid, three easing curves, and the five
frame components (title, archival lower-third, quotation, chart, sources). Grain is
a deterministic multiply so paper stays warm; the letterpress stamp is rotated and
never touches the frame edge. `--preview DIR` writes the five sample frames.

## Commands

```bash
# 1. scaffold
python3 doc_evidence.py --init hitler-1933 \
    --title "How Hitler Took Power in 11 Months" \
    --period 1933-1934 --thesis "A democratic republic dismantled itself from the inside."

# 2. fill claims/assets/script (research step), then:
python3 doc_evidence.py --check state/doc_topics/hitler-1933/dossier.json
python3 doc_evidence.py --report state/doc_topics/hitler-1933/dossier.json
```

`--check` prints a JSON audit including `stats.fingerprint`; that hash goes into
the episode receipt, so the published video is tied to the exact dossier that
was reviewed.

## Design language (stage ③, next phase)

Restrained, archival, and repeatable — six tokens instead of five hundred:

* **Grid** 12 columns, 5 % safe margin, narration block ≤ 62 characters per line.
* **Type scale** 148 / 96 / 64 / 40 / 28 / 20 px, contrast ≥ 4.5:1.
* **Palette** paper `#EDE6D6` · ink `#14110F` · stamp red `#B3261E` · archive blue `#1F3A5F` ·
  brass `#C8A24B` · ash `#8A8578`.
* **Materials** film grain 3–5 %, light vignette, torn-paper masks.
* **Motion** three curves only: `ease-out-expo` (entrances), `ease-in-out` (moves),
  `cubic-bezier(.2,.8,.2,1)` (punches).
* **Components** one red stamp per act, a redaction bar, a thin-line chart, a
  timecode strip, a 5-second "Sources" outro card.

## Publishing (stage ⑤, later)

Own workflow (`doc_longform.yml`), own ledger (`state/doc_episodes.json`), own
cron-job.org job. It never touches `blockville_*` Shorts workflows, and the
Shorts guard (`blockville_shorts_only`) stays untouched.
