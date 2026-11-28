#!/usr/bin/env python3
"""
BLOCKVILLE 3D AUTOPILOT — renderer_v1.py
Ultra-fast zero-leak parallel headless Chromium WebGL renderer:
  - In-browser 540x960 canvas compositor -> JPEG pipe (35x faster than CDP PNG screenshot!)
  - Fresh browser per 100-frame chunk via multiprocessing spawn (zero SwiftShader memory creep)
  - FFmpeg Lanczos 1080x1920 upscale + AAC 192k mux + 9:16 TikTok cover JPG + QA preview mode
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


def launch_browser_page(p, port: int, timeline: dict):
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

    page = browser.new_page(viewport={"width": 540, "height": 960}, device_scale_factor=1)
    page.on("pageerror", lambda err: print(f"[STAGE PAGEERROR] {err}", flush=True))
    page.goto(f"http://127.0.0.1:{port}/stage_3d.html", wait_until="load")
    page.wait_for_function("() => window.__READY__ === true", timeout=30000)
    page.evaluate("() => document.fonts.ready")
    page.evaluate("(tl) => window.loadTimeline(tl)", timeline)
    page.evaluate("""() => {
        const comp = document.createElement('canvas');
        comp.width = 540; comp.height = 960;
        const cctx = comp.getContext('2d');
        const glc = document.getElementById('glcanvas');
        const hudc = document.getElementById('hudcanvas');
        window.__captureAtTime = (t, q) => {
            window.renderAtTime(t);
            cctx.drawImage(glc, 0, 0, 540, 960);
            cctx.drawImage(hudc, 0, 0, 540, 960);
            return comp.toDataURL('image/jpeg', q).split(',')[1];
        };
    }""")
    return browser, page


def _render_chunk(args):
    chunk_idx, start_f, end_f, fps, port, timeline_path, out_mp4 = args
    if os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 40_000:
        return chunk_idx, end_f - start_f

    from playwright.sync_api import sync_playwright

    timeline = json.loads(Path(timeline_path).read_text(encoding="utf-8"))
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
                "-vf", "scale=1080:1920:flags=lanczos",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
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
                        b64 = page.evaluate("([t, q]) => window.__captureAtTime(t, q)", [t_sec, 0.90])
                        proc.stdin.write(base64.b64decode(b64))
                        wrote += 1
                finally:
                    browser.close()
        except Exception as e:
            last_err = e
            print(f"[RENDER] Chunk {chunk_idx:02d} attempt {attempt} error ({e}); retrying...", flush=True)
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass
        rc = proc.wait()
        if rc == 0 and wrote == nf and os.path.exists(tmp_mp4) and os.path.getsize(tmp_mp4) > 20_000:
            os.replace(tmp_mp4, out_mp4)
            dt = time.time() - t0
            print(f"[RENDER] Chunk {chunk_idx:02d} done | {nf}f in {dt:.1f}s ({nf/max(0.1,dt):.1f} f/s)", flush=True)
            return chunk_idx, nf
        if os.path.exists(tmp_mp4):
            os.unlink(tmp_mp4)
        time.sleep(1.5)

    raise RuntimeError(f"Chunk {chunk_idx} failed after 3 attempts: {last_err}")


def render_preview_sheet(timeline_path: Path, out_sheet: Path, n_shots: int = 8) -> Path:
    """Fast visual QA contact sheet across the whole episode (takes ~4 seconds!)."""
    from PIL import Image
    from playwright.sync_api import sync_playwright

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    beats = timeline["beats"]
    sample_times = []
    for i in range(n_shots):
        bi = min(len(beats) - 1, int(round(i * (len(beats) - 1) / max(1, n_shots - 1))))
        b = beats[bi]
        sample_times.append(round(b["start"] + (b["voice_end"] - b["start"]) * 0.55, 2))

    httpd, port = start_local_server(BASE_DIR)
    imgs = []
    try:
        with sync_playwright() as p:
            browser, page = launch_browser_page(p, port, timeline)
            try:
                for i, sec in enumerate(sample_times):
                    b64 = page.evaluate("([t, q]) => window.__captureAtTime(t, q)", [sec, 0.92])
                    tmp = out_sheet.parent / f"_qa_shot_{i}.jpg"
                    tmp.write_bytes(base64.b64decode(b64))
                    imgs.append(Image.open(tmp).convert("RGB"))
            finally:
                browser.close()
    finally:
        httpd.shutdown()

    cols = 4
    rows = (len(imgs) + cols - 1) // cols
    tw, th = 360, 640
    sheet = Image.new("RGB", (cols * tw, rows * th), (15, 23, 42))
    for i, im in enumerate(imgs):
        r, c = divmod(i, cols)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (c * tw, r * th))
    sheet.save(out_sheet, quality=90)
    for i in range(len(imgs)):
        (out_sheet.parent / f"_qa_shot_{i}.jpg").unlink(missing_ok=True)
    print(f"[QA] Contact sheet saved -> {out_sheet}", flush=True)
    return out_sheet


def render_episode(timeline_path: Path, audio_path: Path, out_mp4: Path, out_cover: Path,
                   workers: int = 2, chunk_frames: int = 100) -> dict:
    t0 = time.time()
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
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
        c_mp4 = str(chunks_dir / f"chunk_{idx:03d}.mp4")
        chunk_paths.append(c_mp4)
        tasks.append((idx, sf, ef, fps, port, str(timeline_path), c_mp4))
        idx += 1

    print(f"[RENDER] Rendering {total_frames} frames ({duration:.2f}s @ {fps}fps) across {len(tasks)} chunks ({workers} workers)...", flush=True)
    try:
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

    # Extract crisp 9:16 TikTok cover frame
    cover_t = min(2.0, duration * 0.12)
    subprocess.run([
        ffmpeg, "-y", "-v", "error", "-ss", f"{cover_t:.2f}", "-i", str(out_mp4),
        "-vframes", "1", "-q:v", "2", str(out_cover),
    ], check=True)

    # Cleanup chunks
    for p in chunks_dir.glob("*"):
        p.unlink(missing_ok=True)
    chunks_dir.rmdir()

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    total_sec = time.time() - t0
    print(f"[RENDER] DONE -> {out_mp4.name} ({size_mb:.2f} MB | {duration:.2f}s | rendered in {total_sec:.1f}s)", flush=True)
    return {"mp4": str(out_mp4), "cover": str(out_cover), "size_mb": round(size_mb, 2), "duration": duration}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeline", required=True)
    ap.add_argument("--audio", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--cover", default="")
    ap.add_argument("--preview-sheet", default="")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    if args.preview_sheet:
        render_preview_sheet(Path(args.timeline), Path(args.preview_sheet))
    else:
        render_episode(Path(args.timeline), Path(args.audio), Path(args.out), Path(args.cover), workers=args.workers)
