# faceless-reels

A [Claude Code](https://claude.com/claude-code) skill that makes faceless vertical short videos (Reels, TikTok,
Shorts) from a one-line topic. It runs on your existing Claude subscription with no API keys.

```
/faceless-reels gta6 effects on couples (funny)
```

The pipeline:

1. **Script:** Claude writes a hooky 45–60 s script, one image prompt per scene, an art style and a voice.
2. **Voice:** free Microsoft Edge neural voices ([edge-tts](https://github.com/rany2/edge-tts)), with word timings.
3. **Images:** made locally with [Z-Image Turbo](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) on Apple Silicon via [mflux](https://github.com/filipstrand/mflux), about 20–40 s per image.
   If mflux isn't installed, it falls back to [Pollinations](https://pollinations.ai), which adds a watermark and is rate-limited.
4. **Motion and captions:** ffmpeg adds a slow zoom to each scene, and bold captions appear three words at a time, synced to the voice.
5. **Output:** a 1080x1920 `final.mp4`, plus `post.txt` with a title, caption and hashtags.

A live progress bar shows in the Claude Code chat while it renders.

## Requirements

- macOS on Apple Silicon (for local images), with [Claude Code](https://claude.com/claude-code)
- `ffmpeg` (`brew install ffmpeg`)
- [`uv`](https://docs.astral.sh/uv/) (it installs edge-tts and Pillow on the fly)
- mflux, for local images: `uv tool install --python 3.12 mflux`. The ~6 GB model downloads on first use.

## Install

```bash
git clone <this-repo-url> ~/.claude/skills/faceless-reels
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

`claude -p` runs headless on the same subscription. This crontab line makes a daily episode:

```
0 9 * * * cd ~/reels && claude -p "/faceless-reels series scary-stories" --permission-mode acceptEdits --allowedTools "Bash Write Edit Read" >> ~/reels/cron.log 2>&1
```

Posting is manual. Auto-posting to Instagram, TikTok or YouTube needs each platform's developer app and OAuth.

## Settings (env vars)

| Var | Default | Purpose |
|---|---|---|
| `REELS_IMAGE_MODEL` | `mflux-community/z-image-turbo-mflux-q4` | mflux model to use |
| `REELS_IMAGES` | (unset) | Set to `pollinations` to skip local generation |
| `POLLINATIONS_TOKEN` | (unset) | Removes the fallback's watermark and rate limit |
