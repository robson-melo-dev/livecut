---
name: livecut
description: Turns a recorded live stream, podcast or long video into long cuts (8–20 min, one topic) and vertical shorts (30–75 s) built for retention — reads the transcript, picks the moments, writes the edit scripts (edits/*.json) and runs the `livecut` CLI (jump cuts, 9:16 face reframing, word-by-word captions, cards, teaser, A/B thumbnails, chapters and publishing copy). Use when the user points to a video (.mp4 or link) and asks for cuts, shorts, clips, reels/TikToks, highlight videos, thumbnails for cuts, or wants to redo/adjust an existing cut.
---

# livecut

The `livecut` CLI does the video work locally; you do the editorial work (which moments, hooks, titles).

```bash
livecut -p "<project>" <command>
```

One project folder per video (ask the user where; default `./livecut/<slug>`).
Long commands (`init`, `render`, `all`) take minutes: run them in the background with a log file
(`> "<project>/render.log" 2>&1`, `PYTHONWARNINGS=ignore`), wait for completion, then
`grep -E "^ok|FAILED|skipped|outside the cut" <log>`.

## 1. Extract

```bash
livecut -p "<project>" init "<video.mp4 or URL>" --names "Host Name, Channel, jargon, acronyms" --credit "Full episode: <link>"
```

CPU: ~1 min per minute of video (`small` model). Language is auto-detected (`--lang en` to force).
Creates `project.json` and `source/transcript.txt`. Then adjust `project.json`: `fix` (words Whisper
misspells, e.g. `{"kubernets": "Kubernetes"}`) and `credit`.

## 2. Map the video (cheap on context)

- `livecut outline` — one 60 s block per line. Read it in windows (`| sed -n '1,40p'`) and note topics
  with start/end. Skip warm-up, chat reading and housekeeping.
- `livecut lines 4640 4760` — lines with time in seconds, to find exact start/end phrases.
- `livecut probe 5570 "let's say that"` — exact word timings near T and an anchor test.

## 3. Choose (retention rules)

**Shorts (30–75 s, ideal 45–60):** one idea with a payoff. Second 1 is the strongest line (question,
number, bold claim), never "so, um...". End on the conclusion, no tail. You may join 2–3 nearby pieces
of the same argument. Good candidates: lists ("3 things"), concrete numbers, stories with a twist,
predictions, practical advice, controversy.
**Long cuts (8–20 min):** one continuous topic, a title that promises an answer. Start with the core
and use `teaser: true` with a short first segment (5–15 s) — the strongest line of the cut itself — that
plays before the title. Cut long digressions (multiple segments).
**Cards (callouts):** only when they add something: who is being mentioned, an acronym explained, a
number, a date, a numbered list. Never a card that repeats the speech. Card facts must be verifiable;
a guest's opinion stays as their speech, never as an assertive card.
**Thumbnails:** 2 per long cut. 2–4 huge words (line 2 in the accent color), a short tag, a face with
expression (open mouth, looking at the camera). Use `livecut faces <a> <b> --step 0.5` and open the
sheet to pick the time; eyes open, facing forward.

## 4. Write `edits/<id>.json`

Ids: `s01-slug` (shorts), `L1-slug` (long cuts). Times are **source times**, approximate (±15 s): the
tool finds the exact phrase in the audio. Full examples in `examples/edits/`.

```json
{"id": "s01-sleep-debt", "type": "short", "hook": "YOU CAN'T CATCH UP ON SLEEP",
 "segments": [{"near": [1210, 1262], "from": "the weekend doesn't pay back", "to": "and that's the real cost"}],
 "callouts": [{"near": 1240, "say": "sleep debt", "title": "SLEEP DEBT", "sub": "optional", "dur": 4}],
 "publish": {"title": "You can't catch up on sleep on weekends"}}
```

- `near: [a, b]`: `a` ≈ start of the `from` phrase, `b` ≈ end of the `to` phrase. Phrases of 4–7 words,
  unique in the window, copied from the transcript.
- `segments` also accepts `[start, end]` in seconds (no anchors).
- `hook` (short): up to ~35 characters, shown at 0–4 s. `title` (long): `\n` breaks the line.
- Thumbnail themes: red, yellow, blue, green, purple.

## 5. Render and check

```bash
livecut -p "<project>" all            # or: render s01 L1 · thumbs · publish · check
```

Shorts take ~3–6 min each on CPU; long cuts ~1.5× their duration. Pieces are cached by content:
editing a script only re-renders what changed.

**Always check** (`check` prints a contact sheet and the first/last words of each cut): open
`work/check/<id>.jpg`; speech must start and end where the script intends; in long cuts the title
appears after the teaser. Open the thumbnails in `out/thumbnails/`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `anchor not found (0.4x)` | `livecut probe <t> "<phrase>"`: copy the phrase as Whisper wrote it; fix `near` (the phrase must be within ~30 s of `a`/`b`). |
| Segment too short (2 s teaser) | `from` matched the wrong place: use a more specific phrase or a tighter `near`. |
| `callout skipped` / `outside the cut` | `say` is not in the audio near `near`, or the time fell outside the segments. |
| Wrong name in captions | `fix` in the edit or in `project.json` (applies to all). |
| Face cropped in a short | Two people in the shot: split the segment or accept the screen framing. |
| `no person in frame` | Pick another `at` for the thumbnail (`faces`). |

## Delivery

Tell the user where `out/shorts`, `out/long` (+ `.srt` to upload as captions), `out/thumbnails` and
`out/PUBLISH.md` are; remind them to replace the link in descriptions and to confirm they have the
rights to cut the content if it belongs to someone else.
