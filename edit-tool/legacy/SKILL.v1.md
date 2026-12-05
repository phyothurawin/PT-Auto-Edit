---
name: cut-jonathan-livestream
description: Cut one of Jonathan's livestream recordings (mp4 + srt, optional mp3) into topic clips as rough-cut mp4s. Use when the user gives a Jonathan livestream folder and asks to cut, clip, or edit it into YouTube clips or Shorts.
---

# Cut Jonathan's livestream into clips

Editorial rules live in the user's note. Read it at the start of every run, because it keeps changing:
`D:\Obsidian\Theo_Win\Jonathan – Livestream Editing Workflow.md`

The rules below are the user's later decisions. Where they conflict with the note, these win.

## Decisions (from the user)
- **One recording at a time.** The user may have a TikTok and a YouTube recording of the same live. Cut only the folder they give you.
- **Mode comes from the video, not from you.** Check with `ffprobe` (width/height):
  - Landscape: YouTube clips, each **over 3 minutes**. The approved Oct 29 set ran 3.2–5.4 min.
  - Vertical: Shorts, each **60 seconds max**.
  - Never crop, reframe or scale. Leave the picture as it is.
- **No clip quota.** The count depends on the stream and how Jonathan speaks. Fewer strong clips beat many weak ones.
- **Short topics (landscape):** merge with a *related* topic to reach 3 min. If none is related, list it under "Skipped". Never pad with unrelated topics.
- **File names are the topic**, short and natural, e.g. `Top 10 API.mp4`, `Types of offer.mp4`, `AI Avatar.mp4`.
- **Output:** a `Clips` folder next to the source video. The user moves the files afterwards.
- **Cut sheet first.** Write it, wait for approval, then render. Skip the XML unless asked.
- **Do not re-transcribe or re-check the finished mp4s.** Verification happens in the cut sheet.
- **Subtitles: every landscape YouTube clip (over 3 min) gets its own `.srt`**, built from the original livestream SRT (see "Subtitle file for each YouTube clip" below). **Shorts (under 1 min) get no SRT.** Never write SRTs for clips that already exist, only for clips exported from now on.

## What he picks for Shorts (learned from the approved Oct 23 set)
12 posted Shorts, 1080×1920, 23–63 s (about 42 s on average; two ran just over 60 s, so treat 60 as a target, not a wall).
- **One takeaway each:** a rule ("don't do it free"), a number (3,000 impressions in 37 min, $70–80 per 1,000 ad impressions), a strong opinion, or an analogy. Business and marketing lessons, not tool or product pitches.
- **Titles are short claims** that name the takeaway: "Your Sales Page Is Too Complicated", "Under $100K: Focus on Content", "You're Not a Marketer if You Don't Have This".
- **They start on the strongest line**, often mid-sentence, and may keep a short live aside inside the clip (a viewer comment he answers, "okay, here we go").
- **Fewer is fine.** Skip tool lists, promo pitches, setup talk and near-duplicates. When in doubt, choose the clip that works with no context.

## Steps
1. **Inputs.** The user's folder should hold an mp4, an srt, and usually an mp3 (same audio as the mp4). If there's no mp3, read the mp4's audio.
2. **Read the whole SRT.** Map every topic with all its time ranges. He leaves topics and returns to them, so collect all the pieces before deciding any structure.
3. **Decide the clips** using the note. Remove chat reads, viewer greetings, "type in chat" asks, bot/spam talk, and silent typing. Keep a viewer question when the answer is valuable. Keep his natural speech. Start on a meaningful start; end on a finished sentence.
   - In the approved Oct 29 clips, brief on-topic asides stayed inside the clips (e.g. "take a screenshot and follow", an agent working in the background). Keep those by default, and list them under "Needs your call".
4. **Write the cut sheet**: `Clips\Cut sheet.md`. For each clip: name, total length, and a table of segments (approx start–end from the SRT, first words, last words). Then three lists: *Removed*, *Skipped (with reason)*, *Needs your call*. Then wait for approval.
5. **Resolve exact cut points** (below), update the cut sheet's times and first/last words, then render.
6. **Render**, then (landscape clips only) **write each clip's SRT**, then report the file names and lengths.

## Finding exact cut points
**Which SRT is it?** Early or loose timing only happens with YouTube auto-generated SRTs the user downloads (DownSub-style files, e.g. `[English (auto-generated)] … [DownSub.com].srt`, or a plain `.srt` from a YouTube live). SRTs exported from an editor (TikTok lives, `…-export.srt`) are not known to have this problem. Ask the user if you can't tell which kind it is.
- **YouTube auto SRT:** use the three-step method below.
- **Other SRTs:** trust them more. Still run the silence snap and a targeted Whisper window on a few cut points first. If they match to within about 0.2 s, use SRT times plus the silence snap for the rest, and use Whisper only where a cut isn't at a pause.

Tested on the Oct 30 YouTube auto SRT, 22 cut points:
- SRT cue times were within about ±0.4 s of the audio, with no drift. But cue boundaries sat up to 1.3 s from the sentence boundary, because a cue holds about 2 s of text and often two sentences.
- Snapping to silence was good (under 0.3 s) at real pauses. But it found nothing at mid-sentence starts, and snapped to the wrong pause sometimes (once by ~2 s).

So use SRT, then silence, then a *targeted* Whisper window:
1. **SRT** gives the approximate time.
2. **Silence candidates** from the audio:
   `ffmpeg -hide_banner -nostats -i "<audio>" -af silencedetect=noise=-32dB:d=0.12 -f null - 2>&1 | grep silence_`
