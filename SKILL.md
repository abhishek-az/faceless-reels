---
name: faceless-reels
description: Make faceless vertical short videos (Reels/TikTok/Shorts) end to end. Claude writes the script, then free tools add the voiceover, AI images, Ken Burns motion and word-by-word captions. Supports recurring "series" by niche. Use for: make a reel, faceless video, new episode of my series, /faceless-reels.
---

# Faceless Reels

Claude (this session, on the user's subscription) is the script writer. `render.py` does the rest:
edge-tts voice → Pollinations AI images → ffmpeg zoom/pan → captions burned in → 1080x1920 mp4.
No API keys.

Output root: `~/reels/`. Series configs: `~/reels/series/<slug>.json`.

## Args

- `/faceless-reels <topic>`: one-off reel about that topic.
- `/faceless-reels series new`: ask for niche, art style, voice and music, then write the series config.
- `/faceless-reels series <slug>`: next episode of that series. Pick a fresh topic in the niche that is
  not in `history`, then append it to `history`.
- `/faceless-reels series list`: list the configs.

Series config shape:
```json
{"niche": "scary stories", "style": "dark cinematic digital painting, moody lighting",
 "voice": "en-US-ChristopherNeural", "music": null, "scenes": 8, "history": []}
```

## Steps

1. **Script.** Write `~/reels/<YYYY-MM-DD>-<slug>/script.json` (shape is in render.py's docstring).
   - 6–10 scenes, 110–160 spoken words total (~45–60 s).
   - Scene 1 is the hook: a single sentence that creates a question. No "In this video".
   - Short spoken sentences with no emojis, hashtags, stage directions or symbols the voice would read aloud.
   - The last scene pays off the hook. Add a follow line only if the user wants one.
   - `image`: one concrete visual per scene (subject, setting, action, camera angle). Leave text and words out of
     images, and keep the characters consistent across scenes by describing them the same way each time.
   - **One person per image.** The free image model merges two people into one (bearded women, swapped
     clothes). Show the other character by implication (a hand, an off-screen glow) or give them their own scene.
     Spell out age and gender plus a distinctive feature, such as "a bearded man in his late 20s".
   - `style`: the series style, or one that fits the topic. Some to suggest: dark cinematic digital painting,
     anime key visual, 3D Pixar-style render, vintage comic book, photorealistic 35mm film,
     watercolor storybook, Renaissance oil painting.
   - Voices (edge-tts): en-US-GuyNeural (narrator), en-US-ChristopherNeural (deep/serious),
     en-US-AriaNeural (warm female), en-US-JennyNeural, en-GB-RyanNeural, en-AU-WilliamNeural.
     Other languages work too; list them with `uvx edge-tts --list-voices`.
2. **Render.** Run `D=<that dir>; rm -f "$D/progress.txt"; uv run ~/.claude/skills/faceless-reels/render.py "$D"`
   in the background (`run_in_background`). Right after, start a `Monitor` (timeout_ms 1800000) with the same
   `D=` and this command, which prints a bar each time `progress.txt` changes and exits on done, error or a dead render:
   ```bash
   D=<that dir>; last=; while :; do s=$(cat "$D/progress.txt" 2>/dev/null)
   if [ -n "$s" ] && [ "$s" != "$last" ]; then last=$s
     case $s in error*) echo "$s"; exit 1;; esac
     n=${s%%/*}; t=${s#*/}; t=${t%% *}; f=$((30*n/t))
     echo "[$(printf "%${f}s" | tr ' ' '#')$(printf "%$((30-f))s" | tr ' ' '-')] $s"
     case $s in *done) exit 0;; esac; continue; fi
   pgrep -f "[r]ender.py $D" >/dev/null || { sleep 1; [ "$(cat "$D/progress.txt" 2>/dev/null)" != "$last" ] && continue
     echo "render died without done/error (last: ${last:-nothing}); check its output"; exit 1; }
   sleep 2; done
   ```
   Relay every Monitor event to the user as a code block containing the bar line.
   Images are made locally with Z-Image Turbo via mflux (`uv tool install --python 3.12 mflux`, ~6 GB model
   downloaded on first use): ~20–40 s per image, no watermark, no API. If mflux is missing, the script falls back to
   Pollinations, which is watermarked and limited to 1 image every 45 s. Images are cached in `work/`, so a re-run
   only regenerates the missing ones.
3. **Post copy.** Write `post.txt` in that dir with a title, a 1–2 line caption and 5 hashtags.
4. **Check.** Pull one frame (`ffmpeg -ss 3 -i final.mp4 -frames:v 1 work/check.png`), look at it,
   and fix any caption overlap or bad image by editing that scene's prompt, deleting `work/s<i>.jpg`
   and re-rendering.
5. Report the path to `final.mp4` and the duration.

## Hands-off schedule (uses the same subscription)

Headless runs go through `claude -p`, which uses the logged-in subscription. Example crontab line
(daily at 9am):
```
0 9 * * * cd ~/reels && ~/.local/bin/claude -p "/faceless-reels series scary-stories" --permission-mode acceptEdits --allowedTools "Bash Write Edit Read" >> ~/reels/cron.log 2>&1
```
Posting stays manual. Auto-posting to IG/TikTok/YouTube needs each platform's developer app and OAuth,
which is not set up here.
