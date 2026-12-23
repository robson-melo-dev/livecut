<h1 align="center">livecut ✂️</h1>

<p align="center">
  <strong>Turn a 2-hour live stream or podcast into ready-to-post shorts and long cuts — 100% local, no API, no subscription.</strong><br>
  Word-by-word captions · 9:16 face reframing · jump cuts · A/B thumbnails · chapters · publishing copy
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT"></a>
  <img src="https://img.shields.io/badge/runs-100%25%20local-blueviolet" alt="100% local">
  <img src="https://img.shields.io/badge/GPU-not%20required-blue" alt="CPU only">
  <img src="https://img.shields.io/badge/Claude%20Code-skill-D97757" alt="Claude Code skill">
  <a href="README.pt-BR.md"><img src="https://img.shields.io/badge/lang-pt--BR-009C3B" alt="Português"></a>
</p>

<p align="center">
  <img src="docs/demo.gif" alt="livecut demo: a 17-minute 16:9 interview on the left; on the right, the generated vertical short with hook, context card, face reframing and word-by-word captions" width="100%">
  <br><sub>A 17-minute interview → 2 shorts, rendered on a laptop CPU. Source: <a href="https://commons.wikimedia.org/wiki/File:Ward_Cunningham,_Inventor_of_the_Wiki.webm">“Ward Cunningham, Inventor of the Wiki”</a> by Vgrigas, <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>. The demo GIF is shared under the same license. <a href="examples/demo-ward-cunningham">Reproduce it</a>.</sub>
</p>

---

AI clipping tools charge a monthly fee, upload your videos to someone else's servers and decide for you what "viral" means. **livecut** runs on your own machine: Whisper transcribes locally, the editorial choices live in plain JSON files you (or Claude Code) write, and the CLI renders everything.

## What you get

From one long video:

| Output | Details |
|---|---|
| **Vertical shorts** (30–75 s) | 9:16 reframed on the speaker's face (YuNet), animated hook, word-by-word captions with the active word highlighted |
| **Long cuts** (8–20 min) | Jump cuts (pauses > 0.6 s removed), alternating 1.2× punch-in for pacing, teaser + animated title |
| **Context cards** | Pop-in callouts for names, acronyms and numbers |
| **Thumbnails** | 1280×720 A/B variants with the presenter cut out (rembg) |
| **Publishing kit** | Chapters computed on the final timeline, `.srt` captions, `PUBLISH.md` with titles and descriptions |

Everything is cached by content: change one script and only that piece re-renders.

## How it works

```
video.mp4 ──► livecut init ──► transcript (Whisper, local)
                                  │
                     you or Claude Code pick the moments
                                  │
                                  ▼
                         edits/*.json  (anchors = phrases, not timestamps)
                                  │
                livecut all ──► out/shorts · out/long · out/thumbnails · PUBLISH.md
```

The edit scripts reference **phrases**, not exact timestamps: `"from": "the weekend doesn't pay back"`. livecut finds the exact words in the audio, so approximate times (±15 s) are enough.

## Install

Python 3.10+. ffmpeg is bundled (imageio-ffmpeg), so you don't need to install it.

```bash
pip install "livecut-cli[download] @ git+https://github.com/robson-melo-dev/livecut"
```

Whisper and segmentation models download on first run.

### With Claude Code (recommended)

```bash
claude plugin marketplace add robson-melo-dev/livecut
claude plugin install livecut@livecut
```

(Or copy the skill manually: `git clone https://github.com/robson-melo-dev/livecut && bash livecut/scripts/install-skill.sh`.)

Then just ask:

> make 5 shorts and 1 long cut from `~/videos/episode-12.mp4`

Claude reads the transcript cheaply (`outline`, `lines`, `probe`), picks moments using the retention rules in [`SKILL.md`](plugin/skills/livecut/SKILL.md), writes the edit scripts, renders and checks the output.

## Usage (CLI)

```bash
livecut -p ep12 init episode-12.mp4 --names "Alex Rivera, Deep Work Podcast"   # or a YouTube URL
livecut -p ep12 outline | head -n 40      # one line per minute: map the topics
livecut -p ep12 lines 1200 1270           # lines with times, to pick anchor phrases
livecut -p ep12 probe 1210 "the weekend doesn't pay back"   # test an anchor
# write edits/*.json (see examples/edits)
livecut -p ep12 all                       # render + thumbs + publish + check
```

Example scripts: [`examples/edits/s01-sleep-debt.json`](examples/edits/s01-sleep-debt.json) (short) and [`examples/edits/L1-deep-work-system.json`](examples/edits/L1-deep-work-system.json) (long cut).

### Performance (CPU)

| Step | Time |
|---|---|
| Transcription (`small`) | ~1 min per minute of video |
| Each short | ~3–6 min |
| Each long cut | ~1.5× its duration |

## Project folder

```
project.json         source, size, fps, names (Whisper prompt), fix (spelling), credit
source/transcript.*  transcript by segment
edits/*.json         edit scripts
work/                cache (pieces, plans, anchors, word timings, subtitles)
out/                 shorts/, long/ (+ .srt), thumbnails/, PUBLISH.md
```

## Roadmap

- [x] Demo and reproducible sample project
- [ ] Long-cut demo
- [ ] PyPI release (`pip install livecut-cli`)
- [ ] GPU acceleration flag
- [ ] More caption styles and fonts
- [ ] English docstrings across the codebase

Contributions are welcome. Open an issue before large changes.

## Responsible use

Only cut content you own or have permission to use. Credit the original creator in descriptions (`credit` in `project.json`).

## Support

If livecut saved you a subscription, consider supporting the project:

- ⭐ **Star the repo.** It helps other creators find it.
- 💖 [GitHub Sponsors](https://github.com/sponsors/robson-melo-dev)
- 🇧🇷 Pix via [LivePix](https://livepix.gg/asaventurasderobson)

## Author

Built by **Robson Melo de Souza**, a fullstack developer working on AI automation and video tooling. Open to remote contracts: [LinkedIn](https://www.linkedin.com/in/robsonthedev/) · [GitHub](https://github.com/robson-melo-dev).

## License

[MIT](LICENSE). Bundled fonts and models keep their own licenses: see [NOTICE.md](NOTICE.md).