3. **Targeted Whisper**, only for each cut point and never the whole stream. Extract about ±4 s around the point, then run `faster_whisper` (`small.en`, `device="cpu"`, `compute_type="int8"`, `word_timestamps=True`). Add the window's start offset back to the word times. Use these word times for the final cut, and read the first/last words off them for the cut sheet.
   - GPU failed on this machine (`cublas64_12.dll` missing), so use CPU.
   - Run Python with `-I` and write scripts to the scratchpad, never into the footage folder.
4. If the SRT is missing or badly off, transcribe the whole audio with word timestamps (about 2–3 minutes per 8 minutes of audio on CPU) and tell the user why.

## Cut rules
- Never cut inside a word.
- Start at the first word's onset minus up to 0.12 s. End at the last word's end plus up to 0.25 s. Never pad further than 60% of the gap to the neighbouring word.
- A mid-sentence start is fine when the rest of the sentence is a stronger opening than the full sentence (the user's example: start at "There is 4 offers…" instead of "People can't deny this offer, there is 4 offers…").
- Short Shorts may overlap each other; each needs its own clear message.

## Start-point lessons (from the first Shorts run)
Two of ten Shorts started wrong. Both starts came straight from Whisper's word start, and both sat in flowing speech with no real pause before them:
- **3 Dollar Avatar Video** began with a cough and "ahem", then "…so that", as if continuing the previous sentence.
- **13 Dollars vs 100 on Meta Ads** began with "…and so, now that…", a leftover word from the unfinished topic before it.

Whisper word starts can be 0.3–0.7 s off when no pause precedes the word. A cough or a trailing "and" falls into that gap. The silence snap didn't catch it, because a cough is not silence. Both clips ended well, so only starts need this care.

For every start from now on:
1. **Record the gap before the first word** (previous word's end to this word's start) and the two words before it. List every start with a gap under 0.2 s as **"tight start"** in the cut sheet's *Needs your call*, so the user knows to check the first second.
2. **Prefer a start after a real pause (0.25 s or more).** If the strongest line has no pause before it, start at the nearest sentence that does, or flag it as tight.
3. **Start-check, still no transcription of the finished clip:** after choosing a start, run a short Whisper window of about 3 s from the source beginning at that point, and confirm the first decoded word is the expected first word. If it is a leftover word ("and", "so", "um") or a non-word, move the start to the expected word's onset in that window. If the window decodes a cough or noise just before the word, start after it.
4. **Don't blindly take the later of the SRT time and Whisper time.** That would have cut into the first word of other Shorts that were fine.

## Rendering
One `ffmpeg` run per clip, with `trim`/`atrim` per segment, a 30 ms fade in and out on each audio segment, and `concat`:

```
[0:v]trim=S:E,setpts=PTS-STARTPTS[v0];
[0:a]atrim=S:E,asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st=<dur-0.03>:d=0.03[a0];
... one pair per segment ...
[v0][a0][v1][a1]...concat=n=N:v=1:a=1[v][a]
```
Encode with `-c:v libx264 -crf 18 -preset fast -c:a aac -b:a 160k`. Write to `Clips\<Topic name>.mp4`.

## Subtitle file for each YouTube clip
Landscape clips only. Save `Clips\<Topic name>.srt` next to `Clips\<Topic name>.mp4`, same filename, UTF-8, cue numbers from 1, times as `HH:MM:SS,mmm`, starting at `00:00:00,000`.

**Source:** the original livestream SRT. **Do not run Whisper or any speech-to-text on the exported clips.** Use the *final* segment times, the same ones the render used, in render order.

For each segment `(s, e)` in the clip, with `offset` = the total length of the segments before it:
1. Take every cue `(a, b, text)` that overlaps the segment (`a < e` and `b > s`).
2. Cues are about 2 s long and often straddle a cut, so keep only the words that belong inside the segment. Spread the cue's words evenly over `a..b` and keep a word if its midpoint falls in `[s, e]`. Skip a cue with no kept words, so no text from a removed sentence leaks in.
3. The new cue runs from `max(a + first_kept*dt, s) - s + offset` to `min(a + (last_kept+1)*dt, e) - s + offset` (`dt` = cue length / word count).
4. Segments from different parts of the livestream just follow each other. Their cues are joined in the final sequence order with their new offsets.

Then clean up:
- Remove `>>` speaker markers and sound tags like `[clears throat]`, trim spaces, drop empty cues.
- No cue may overlap the next one (clamp its end). Give a cue at least 0.2 s. Don't let the last cue run past the clip's duration.
- Don't split or reflow lines beyond that.

**Check without transcribing** (and report it): cue count and word count per clip, first cue starts near 0, last cue ends within the clip length, no overlaps, and the first and last cue text match the first and last words in the cut sheet.

**When the SRT can't match well enough** (it is missing, or clearly off): the cut-point Whisper windows you already ran give real word times at each cut. If those show the SRT is consistently early or late by more than about 0.3 s, apply that shift to the clip's cues and say so. Only if that doesn't fix it, align just the affected stretch, and tell the user which one. YouTube auto SRTs are usually within about ±0.4 s, so don't shift them for that alone.

## Optional Premiere XML (only if the user asks)
Write one Final Cut Pro 7 XML (`xmeml` v4) file that Premiere imports. It has one sequence per clip, with one clipitem per segment: `in`/`out` are source frames, `start`/`end` are timeline frames, and the frame rate comes from `ffprobe`. Link video and audio, and point `<pathurl>` at the source mp4. This has not been tested in Premiere yet. Ask the user to confirm the first import works, and fix the file if it doesn't.

## Not covered yet
- Long streams (1–3 hours) with real topic-jumping. Expect to refine the topic-mapping step after the first one.
- Silent typing detection and removing chat inside a topic. The segment list supports gaps, but it hasn't been tested on real material.
- A separate Tools short. Only make one when Jonathan actually explains what each tool does.
