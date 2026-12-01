#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — renderer_v1.py
Ultra-fast zero-leak parallel headless Chromium WebGL renderer:
  - Dual Aspect Ratio:
      * '9:16' Shorts    : 540x960 canvas -> FFmpeg Lanczos 1080x1920 Full HD
      * '16:9' Long-Form : 960x540 canvas -> FFmpeg Lanczos 1920x1080 Full HD (12-15m Movies!)
  - Fresh browser per chunk via multiprocessing spawn (zero SwiftShader memory creep)
  - Clean zero-HUD 3D scene capture (`capture_clean_thumbnail_shot`) for Viral Miniatures!
"""
import argparse
import base64
import functools
import http.server
import json
import multiprocessing as mp
import os
import socketserver
import subprocess
import threading
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def find_ffmpeg() -> str:
    for c in ("/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if os.path.exists(c):
            return c
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_local_server(root_dir: Path):
    handler = functools.partial(QuietHandler, directory=str(root_dir))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def _dims_for_aspect(aspect: str) -> tuple[int, int, int, int, str]:
    if str(aspect) == "thumb_hd":
        return 1280, 720, 1280, 720, "?mode=thumb_hd"
    if str(aspect) == "16:9":
        return 960, 540, 1920, 1080, "?mode=landscape"
    return 540, 960, 1080, 1920, ""


def launch_browser_page(p, port: int, timeline: dict):
    rw, rh, _ow, _oh, qs = _dims_for_aspect(timeline.get("aspect", "9:16"))
    launch_kwargs = {
        "headless": True,
        "args": [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--use-gl=angle",
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
            "--enable-webgl",
            "--ignore-gpu-blocklist",
            "--disable-gpu-sandbox",
        ],
    }
    try:
        browser = p.chromium.launch(**launch_kwargs)
    except Exception:
        for bin_path in ("/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"):
            if os.path.exists(bin_path):
                launch_kwargs["executable_path"] = bin_path
                break
        browser = p.chromium.launch(**launch_kwargs)

    page = browser.new_page(viewport={"width": rw, "height": rh}, device_scale_factor=1)
    page.on("pageerror", lambda err: print(f"[STAGE PAGEERROR] {err}", flush=True))
    page.goto(f"http://127.0.0.1:{port}/stage_3d.html{qs}", wait_until="load")
    page.wait_for_function("() => window.__READY__ === true", timeout=30000)
    page.evaluate("() => document.fonts.ready")
    page.evaluate("(tl) => window.loadTimeline(tl)", timeline)
    page.evaluate(f"""() => {{
        const comp = document.createElement('canvas');
        comp.width = {rw}; comp.height = {rh};
        const cctx = comp.getContext('2d');
        const glc = document.getElementById('glcanvas');
        const hudc = document.getElementById('hudcanvas');
        window.__captureAtTime = (t, q, hideHud=false) => {{
            window.renderAtTime(t, hideHud);
            cctx.drawImage(glc, 0, 0, {rw}, {rh});
            if (!hideHud) cctx.drawImage(hudc, 0, 0, {rw}, {rh});
            return comp.toDataURL('image/jpeg', q).split(',')[1];
        }};
    }}""")
    return browser, page


def _render_chunk(args):
    chunk_idx, start_f, end_f, fps, port, timeline_path, out_mp4 = args
    if os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 40_000:
        return chunk_idx, end_f - start_f

    from playwright.sync_api import sync_playwright

    timeline = json.loads(Path(timeline_path).read_text(encoding="utf-8"))
    _rw, _rh, ow, oh, _qs = _dims_for_aspect(timeline.get("aspect", "9:16"))
    ffmpeg = find_ffmpeg()
    tmp_mp4 = out_mp4 + ".tmp.mp4"
    nf = end_f - start_f
    last_err = None

    for attempt in range(1, 4):
        t0 = time.time()
        proc = subprocess.Popen(
            [
                ffmpeg, "-y", "-v", "error",
                "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "pipe:0",
                "-vf", f"scale={ow}:{oh}:flags=lanczos",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p",
                tmp_mp4,
            ],
            stdin=subprocess.PIPE,
        )
        wrote = 0
        try:
            with sync_playwright() as p:
                browser, page = launch_browser_page(p, port, timeline)
                try:
                    for f in range(start_f, end_f):
                        t_sec = f / float(fps)
                        b64 = page.evaluate("([t, q]) => window.__captureAtTime(t, q, false)", [t_sec, 0.90])
                        proc.stdin.write(base64.b64decode(b64))
                        wrote += 1
                finally:
                    browser.close()
        except Exception as e:
            last_err = e
            print(f"[RENDER] Chunk {chunk_idx:03d} attempt {attempt} error ({e}); retrying...", flush=True)
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass
        rc = proc.wait()
        if rc == 0 and wrote == nf and os.path.exists(tmp_mp4) and os.path.getsize(tmp_mp4) > 20_000:
            os.replace(tmp_mp4, out_mp4)
            dt = time.time() - t0
            print(f"[RENDER] Chunk {chunk_idx:03d} done | {nf}f in {dt:.1f}s ({nf/max(0.1,dt):.1f} f/s)", flush=True)
            return chunk_idx, nf
        if os.path.exists(tmp_mp4):
            os.unlink(tmp_mp4)
        time.sleep(1.5)

    raise RuntimeError(f"Chunk {chunk_idx} failed after 3 attempts: {last_err}")


def peak_beauty_beat_seconds(timeline: dict) -> float:
    """Timestamp of the most camera-worthy dramatic beat of the episode."""
    beats = timeline.get("beats") or []
    pick_beat = beats[0] if beats else {"start": 0.5, "voice_end": 3.0}
    for b in beats[:6]:
        if b.get("camera") in ("closeup", "dramatic_zoom") or b.get("vfx") in ("red_alert", "cash_rain", "gold_rain", "comic_pow"):
            pick_beat = b
            break
    start = float(pick_beat["start"])
    end = float(pick_beat.get("voice_end", start + 2.0))
    return round(start + (end - start) * 0.45, 2)


def capture_clean_thumbnail_shot(timeline_path: Path, out_jpg: Path, port: int = None) -> Path:
    """
    Captures a NATIVE FULL-BLEED 1280x720 ZERO-SUBTITLE, ZERO-HUD 3D scene frame from the peak dramatic beat
    of the episode (even for 9:16 Shorts!) so thumbnail_engine_v1.py NEVER has vertical seams or blurred sidebars!
    """
    from playwright.sync_api import sync_playwright

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    thumb_tl = dict(timeline)
    thumb_tl["aspect"] = "thumb_hd"
    shot_t = peak_beauty_beat_seconds(timeline)

    own_server = None
    if port is None:
        own_server, port = start_local_server(BASE_DIR)
    try:
        with sync_playwright() as p:
            browser, page = launch_browser_page(p, port, thumb_tl)
            try:
                b64 = page.evaluate("([t, q]) => window.__captureAtTime(t, q, true)", [shot_t, 0.96])
                out_jpg.parent.mkdir(parents=True, exist_ok=True)
                out_jpg.write_bytes(base64.b64decode(b64))
            finally:
                browser.close()
    finally:
        if own_server is not None:
            own_server.shutdown()
    print(f"[THUMB-SHOT 1280x720] Native full-bleed 3D frame @ t={shot_t:.2f}s -> {out_jpg.name}", flush=True)
    return out_jpg


def capture_clean_vertical_shot(timeline_path: Path, out_jpg: Path, port: int = None) -> Path:
    """Native 540x960 (9:16) HUD-free hero frame for the clean vertical cover poster.

    The 9:16 cover must be built from a real vertical scene frame: cropping the
    1280x720 landscape still to 9:16 would upscale only ~405 px of width and
    produce the blurry, low-quality poster the new style forbids.
    """
    from playwright.sync_api import sync_playwright

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    vertical_tl = dict(timeline)
    vertical_tl["aspect"] = "9:16"
    shot_t = peak_beauty_beat_seconds(timeline)

    own_server = None
    if port is None:
        own_server, port = start_local_server(BASE_DIR)
    try:
        with sync_playwright() as p:
            browser, page = launch_browser_page(p, port, vertical_tl)
            try:
                b64 = page.evaluate("([t, q]) => window.__captureAtTime(t, q, true)", [shot_t, 0.96])
                out_jpg.parent.mkdir(parents=True, exist_ok=True)
                out_jpg.write_bytes(base64.b64decode(b64))
            finally:
                browser.close()
    finally:
        if own_server is not None:
            own_server.shutdown()
    print(f"[CLEAN-SHOT 540x960] Native vertical 3D frame @ t={shot_t:.2f}s -> {out_jpg.name}", flush=True)
    return out_jpg


def render_episode(
    timeline_path: Path,
    audio_path: Path,
    out_mp4: Path,
    out_cover: Path,
    workers: int = 2,
    chunk_frames: int = 120,
    clean_shot_out: Path = None,
) -> dict:
    t0 = time.time()
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    aspect = timeline.get("aspect", "9:16")
    fps = int(timeline.get("fps", 24))
    total_frames = int(timeline["total_frames"])
    duration = float(timeline.get("total_dur", timeline.get("duration", total_frames / float(fps))))

    chunks_dir = out_mp4.parent / f"_chunks_{out_mp4.stem}"
    chunks_dir.mkdir(parents=True, exist_ok=True)

    httpd, port = start_local_server(BASE_DIR)
    tasks = []
    chunk_paths = []
    idx = 0
    for sf in range(0, total_frames, chunk_frames):
        ef = min(total_frames, sf + chunk_frames)
        c_mp4 = str(chunks_dir / f"chunk_{idx:04d}.mp4")
        chunk_paths.append(c_mp4)
        tasks.append((idx, sf, ef, fps, port, str(timeline_path), c_mp4))
        idx += 1

    print(
        f"[RENDER] Rendering {aspect} | {total_frames} frames ({duration:.2f}s @ {fps}fps) "
        f"across {len(tasks)} chunks ({workers} workers)...",
        flush=True,
    )
    try:
        # Capture crisp zero-HUD 3D miniature base shot on same local server!
        if clean_shot_out is not None:
            capture_clean_thumbnail_shot(timeline_path, clean_shot_out, port=port)
        ctx_mp = mp.get_context("spawn")
        with ctx_mp.Pool(processes=workers) as pool:
            pool.map(_render_chunk, tasks)
    finally:
        httpd.shutdown()

    concat_list = chunks_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{Path(cp).resolve()}'" for cp in chunk_paths), encoding="utf-8")

    ffmpeg = find_ffmpeg()
    video_only = chunks_dir / "video_only.mp4"
    subprocess.run([
        ffmpeg, "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c", "copy", str(video_only),
    ], check=True)

    audio_ext = audio_path.suffix.lower()
    acodec = ["-c:a", "copy"] if audio_ext in (".m4a", ".aac") else ["-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    subprocess.run([
        ffmpeg, "-y", "-v", "error",
        "-i", str(video_only), "-i", str(audio_path),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", *acodec,
        "-shortest", "-movflags", "+faststart",
        str(out_mp4),
    ], check=True)

    # Extract fallback frame cover
    cover_t = min(2.0, duration * 0.12)
    subprocess.run([
        ffmpeg, "-y", "-v", "error", "-ss", f"{cover_t:.2f}", "-i", str(out_mp4),
        "-vframes", "1", "-q:v", "2", str(out_cover),
    ], check=True)

    for p in chunks_dir.glob("*"):
        p.unlink(missing_ok=True)
    chunks_dir.rmdir()

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    total_sec = time.time() - t0
    print(f"[RENDER] DONE ({aspect}) -> {out_mp4.name} ({size_mb:.2f} MB | {duration:.2f}s | rendered in {total_sec:.1f}s)", flush=True)
    return {
        "mp4": str(out_mp4),
        "cover": str(out_cover),
        "clean_shot": str(clean_shot_out) if clean_shot_out else str(out_cover),
        "size_mb": round(size_mb, 2),
        "duration": duration,
        "aspect": aspect,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeline", required=True)
    ap.add_argument("--audio", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--cover", default="")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--chunk-frames", type=int, default=120)
    args = ap.parse_args()
    render_episode(
        Path(args.timeline), Path(args.audio), Path(args.out), Path(args.cover),
        workers=args.workers, chunk_frames=args.chunk_frames,
    )
