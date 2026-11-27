# /// script
# requires-python = ">=3.10"
# dependencies = ["edge-tts>=6.1", "pillow>=10"]
# ///
"""Render a faceless vertical reel from a script.json.

usage: uv run render.py <dir-with-script.json>

script.json:
{
  "title": "...",
  "style": "dark cinematic oil painting",     # appended to every image prompt
  "voice": "en-US-GuyNeural",                 # any edge-tts voice
  "music": "/abs/path/song.mp3" | null,       # optional, looped + ducked
  "scenes": [{"text": "narration", "image": "visual prompt"}, ...]
}
Writes final.mp4 (1080x1920, 30fps) next to script.json.
"""
import asyncio, json, os, shutil, subprocess, sys, time, urllib.parse
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FONT = "/System/Library/Fonts/Supplemental/Impact.ttf"  # ponytail: macOS font, change if you move OSes
WORDS_PER_CAPTION = 3
_last_fetch = 0.0
PROGRESS = None  # <dir>/progress.txt, set in main; the skill's Monitor watches it


def progress(n, total, stage):
    PROGRESS.write_text(f"{n}/{total} {stage}\n")
    fill = 30 * n // total
    print(f"[{'#' * fill}{'-' * (30 - fill)}] {n}/{total} {stage}", flush=True)


def run(*cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout)


async def tts(text, voice, mp3):
    """Write mp3, return [(start_s, end_s, word)]."""
    try:
        comm = edge_tts.Communicate(text, voice, boundary="WordBoundary")
    except TypeError:  # older edge-tts: word boundaries are the default
        comm = edge_tts.Communicate(text, voice)
    words = []
    with open(mp3, "wb") as f:
        async for c in comm.stream():
            if c["type"] == "audio":
                f.write(c["data"])
            elif c["type"] == "WordBoundary":
                s = c["offset"] / 1e7
                words.append((s, s + c["duration"] / 1e7, c["text"]))
    return words


MFLUX = shutil.which("mflux-generate-z-image-turbo") or os.path.expanduser(
    "~/.local/bin/mflux-generate-z-image-turbo")
MFLUX_MODEL = os.environ.get("REELS_IMAGE_MODEL", "mflux-community/z-image-turbo-mflux-q4")


def local_image(prompt, out, seed):
    # Z-Image Turbo on Apple Silicon via mflux (uv tool install --python 3.12 mflux).
    # 576x1024 keeps it ~20-40 s/image on an M4 Pro; ffmpeg upscales to 1080x1920 anyway.
    png = out.with_suffix(".png")
    run(MFLUX, "--model", MFLUX_MODEL, "--base-model", "z-image-turbo", "--steps", "9",
        "--width", "576", "--height", "1024", "--seed", str(seed), "--prompt", prompt,
        "--output", str(png))
    Image.open(png).convert("RGB").save(out, quality=95)
    png.unlink()


def fetch_image(prompt, out, seed):
    if os.path.exists(MFLUX) and os.environ.get("REELS_IMAGES") != "pollinations":
        return local_image(prompt, out, seed)  # local: no watermark, no rate limit
    # fallback when mflux isn't installed. ponytail: free Pollinations, keyless tier = 1 image / 45 s per IP. Set POLLINATIONS_TOKEN to lift it.
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
           + f"?width={W}&height={H}&nologo=true&seed={seed}")
    token = os.environ.get("POLLINATIONS_TOKEN")
    global _last_fetch
    if not token:  # pace keyless requests instead of eating 402s
        time.sleep(max(0, _last_fetch + 46 - time.time()))
    auth = ["-H", f"Authorization: Bearer {token}"] if token else []
    for attempt in range(6):
        try:  # curl, not urllib: python.org builds on macOS ship without CA certs
            run("curl", "-sfL", "--max-time", "180", *auth, "-o", str(out), url)
            Image.open(out).verify()
            _last_fetch = time.time()
            return
        except Exception as e:
            out.unlink(missing_ok=True)
            print(f"  image retry {attempt + 1} (rate limit?): {str(e)[-60:]}", file=sys.stderr)
            time.sleep(10 if token else 47)
    raise SystemExit(f"image failed: {prompt}")


