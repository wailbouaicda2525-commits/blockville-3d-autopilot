# SKILL — History Documentary (long-form, English)

This is the house method for the documentary series. It is not a copy of any
existing skill: the *process* is standard documentary practice (research, six-act
structure, archival montage, hard QA), the *numbers*, the code and the design
language below are ours.

**Format:** long-form 16:9 · 1920×1080 · 8–15 minutes · English narration only.
**Independence:** separate dossier, timeline, ledger and workflow from the
Blockville Shorts stream. Never publish a documentary through the Shorts path.

---

## 0 · The one rule

> If it is not in the dossier, it is not in the film.

Every sentence is backed by a claim, every claim by an institutional source,
every image by a licence. A render cannot start otherwise — the code refuses
(`doc_evidence.assert_renderable`).

## 1 · Stages and gates

| # | Stage | Module | Gate |
|---|---|---|---|
| ① | topic + thesis | `doc_evidence.py --init` | one-sentence thesis, period, target minutes |
| ② | evidence dossier | `doc_evidence.py --check` | 0 errors: sources, licences, ethics sign-off |
| ③ | beat sheet + cut plan | `doc_script.py --build` | 0 errors: beats, acts, loops, runtime |
| ④ | visuals + render | `doc_visual_system.py`, `doc_render.py` | tokens only, no off-palette colour |
| ⑤ | QA | `doc_qa.py` | audio, glyphs, contrast, timing, fingerprint |
| ⑥ | publish | own workflow + own ledger | dossier fingerprint matches the render |

## 2 · Narration (the writing rules)

* **Pace** 150 words per minute → a 12-minute episode is ≈ 1,800 words.
  One beat = one idea = 90–140 words. Never more than 140.
* **Sentence** ≤ 18 words. If you cannot say it in one breath, split it.
* **Cold open** ≤ 45 s: a document, a place, a date. No title card monologue,
  no "in this video". It ends on a question that the film will answer.
* **Six acts**
  1. cold open — the concrete scene
  2. before — why this was possible
  3. the spark — the event that changed the rules
  4. the machine — how it actually worked, mechanism by mechanism
  5. the turn — the moment it could have stopped
  6. meaning — what it tells us, stated as fact, never as a sermon
* **Open loops** every 20–30 s: declare `"loop": "q1"`, close it later with
  `"closes": "q1"`. An unclosed loop is refused; a loop left open over 45 s
  is flagged.
* **No moral adjectives.** Write "Hindenburg appointed him on 30 January 1933",
  not "the evil man rose". The record indoctrinates; adjectives make it opinion.
* **Tense:** past simple for events, **present for documents** ("the decree reads").
* **Numbers:** round in the voice ("about 44 million"), exact on screen, and the
  exact figure lives in the dossier.
* **Last line is a fact.** No "like and subscribe", no rhetorical question, no music
  swell under atrocity footage.

## 3 · Montage (the cutting rules)

| Rule | Value |
|---|---|
| Shot = idea = claim | a shot that serves no claim is cut |
| Target shot | 4.5 s (auto-split from the beat) |
| Minimum shot | 2.0 s — below that a document is unreadable |
| Archival photo | 6–8 s with a 100 → 106 % push, direction alternating |
| Document / decree | push-in, one "stamp" accent on entry |
| Map | 10 s, region zoom, arrows drawn over 24 frames, no bouncing pins |
| Transitions | hard cut inside an act; dip-to-black 0.6 s **only** between acts |
| Forbidden | wipes, zooms-as-transition, spin, glitch, emoji, stock "swoosh" |
| Text entry | 0.25 s ease-out-expo, holds ≥ 2.5 s per 6 words |
| Mix | narration −16 LUFS, music −28 dB and −6 dB under voice |
| Silence | 0.4 s of room tone before every act turn |
| Credit | every archival item carries a source line on screen |
| Colour | no artificial colourisation, no sepia filter over modern footage |
| Grain | 3–5 % overlay, vignette ≤ 12 % |

## 4 · Design language

Six of everything. A frame is either on-system or it is not.

```
paper #EDE6D6   ink #14110F   stamp #B3261E
archive #1F3A5F brass #C8A24B ash #6A655D
```

* Type: Montserrat Black / Bold for the voice of the film, a serif for
  quotations, mono for sources and timecodes.
* Scale: 148 / 96 / 64 / 40 / 28 / 20 px.
* Grid: 12 columns, 96 px side margin, 78 px top/bottom, 5 % safe area.
* Contrast: ink 15.1:1, archive 9.2:1, stamp 5.3:1, ash 4.7:1 on paper.
  Brass is decorative (rules, numerals on dark plates) — never body copy.
* Components: 6-segment act progress bar, letterpress stamp, wall-label credit,
  thin-rule chart, source ledger card, quotation plate.
* Motion: three curves only — `enter` (0.25 s), `move` (0.6 s), `punch` (0.18 s).

## 5 · QA (any failure blocks the upload)

1. **Evidence** — dossier `--check` = 0 errors, fingerprint matches the render.
2. **Audio** — loudness −16 LUFS ±1, no clipped peaks, no silent gap > 1.5 s.
3. **Voice/text** — every spoken line exists in the timeline; no line speaks over
   a different beat.
4. **Glyphs** — no missing-glyph boxes (tofu) in any rendered title or caption.
5. **Contrast** — every text layer ≥ 4.5:1 against its actual backdrop.
6. **Timing** — no shot < 2 s, no static frame > 9 s, cut plan matches the video.
7. **Attribution** — every archival asset has its credit on screen, and it matches
   the dossier's `attribution` string.
8. **Ethics** — violence warning present where required, denial and glorification
   checks signed, no propaganda imagery used as decoration.

## 6 · Working day (6 days per episode)

| Day | Output | Review |
|---|---|---|
| 0 | thesis + angle | owner approves the sentence |
| 1 | dossier: 25–40 claims, 20–30 licensed assets | `--check` clean |
| 2 | beat sheet in six acts | read aloud, end to end |
| 3 | voiceover draft + shot list | full listen |
| 4 | design frames + rough cut | 30-second preview |
| 5 | QA + publish | all gates green |

## 7 · Commands

```bash
python3 doc_evidence.py --init <slug> --title "…" --period "1933" --thesis "…"
python3 doc_evidence.py --check  state/doc_topics/<slug>/dossier.json
python3 doc_script.py   --build  state/doc_topics/<slug>/dossier.json
python3 doc_visual_system.py --preview out/doc_preview
```

## 8 · What we deliberately do differently

* **Fail closed, in code.** The reference skill lists QA as advice; here the
  renderer physically cannot open a dossier that fails.
* **Institutional sources only** for claims that carry the argument — not "the
  internet says".
* **Licence gate with a monetisation flag** on every asset.
* **Ethics review is a field**, not a vibe: for atrocity topics a named human
  signs denial and glorification checks before a frame is drawn.
* **Design tokens instead of a style.** Six colours, one grid, three curves —
  reproducible across 50 episodes.
* **No copied assets or templates** from the reference (CC BY-NC-SA does not
  permit commercial reuse): we take the method, we write the code.
