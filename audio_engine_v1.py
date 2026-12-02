import asyncio
import json
import math
import os
import subprocess
import wave
import numpy as np
import edge_tts
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000

# 8 Distinct Original American Neural Character Voices (zero copyright, crisp comedic acting!)
CHAR_VOICES = {
    "milo":    ("en-US-AndrewNeural",      "+12%", "+2Hz"),  # Energetic relatable US teen/young hero
    "chad":    ("en-US-EricNeural",        "+11%", "-1Hz"),  # Confident varsity jock
    "mayor":   ("en-US-ChristopherNeural", "+6%",  "-6Hz"),  # Booming greedy politician
    "officer": ("en-US-ChristopherNeural", "+8%",  "-4Hz"),  # Strict US sheriff
    "ceo":     ("en-US-BrianNeural",       "+7%",  "-3Hz"),  # Smooth tech billionaire
    "gizmo":   ("en-US-GuyNeural",         "+13%", "+4Hz"),  # Eccentric manic genius professor
    "karen":   ("en-US-AvaNeural",         "+11%", "+3Hz"),  # Sharp entitled HOA boss
    "grandma": ("en-US-EmmaNeural",        "+7%",  "-2Hz"),  # Sweet sneaky billionaire grandma
}


async def _synth_beat(idx, beat, out_dir, rate_override=None, voice_map=None):
    spk = beat.get("speaker", "milo")
    cast = voice_map or CHAR_VOICES
    voice, rate, pitch = cast.get(spk) or CHAR_VOICES.get(spk, CHAR_VOICES["milo"])
    if rate_override:
        rate = rate_override
    mp3_path = os.path.join(out_dir, f"beat_{idx:02d}_{beat['id']}.mp3")
    words = []
    for attempt in range(3):
        try:
            words = []
            comm = edge_tts.Communicate(
                beat["text"], voice, rate=rate, pitch=pitch, boundary="WordBoundary"
            )
            with open(mp3_path, "wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        st = chunk["offset"] / 1e7
                        du = chunk["duration"] / 1e7
                        words.append({"word": chunk["text"], "start": st, "end": st + du})
            if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 500:
                break
        except Exception as e:
            if attempt == 2:
                raise
            await asyncio.sleep(1.2 * (attempt + 1))
    return idx, mp3_path, words


def decode_audio(path):
    raw = subprocess.check_output(
        [FFMPEG, "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"]
    )
    return np.frombuffer(raw, dtype=np.float32).copy()


def make_sfx(kind):
    if kind == "pop":
        t = np.linspace(0, 0.12, int(SR * 0.12), endpoint=False)
        f = np.linspace(380, 960, len(t))
        return (0.45 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 28.0)).astype(np.float32)
    if kind == "sad_pop":
        t = np.linspace(0, 0.18, int(SR * 0.18), endpoint=False)
        f = np.linspace(520, 210, len(t))
        return (0.42 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 16.0)).astype(np.float32)
    if kind == "bounce":
        t = np.linspace(0, 0.16, int(SR * 0.16), endpoint=False)
        f = 130 * np.exp(-t * 18.0) + 55
        return (0.55 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22.0)).astype(np.float32)
    if kind == "chaching":
        t = np.linspace(0, 0.45, int(SR * 0.45), endpoint=False)
        b1 = np.sin(2 * np.pi * 1568 * t) * np.exp(-t * 10.0)
        b2 = np.sin(2 * np.pi * 2093 * np.maximum(0, t - 0.07)) * (t >= 0.07) * np.exp(-np.maximum(0, t - 0.07) * 8.0)
        b3 = np.sin(2 * np.pi * 3136 * np.maximum(0, t - 0.07)) * (t >= 0.07) * np.exp(-np.maximum(0, t - 0.07) * 12.0)
        coins = np.random.default_rng(7).normal(0, 0.06, len(t)) * np.exp(-t * 20.0)
        return (0.32 * (b1 + b2 + 0.5 * b3) + coins).astype(np.float32)
    if kind == "whoosh":
        t = np.linspace(0, 0.28, int(SR * 0.28), endpoint=False)
        n = np.random.default_rng(11).normal(0, 1, len(t))
        smooth = np.convolve(n, np.ones(18) / 18, mode="same")
        return (0.28 * smooth * (np.sin(np.pi * t / 0.28) ** 1.5)).astype(np.float32)
    if kind == "vine_boom":
        t = np.linspace(0, 0.55, int(SR * 0.55), endpoint=False)
        f = 95 * np.exp(-t * 6.5) + 34
        return (0.52 * np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-t * 5.2)).astype(np.float32)
    if kind == "fail":
        dur = 0.72
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        out = np.zeros_like(t)
        for s, e, f0, f1 in [(0.0, 0.18, 392.0, 380.0), (0.20, 0.38, 370.0, 355.0), (0.40, 0.72, 330.0, 275.0)]:
            m = (t >= s) & (t < e)
            lt = t[m] - s
            fr = np.linspace(f0, f1, lt.size) + 4.0 * np.sin(2 * np.pi * 6.0 * lt)
            ph = 2 * np.pi * np.cumsum(fr) / SR
            out[m] = 0.30 * (np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * np.minimum(1.0, lt * 30.0) * np.exp(-lt * 2.5)
        return out.astype(np.float32)
    if kind == "comic_pow":
        t = np.linspace(0, 0.42, int(SR * 0.42), endpoint=False)
        punch = np.sin(2 * np.pi * np.cumsum(260 * np.exp(-t * 14) + 45) / SR) * np.exp(-t * 9)
        crack = np.random.default_rng(42).normal(0, 0.4, len(t)) * np.exp(-t * 28)
        return (0.50 * np.tanh(punch + crack)).astype(np.float32)
    if kind == "ring":
        t = np.linspace(0, 0.60, int(SR * 0.60), endpoint=False)
        mod = (np.sin(2 * np.pi * 16 * t) > 0).astype(np.float32)
        return (0.24 * (np.sin(2 * np.pi * 880 * t) + 0.7 * np.sin(2 * np.pi * 1108 * t)) * mod * np.exp(-t * 2.5)).astype(np.float32)
    if kind == "ding":
        t = np.linspace(0, 0.50, int(SR * 0.50), endpoint=False)
        return (0.35 * (np.sin(2 * np.pi * 1318.5 * t) + 0.5 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t * 6.5)).astype(np.float32)
    if kind == "riser":
        t = np.linspace(0, 1.0, int(SR * 1.0), endpoint=False)
        f = np.linspace(220, 880, len(t))
        return (0.18 * np.sin(2 * np.pi * np.cumsum(f) / SR) * ((t / 1.0) ** 1.6) * np.exp(-np.maximum(0, t - 0.85) * 20)).astype(np.float32)
    if kind == "cheer":
        t = np.linspace(0, 1.3, int(SR * 1.3), endpoint=False)
        crowd = np.convolve(np.random.default_rng(99).normal(0, 1, len(t)), np.ones(24) / 24, mode="same")
        chord = (np.sin(2 * np.pi * 523.25 * t) + np.sin(2 * np.pi * 659.25 * t) + np.sin(2 * np.pi * 783.99 * t)) * 0.08
        env = np.minimum(1.0, t * 5.0) * np.exp(-np.maximum(0, t - 0.45) * 2.3)
        return ((0.18 * crowd + chord) * env).astype(np.float32)
    if kind == "siren":
        t = np.linspace(0, 0.85, int(SR * 0.85), endpoint=False)
        f = 720 + 260 * np.sin(2 * np.pi * 3.8 * t)
        env = np.minimum(1.0, t * 14.0) * np.exp(-np.maximum(0, t - 0.65) * 10.0)
        return (0.20 * np.sin(2 * np.pi * np.cumsum(f) / SR) * env).astype(np.float32)
    if kind == "gavel":
        t = np.linspace(0, 0.25, int(SR * 0.25), endpoint=False)
        wood = np.sin(2 * np.pi * 240 * t) * np.exp(-t * 32.0) + 0.6 * np.sin(2 * np.pi * 610 * t) * np.exp(-t * 48.0)
        snap = np.random.default_rng(19).normal(0, 0.35, len(t)) * np.exp(-t * 70.0)
        return (0.62 * np.tanh(wood + snap)).astype(np.float32)
    return np.zeros(100, dtype=np.float32)


def make_bgm(total_dur, style="pizzicato"):
    """3 rotating original procedural comedy music beds (0% copyright)."""
    n_samples = int(math.ceil(total_dur * SR))
    bgm = np.zeros(n_samples, dtype=np.float32)
    if style == "sneak":
        bpm = 114.0
        bass_seq = [110.00, 130.81, 146.83, 155.56, 164.81, 146.83, 130.81, 123.47]
        mel_seq = [440.0, 0.0, 523.25, 0.0, 587.33, 622.25, 659.25, 0.0, 523.25, 0.0, 440.0, 392.0, 440.0, 0.0, 329.63, 0.0]
    elif style == "upbeat":
        bpm = 128.0
        bass_seq = [146.83, 185.00, 220.00, 185.00, 164.81, 196.00, 220.00, 164.81]
        mel_seq = [587.33, 739.99, 880.00, 739.99, 659.25, 739.99, 587.33, 0.0, 493.88, 587.33, 739.99, 587.33, 659.25, 739.99, 880.00, 0.0]
    else:
        bpm = 122.0
        bass_seq = [130.81, 164.81, 196.00, 164.81, 146.83, 174.61, 196.00, 146.83]
        mel_seq = [523.25, 659.25, 783.99, 659.25, 587.33, 659.25, 523.25, 0.0, 440.00, 523.25, 659.25, 523.25, 587.33, 659.25, 783.99, 0.0]

    step = (60.0 / bpm) / 2.0
    idx = 0
    cur = 0.0
    while cur < total_dur:
        s0 = int(cur * SR)
        if idx % 2 == 0:
            bf = bass_seq[(idx // 2) % len(bass_seq)]
            nd = min(0.28, total_dur - cur)
            ln = int(nd * SR)
            if ln > 0 and s0 + ln <= n_samples:
                lt = np.linspace(0, nd, ln, endpoint=False)
                bgm[s0:s0 + ln] += (0.082 * (np.sin(2 * np.pi * bf * lt) + 0.35 * np.sin(4 * np.pi * bf * lt)) * np.exp(-lt * 10.0)).astype(np.float32)
        mf = mel_seq[idx % len(mel_seq)]
        if mf > 0:
            nd = min(0.20, total_dur - cur)
            ln = int(nd * SR)
            if ln > 0 and s0 + ln <= n_samples:
                lt = np.linspace(0, nd, ln, endpoint=False)
                bgm[s0:s0 + ln] += (0.045 * (np.sin(2 * np.pi * mf * lt) + 0.25 * np.sin(8 * np.pi * mf * lt) * np.exp(-lt * 35)) * np.exp(-lt * 14.0)).astype(np.float32)
        if idx % 2 == 1:
            ln = min(int(0.03 * SR), n_samples - s0)
            if ln > 0:
                lt = np.linspace(0, ln / SR, ln, endpoint=False)
                bgm[s0:s0 + ln] += (np.random.default_rng(idx + 5).normal(0, 0.016, ln) * np.exp(-lt * 95.0)).astype(np.float32)
        cur += step
        idx += 1
    return bgm


async def _synthesize_all(episode, out_dir, rate_override=None, concurrency=6, voice_map=None):
    sem = asyncio.Semaphore(max(1, int(concurrency)))
    async def _guarded(i, b):
        async with sem:
            return await _synth_beat(i, b, out_dir, rate_override, voice_map)
    tasks = [_guarded(i, b) for i, b in enumerate(episode["beats"])]
    res = await asyncio.gather(*tasks)
    res.sort(key=lambda x: x[0])
    return res


def build_episode_audio(episode, out_dir, fps=24, aspect="9:16", min_dur=62.5, max_dur=None,
                        variety=None):
    """Synthesizes multi-voice episode + SFX + BGM for Shorts (>62s) OR 12-15m 16:9 Long-Form Sagas.

    ``variety`` (optional) is one assignment from ``blockville_variety.assign()``:
    it swaps the cast voices and the montage template for this episode only, so
    two episodes never sound and cut the same way.
    """
    os.makedirs(out_dir, exist_ok=True)
    voice_map = None
    if variety:
        from blockville_variety import TEMPLATE_BY_ID, apply_template, voice_cast

        voice_map = voice_cast(str(variety.get("voice") or "")) or None
        template = TEMPLATE_BY_ID.get(str(variety.get("template") or ""))
        if template:
            episode = {**episode, "beats": apply_template(episode["beats"], template)}
            print(f"[VARIETY] {episode['episode_id']}: voice={variety.get('voice')} "
                  f"template={variety.get('template')} ({variety.get('template_name')})", flush=True)
    synth_res = asyncio.run(_synthesize_all(episode, out_dir, concurrency=6, voice_map=voice_map))

    # Measure raw duration; if under 61.5s, gracefully add cinematic beat breaths so Creator Rewards (>60s) ALWAYS qualifies!
    decoded = []
    raw_voice_sum = 0.0
    for idx, mp3_path, words in synth_res:
        arr = decode_audio(mp3_path)
        dur = len(arr) / SR
        raw_voice_sum += dur
        decoded.append((idx, arr, dur, words))

    n_beats = len(episode["beats"])
    base_gaps = sum(float(b.get("gap_after", 0.13)) for b in episode["beats"]) + 0.65
    est_total = raw_voice_sum + base_gaps
    extra_gap_per_beat = 0.0
    if min_dur and est_total < float(min_dur):
        extra_gap_per_beat = min(0.55, (float(min_dur) + 0.7 - est_total) / max(1, n_beats))
        print(f"[AUDIO] Padding +{extra_gap_per_beat:.2f}s cinematic breath/beat -> guarantees >62.5s Creator Rewards!", flush=True)
    elif max_dur and est_total > float(max_dur):
        # Facebook Reels stops at 90s: tighten the inter-beat breaths so one
        # master satisfies Shorts + Reels + TikTok at once.
        extra_gap_per_beat = max(-0.90, (float(max_dur) - 0.9 - est_total) / max(1, n_beats))
        print(f"[AUDIO] Tightening {extra_gap_per_beat:.2f}s/beat -> fits the {max_dur}s platform ceiling!", flush=True)

    voice_chunks = []
    timeline_beats = []
    all_words = []
    sfx_events = []

    cur_t = 0.22
    for idx, arr, dur, words in decoded:
        b = episode["beats"][idx]
        start_t = cur_t
        end_t = start_t + dur
        gap = max(0.02, float(b.get("gap_after", 0.13)) + extra_gap_per_beat)

        voice_chunks.append((start_t, arr))
        for w in words:
            all_words.append({
                "word": w["word"],
                "start": round(start_t + w["start"], 4),
                "end": round(start_t + w["end"], 4),
                "beat_id": b["id"],
            })
        for kind, rel_t in b.get("sfx", []):
            sfx_events.append((start_t + float(rel_t), kind))

        badge = dict(b["badge"]) if b.get("badge") else None
        if badge:
            badge["start"] = round(start_t + float(badge.get("start_rel", 1.2)), 3)
            badge["end"] = round(min(end_t + gap, start_t + float(badge.get("end_rel", 4.2))), 3)

        timeline_beats.append({
            "id": b["id"],
            "location": b["location"],
            "camera": b.get("camera", "medium"),
            "speaker": b.get("speaker", "milo"),
            "chars": b.get("chars", []),
            "vfx": b.get("vfx", "none"),
            "badge": badge,
            "chapter_title": b.get("chapter_title", ""),
            "start": round(start_t, 4),
            "end": round(end_t + gap, 4),
            "voice_end": round(end_t, 4),
        })
        cur_t = end_t + gap

    total_dur = max(float(min_dur or 0.0), round(cur_t + 0.35, 3))
    if max_dur and total_dur > float(max_dur):
        # Platform ceiling is a hard requirement (Facebook Reels stops at 90s):
        # trim the tail and drop the beats that no longer fit, never overlap them.
        print(
            f"[AUDIO] Trimming tail {total_dur:.2f}s -> {float(max_dur):.2f}s "
            f"(platform ceiling)",
            flush=True,
        )
        total_dur = float(max_dur)
        timeline_beats = [b for b in timeline_beats if float(b["start"]) < total_dur - 0.05]
        for beat in timeline_beats:
            beat["end"] = round(min(float(beat["end"]), total_dur - 0.02), 4)
            beat["voice_end"] = round(min(float(beat["voice_end"]), float(beat["end"])), 4)
        kept_ids = {beat["id"] for beat in timeline_beats}
        all_words = [w for w in all_words if w["beat_id"] in kept_ids and float(w["start"]) < total_dur]
        sfx_events = [event for event in sfx_events if float(event[0]) < total_dur]
    total_frames = int(math.ceil(total_dur * fps))
    total_dur = total_frames / float(fps)

    n_total = int(round(total_dur * SR))
    voice_bus = np.zeros(n_total, dtype=np.float32)
    for st, arr in voice_chunks:
        i0 = int(round(st * SR))
        if i0 >= n_total:
            continue
        i1 = min(n_total, i0 + len(arr))
        if i1 > i0:
            voice_bus[i0:i1] += arr[: i1 - i0]

    # Exact per-frame Lip-Sync RMS envelope!
    lip_env = []
    spf = SR // fps
    for fidx in range(total_frames):
        seg = voice_bus[fidx * spf : (fidx + 1) * spf]
        rms = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
        lip_env.append(round(min(1.0, rms * 8.5), 3))

    sfx_bus = np.zeros(n_total, dtype=np.float32)
    for st, kind in sfx_events:
        arr = make_sfx(kind)
        i0 = int(round(st * SR))
        if 0 <= i0 < n_total:
            i1 = min(n_total, i0 + len(arr))
            sfx_bus[i0:i1] += arr[: i1 - i0]

    bgm_bus = make_bgm(total_dur, episode.get("bgm_style", "pizzicato"))[:n_total]
    mix = np.tanh(voice_bus * 1.12 + sfx_bus * 0.72 + bgm_bus * 0.85)

    wav_path = os.path.join(out_dir, "master_mix.wav")
    m4a_path = os.path.join(out_dir, "master_mix.m4a")
    pcm = np.clip(mix * 32767.0, -32767, 32767).astype(np.int16)
    stereo = np.stack([pcm, pcm], axis=1).tobytes()
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo)

    subprocess.run([
        FFMPEG, "-y", "-v", "error", "-i", wav_path,
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
        m4a_path,
    ], check=True)

    # Extract exact YouTube chapter timestamps whenever beats declare chapter_title
    chapters = []
    for tb in timeline_beats:
        ct = str(tb.get("chapter_title") or "").strip()
        if ct and (not chapters or chapters[-1]["title"] != ct):
            chapters.append({"title": ct, "start": round(float(tb["start"]), 2)})
    if chapters and chapters[0]["start"] > 0.5:
        chapters.insert(0, {"title": "Cold Open — Total Chaos", "start": 0.0})

    timeline = {
        "episode_id": episode["episode_id"],
        "voice_pack": (variety or {}).get("voice"),
        "montage_template": (variety or {}).get("template"),
        "title": episode["title"],
        "aspect": aspect,
        "world_theme": episode.get("world_theme"),
        "cast_palette": episode.get("cast_palette"),
        "fps": fps,
        "total_frames": total_frames,
        "total_dur": total_dur,
        "chapters": chapters,
        "beats": timeline_beats,
        "words": all_words,
        "lip_env": lip_env,
    }
    tl_path = os.path.join(out_dir, "timeline.json")
    with open(tl_path, "w", encoding="utf-8") as f:
        json.dump(timeline, f, indent=2)

    print(f"[AUDIO] {episode['episode_id']}: dur={total_dur:.2f}s ({total_frames}f @ {fps}fps) | words={len(all_words)}", flush=True)
    return tl_path, m4a_path, timeline
