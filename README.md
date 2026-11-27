# faceless-reels

A [Claude Code](https://claude.com/claude-code) skill that makes faceless vertical short videos (Reels, TikTok,
Shorts) from a one-line topic. It runs on your existing Claude subscription with no API keys.

```
/faceless-reels gta6 effects on couples (funny)
```

The pipeline:

1. **Script:** Claude writes a hooky 45–60 s script, one image prompt per scene, an art style and a voice.
2. **Voice:** free Microsoft Edge neural voices ([edge-tts](https://github.com/rany2/edge-tts)), with word timings.
3. **Images:** made locally with [Z-Image Turbo](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) on your GPU.
   Macs use [mflux](https://github.com/filipstrand/mflux), and Windows/Linux machines with an NVIDIA GPU use PyTorch CUDA.
   With no supported GPU, it falls back to [Pollinations](https://pollinations.ai), which adds a watermark and is rate-limited.
4. **Motion and captions:** ffmpeg adds a slow zoom to each scene, and bold captions appear three words at a time, synced to the voice.
5. **Output:** a 1080x1920 `final.mp4`, plus `post.txt` with a title, caption and hashtags.

A live progress bar shows in the Claude Code chat while it renders.

## Requirements

All platforms need [Claude Code](https://claude.com/claude-code), `ffmpeg` and [`uv`](https://docs.astral.sh/uv/).
uv installs the Python packages on the fly.

| | macOS | Windows |
|---|---|---|
| ffmpeg | `brew install ffmpeg` | `winget install Gyan.FFmpeg` |
| uv | `brew install uv` | `winget install astral-sh.uv` |
| Local images | Apple Silicon + `uv tool install --python 3.12 mflux` (~6 GB model on first use) | NVIDIA GPU with a recent driver. Nothing else to install: the first render downloads PyTorch CUDA and the ~20 GB model. |

Which image engine is used:

| Machine | Engine | Speed |
|---|---|---|
| Mac, Apple Silicon | mflux, 4-bit | ~20–40 s/image |
| NVIDIA, 20 GB+ VRAM | PyTorch CUDA, bf16, all on the GPU | ~5–15 s/image |
| NVIDIA, 6–16 GB VRAM (most laptops) | PyTorch CUDA, 4-bit + CPU offload | ~20–60 s/image |
| No supported GPU (AMD, Intel, CPU only) | Pollinations (watermarked, rate-limited) | ~45 s/image |

The model loads once per reel. Windows laptops need ~16 GB of system RAM for the 4-bit path.

## Install

macOS / Linux:
```bash
git clone <this-repo-url> ~/.claude/skills/faceless-reels
```
Windows (PowerShell):
```powershell
git clone <this-repo-url> "$env:USERPROFILE\.claude\skills\faceless-reels"
```

Restart Claude Code, then run `/faceless-reels <topic>`.

## Usage

| Command | What it does |
|---|---|
| `/faceless-reels <topic>` | One reel about that topic |
| `/faceless-reels series new` | Set up a recurring series (niche, art style, voice, music) |
| `/faceless-reels series <slug>` | Next episode of that series, skipping topics already used |
| `/faceless-reels series list` | List your series |

Output goes to `~/reels/<date>-<slug>/`. To render a script by hand:

```bash
uv run render.py ~/reels/2026-01-01-my-reel   # the folder must contain script.json
```

The `script.json` format is documented at the top of `render.py`.

### Hands-off schedule

`claude -p` runs headless on the same subscription. `SKILL.md` has a ready-made daily job for crontab (macOS/Linux)
and for Task Scheduler (Windows).

Posting is manual. Auto-posting to Instagram, TikTok or YouTube needs each platform's developer app and OAuth.

## Settings (env vars)

| Var | Default | Purpose |
|---|---|---|
| `REELS_IMAGES` | auto | Force an engine: `mflux`, `torch` (CUDA, or Apple MPS) or `pollinations` |
| `REELS_IMAGE_MODEL` | `mflux-community/z-image-turbo-mflux-q4` | mflux model to use (Mac) |
| `POLLINATIONS_TOKEN` | (unset) | Removes the fallback's watermark and rate limit |