def caption_png(text, out):
    img = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    size = 110
    while True:
        font = ImageFont.truetype(FONT, size)
        box = d.textbbox((0, 0), text, font=font, stroke_width=8)
        if box[2] - box[0] <= W - 100 or size <= 50:
            break
        size -= 6
    x = (W - (box[2] - box[0])) / 2 - box[0]
    y = (300 - (box[3] - box[1])) / 2 - box[1]
    d.text((x, y), text, font=font, fill="white", stroke_width=8, stroke_fill="black")
    img.save(out)


def render_scene(i, scene, cfg, work):
    mp3, img = work / f"s{i}.mp3", work / f"s{i}.jpg"
    n = len(cfg["scenes"])
    progress(i, n, f"scene {i + 1}: voice")
    for attempt in range(4):  # edge-tts is a free service; it times out now and then
        try:
            words = asyncio.run(tts(scene["text"], cfg.get("voice", "en-US-GuyNeural"), mp3))
            break
        except Exception as e:
            print(f"  voice retry {attempt + 1}: {type(e).__name__}", file=sys.stderr)
            time.sleep(5)
    else:
        raise SystemExit(f"voice failed for scene {i + 1}")
    progress(i, n, f"scene {i + 1}: image")
    if not img.exists():
        fetch_image(f'{scene["image"]}, {cfg.get("style", "")}, vertical, highly detailed', img, i + 7)
    progress(i, n, f"scene {i + 1}: clip")
    dur = duration(mp3) + 0.25
    frames = int(dur * FPS)

    # caption chunks, each shown until the next one starts
    chunks = [words[j:j + WORDS_PER_CAPTION] for j in range(0, len(words), WORDS_PER_CAPTION)]
    inputs, filt, last = ["-i", str(img), "-i", str(mp3)], [], "v0"
    zin = "in" if i % 2 == 0 else "out"  # alternate zoom direction per scene
    z = "min(zoom+0.0009,1.18)" if zin == "in" else "if(eq(on,0),1.18,max(zoom-0.0009,1.0))"
    filt.append(f"[0:v]scale={int(W*1.2)}:{int(H*1.2)},zoompan=z='{z}':d={frames}"
                f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},setsar=1[v0]")
    for k, ch in enumerate(chunks):
        png = work / f"s{i}c{k}.png"
        caption_png(" ".join(w for _, _, w in ch).upper(), png)
        inputs += ["-i", str(png)]
        start = ch[0][0]
        end = chunks[k + 1][0][0] if k + 1 < len(chunks) else dur
        filt.append(f"[{last}][{k + 2}:v]overlay=0:{int(H * 0.62)}"
                    f":enable='between(t,{start:.3f},{end:.3f})'[v{k + 1}]")
        last = f"v{k + 1}"
    out = work / f"s{i}.mp4"
    run("ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", f"[{last}]",
        "-map", "1:a", "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt",
        "yuv420p", "-r", str(FPS), "-c:a", "aac", "-ar", "44100", "-ac", "2", str(out))
    return out


def main(d):
    d = Path(d).expanduser().resolve()
    cfg = json.loads((d / "script.json").read_text())
    assert cfg.get("scenes"), "script.json needs scenes"
    work = d / "work"
    work.mkdir(exist_ok=True)
    clips = []
    for i, s in enumerate(cfg["scenes"]):
        clips.append(render_scene(i, s, cfg, work))
    n = len(cfg["scenes"])
    progress(n, n, "join")
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{c}'\n" for c in clips))
    joined = work / "joined.mp4"
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined))
    final = d / "final.mp4"
    music = cfg.get("music")
    if music and Path(music).exists():
        run("ffmpeg", "-y", "-i", str(joined), "-stream_loop", "-1", "-i", music, "-filter_complex",
            "[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", str(final))
    else:
        joined.replace(final)
    print(f"done: {final} ({duration(final):.1f}s)")
    progress(n, n, "done")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    PROGRESS = Path(sys.argv[1]).expanduser().resolve() / "progress.txt"
    PROGRESS.unlink(missing_ok=True)
    try:
        main(sys.argv[1])
    except BaseException as e:  # SystemExit too: fetch_image/voice raise it on failure
        msg = getattr(e, "stderr", None) or e  # ffmpeg/curl errors carry the useful bit in stderr
        msg = (msg.decode(errors="replace") if isinstance(msg, bytes) else str(msg)).strip().splitlines()
        PROGRESS.write_text(f"error: {type(e).__name__}: {msg[-1] if msg else ''}\n")
        raise
