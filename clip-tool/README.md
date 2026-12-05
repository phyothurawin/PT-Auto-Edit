# Clip Tool

Local Windows editor for turning livestream recordings and timestamp plans into Shorts and Long Clips.

## Set up on Windows

Install the Codex CLI on the editing computer and run `codex login` once. Select the ChatGPT sign-in option and confirm with `codex login status`.

1. Install Python 3.12 and put `ffmpeg` and `ffprobe` on your PATH.
2. In the Clip Tool folder, run `python -m pip install -r requirements.txt`.
3. The tool uses the `distil-large-v3` model from the local Hugging Face cache. If the cache is empty, run `python -c "from faster_whisper.utils import download_model; download_model('distil-large-v3')"` once.
4. Double-click `run.bat`. Choose the livestream folder containing the video and any existing SRT or plan JSON files.

Keep your B-roll media in `B-Roll` or set `CLIP_BROLL` to an existing folder. Set `CLIP_ICONS` and `CLIP_LUTS` to point to your local image and LUT libraries. The `CLIP_LIVESTREAMS`, `CLIP_OUTPUT_YT`, and `CLIP_OUTPUT_TT` variables override the default tracker and export folders.

The command-line examples below use `<folder>` for the livestream folder.

## Daily flow
```
python clip.py new     "<folder>"     # reads the video, picks long clips (landscape) or Shorts (vertical)
python clip.py prepare "<folder>"     # writes <folder>\Clips\for_claude.md and starts the review proxy
```
Use ChatGPT with the SRT and master prompt, then import its plan.json. Alternatively use Start planning in Codex.
```
python clip.py resolve "<folder>"     # exact cut points; lists anything that needs a look (tight starts, unmatched anchors)
python clip.py sheet   "<folder>"     # Cut sheet.md to read
python clip.py export  "<folder>"     # renders from the ORIGINAL file; SRT for long clips only; both Premiere XMLs
```
Options: `--clips "A,B"` only those, `--force` re-render, `--no-xml`, `--nvenc` GPU encode, `--out DIR` keep project files and output elsewhere (use this for tests).

## Look of the screen (v2)
Floating panels on a darker page, in neutral greys with one lime accent (dark and light themes, the ◐ button). **Top bar:** the views (Review, Plan, History, Find, Fillers, Learn, Keys, Settings, Summary), the file name and messages, undo / redo / theme, and the green **Export** button. **Left:** the project picker and the clips (clicking a clip keeps the list where you scrolled it). **Centre:** the preview with a timecode (h:mm:ss:frame), play / pause, frame steps and clip start / end, then the play modes and Approve / Reject. **Right, Details:** tabs **Segments** (cut points and their adjust buttons) and **Transcript** (words, cut by text); the tab you use is remembered. **Bottom:** the timeline across the whole width, with a Clips lane and an Audio lane. Screens such as Export, Plan, History and Videos use the whole middle. **Title tab (Shorts only, in Details):** the title on the card (also the video's file name), the icon, its size and position with a live preview (the title is shown over the video for the whole clip; there is no separate "On the video" box any more). **Make default for all clips** (button under the sliders, after you adjusted one clip) copies that clip's whole-title size, icon size / width / height and positions to every other clip of the stream (asks first, Undo brings the old settings back) and makes them the starting values of new clips. **Icon width** and **Icon height** stretch the icon tile sideways and up-down on their own (100% = square; the title boxes follow the icon's height). **Whole title size** scales the whole card (title and icon) from its top centre; **Icon size** only the icon. The title card is shown **over the preview video**: drag it with the mouse to move it (**Reset position** puts it back). On export it is **burned into the video** at that position (a clip with a burned-in title is always re-encoded, never copied; the transparent `Title cards\<title> title.png` is still saved). The timeline has a **Titles** lane that shows where each title sits, matched to its clip. **Two-line titles:** in the Title tab, **Ctrl+Enter** (or Shift+Enter) starts a new line in the title and **Enter** saves; the card, the preview and the burned-in title use your line break, while the video file name, the clip list and `Shorts titles.txt` show the title on one line. **Volume:** the slider next to the speaker button under the preview sets the loudness of the selected clip, 0 to 200% (100% = as recorded). You hear it in the preview, and the export applies it (a clip with a changed volume is re-encoded, never copied). The speaker button only mutes the preview. **✨ Generate a title** (Title tab): Codex reads only this clip's transcript and writes one short, simple, TikTok-style title (3 to 6 words, never one already used by another Short); it goes into the title box and Undo brings the old one back. **Copy transcript** copies only this clip's transcript (the kept parts) for ChatGPT. **Combine:** every clip in the list except the selected one has a **⧉ Combine** button: it adds that clip's segments to the end of the selected clip and removes it from the list (Undo, Ctrl+Z, brings it back). **Segments tab:** each segment is one row of icons: ↑ ↓ play it earlier or later in the clip (it jumps over removed segments; greyed out at the top or bottom), → set the start to the playhead, ← set the end to the playhead, ✂ cut out a part (click, move the video, click again), 🎞 make this segment a clip of its own (asks for its title; it leaves the current clip), ⇥ move or copy this segment to the end of another clip (a small list of the other clips with Move and Copy buttons; Undo brings it back), 🗑 remove it (↺ puts a removed one back). The nudge buttons, pause and word snaps, context play and the Adjust drop-down are gone (drag the white edges on the timeline instead). **Full screen** (⛶ at the corner of the preview): the preview with its title, play controls, Previous / Next clip and Approve / Reject fills the screen, with a slim timeline under it (clips drawn as outlines, the audio lane as usual); Esc leaves. **Overlapping parts:** when a part of a clip starts inside the part before it, they are joined on: the shared stretch plays and exports once (the clip length and the export use the joined result; your cut points are not changed). **Portrait videos** (Shorts) are shown whole: the preview column becomes narrow and the Details panel wide. **Timeline:** the mouse wheel scrolls along the stream, Ctrl + wheel zooms around the pointer, dragging the time ruler or the scroll bar below the lanes also scrolls; click another clip's block to select it; the selected clip's block has white edges: drag the left or right edge to trim its start or end (same as the waveform edges). The design is our own variant, inspired by the look of an open-source editor; no code or assets were copied.

## Review screen
**New project from the screen:** click **＋ New project** and choose the livestream folder in the Windows folder window (an existing SRT is optional). **Plan** (button in the clip list, and on the setup screen) shows what Codex picked and why before you cut or export. The screen then walks through the rest: use ChatGPT or Codex to prepare `plan.json`, click **Check with Codex**, and the review opens by itself. The project picker at the top left switches between projects. The terminal commands below still work.

Double-click `run.bat` (starts `server.py` on http://localhost:8765 and opens a Chrome app window (Edge if Chrome is missing)). The newest project in `%APPDATA%\clip-tool\projects.json` opens; add `?out=<project folder>` to the address for another.
- Left: clips (tick to include, rename in place, filter by kind, flags), **☑ Select all** / **☐ Unselect all** above the list tick or untick every clip in one click (with a "n ticks" count; Undo reverses the whole lot), **Export ticked**, export history.
- **▶ Around cuts** (next to ▶ Selected parts and ▶ Whole video, under the preview): plays only the 3 seconds before and the 3 seconds after every cut in the clip (end of one part, then the start of the next), to check that each cut matches. Stops at the end.
- **Look → Blur** (Details, every mode): **＋ Add blur square** puts a blur over the preview to hide private details (names, keys, emails). Drag it to move it, drag its corner to resize, or use the sliders **Width / Height / Blur strength / Feather / Left / Top**. You can add several (Blur 1, Blur 2, ...) and remove each one. A square belongs to the segment under the playhead when you add it and only blurs while that segment plays (click its name in the list to jump there); **Feather** softens its edge. **Make default for all blurs** (under the selected square) copies its position, size, strength and feather to every blur square of the stream (each keeps its segment), and new squares start with those settings; Undo reverses it. The preview shows the real blur live, and the export burns it in (before the title card, so the title stays sharp). A clip with a blur is always re-encoded, never copied. Undo / Redo cover it.
- Centre: player (original file; the review proxy is used automatically if the browser cannot play HEVC), **Play clip** (segments back to back), per-segment play with 3 s context, nudge buttons (0.1 s / 0.5 s, snap to previous/next pause from `silence.json`), remove/restore segment, **✂ Cut out a part** (stutters, repeats: mark start, move the video, mark end) and **＋ Add segment** (same two clicks), Undo (Ctrl+Z), whole-stream strip, optional reason and scope chips (applied to the next decision).
- Right: SRT text around each cut; sentences outside the cut are struck through.
- Every decision is saved in `project.json` and appended to `editorial/decisions.jsonl`. A nudge is stored as `decisions.nudge["<segment>"] = {ds, de}`; a nudged segment takes SRT words from time, not from exact word positions. Nudging back to zero removes the entry.
- Video endpoint `/video?out=..&v=orig|proxy` answers HTTP Range (206), so 2-3 GB files seek. Export uses `clip.cmd_export`: original file only.

**Export history** (button at the bottom of the clip list): every export run, per clip whether the file still matches the current cuts (up to date / changed / missing), **Show** opens it in File Explorer, **Re-export changed** cuts again only the ticked clips whose cuts changed.

### More editing tools
- **Frame** adjusts the whole picture in both long clips and Shorts. Use the position and size sliders, or click **Center picture** to center it at its current size. **Reset this clip** restores the original placement and size.
- **Keys**: set your own shortcuts for every action (set start/end, cut out, remove, play modes, next clip...). Kept in the browser.
- **Find**: search the whole transcript; add a hit to the clip or start a new clip from it.
- **Fillers**: lists ums/uhs, repeated words and long pauses in the clip; tick and cut them in one undoable step. Whisper keeps only some ums, so the subtitle file's ums are listed too (to listen to).
- In **Segments**, **Remove silent parts** shortens long pauses inside the selected clip. **Remove silent parts for all clips** applies the same edit to every clip in the project. The tool looks for quiet gaps of about 1.35 seconds or longer and leaves about a second for an unfinished thought or three quarters of a second after a sentence. **Undo** restores the entire edit.
- **＋ New clip** (top of the clip list; keyboard **N**, changeable in Keys → "New clip at the playhead"): makes another clip / topic of 30 s starting at the playhead; it asks for a name, then trim it, add parts or rename it. (Find → *New clip* does the same from a search hit.)
- **Combine / Split** clips, **↑ ↓** reorder segments, a **note** box per clip (saved to the decisions log), drag the green edges on the waveform to trim.
- **Export** opens a screen: quiet mode (2 threads, low priority), GPU encode, start now or at a set time; it runs in the background.
- Choose **+ Long Clips** to use the long-form workflow with either source orientation. Vertical Long Clips export at **1080 × 1920**. Footage with a different aspect ratio is centered with padding so the whole frame stays visible.
- Resolve now also writes `Cut sheet.md`.

### Export, text edit, help
- **Export** screen: choose **where** the videos, SRTs and Premiere XML go (default: the project's `Clips` folder), quiet mode, GPU, start time. A progress bar shows clip n of N and the percent of the clip being cut, also under the clip list. When done: a notice, a beep, a Windows notification (if enabled) and a **Show folder** button. **← Back to review** (or Esc) is at the top of every screen.
- **Edit by text** (needs the word transcript): drag over words in the right pane, **Delete** cuts them, **Enter** puts struck-through words back.
- **?** (bottom right, or the ? key) explains the whole flow.

### Title cards (Shorts)
Each Short export also writes `<name> title.png`: a transparent 1080x1920 card in the layout of `title-short-template.html` (one white box per line, joined into one shape with smooth round curves where a narrower line meets a wider one, Poppins ExtraBold, icon tile behind the first line). **A Short is named by its catchy title** (yours, else the `title` Codex writes in the plan): the video file, the card file, the clip list and `Shorts titles.txt` all use it (file names lose the characters Windows does not allow, such as `? :`). Edit it in the title bar between the play buttons and the segment list (icon thumbnail + title; **Icon ▾** opens the icon choice, size and position), or rename the clip in the list.
- **Icon.** Shorts start with **No icon**. In **Title**, choose a suggested image manually or use **Other image** to pick a file. Select **No icon** to remove it from the preview and future exports.
- What Jon says for each image comes from its file name; `icon-aliases.json` (button **Edit names**) lists other spellings, images to ignore (TikTok, Instagram and similar are ignored by default) and tools to watch for.
- **Size, Left/right, Up/down** sliders place the icon (live preview); the boxes follow the size.
Setup screen: **Start planning in Codex** opens Codex in the livestream folder with the instruction typed (or **Copy instruction**).

### Export
**Export** (tab beside Summary, and the button at the bottom left): clips that are one piece from start to end can be exported **fast without re-encoding** (a stream copy: seconds per clip, original quality, but it can only start on a keyframe, so it starts earlier than set by up to the keyframe interval, 1.9 s on the test file; the end is exact). Clips with a cut in the middle or joined parts are always re-encoded. **Cancel export** kills a running export and deletes the half-written video. Output: videos and SRT in the folder you chose, title cards in `Title cards`, Premiere XML in `XML`. `clip.py export ... --copy '["clip name"]'` does the same from the terminal. There are no clip types any more (long / short / ai_short): the video's orientation decides.

### Videos tracker and output folder
- **Videos** (top left, next to ＋ New project) has two parts and a **↻ Refresh** button at the top (looks at the folders again). **Upper part, Livestreams:** every livestream folder under `D:\MY WORK\Acuna Jonathan\Livestreams` (also `Done`) and its status: *Not started*, *Set up*, *Plan ready*, *Cut, not exported*, *Partly exported*, *Exported*, *Done*. A stream is tracked by its **folder location**, not its name, so two streams called "TikTok Live" stay separate. **Done** (button on the row, asks first) moves the stream's videos and subtitle files (.srt/.vtt) into a new `Done` folder inside that stream folder; a project there keeps working (its saved paths are updated); nothing is overwritten and a failed move is undone. **Start project** makes a project from a not-started folder. **Output folder** opens where its videos went. **Lower part, Clips and Shorts:** the date folders inside `Youtube Clips` and `TikTok Shorts` with the number of videos; **Mark uploaded** / **Not uploaded** (a `.uploaded` file is kept inside that folder). The project picker shows the status in front of each name (✓ done, ● exported, ◐ partly, ○ not yet) and the folder location.
- **Exports go to** `D:\MY WORK\Acuna Jonathan\TikTok Shorts\<date folder>` when the stream folder's name has "TikTok" in it, or `D:\MY WORK\Acuna Jonathan\Youtube Clips\<date folder>` when it has "YouTube" (the folder's own name is checked first, then the date folder above it; if neither or both, a vertical video goes to TikTok Shorts, else Youtube Clips). The subfolder is named like the date folder (`Livestreams\Oct 30\TikTok Live 1` → `TikTok Shorts\Oct 30`). Two streams from the same date and platform share that folder. Not the original folder any more (the terminal `export` uses the same default; `--dest` still overrides).
- The Export screen shows the folder in a framed box with a big **📁 Change output folder…** button; if the chosen folder is inside the original livestream folder it turns red with a warning.
- Tests: `CLIP_OUTPUT_YT`, `CLIP_OUTPUT_TT` and `CLIP_LIVESTREAMS` change those root folders.

### Moved or renamed footage
If you move a livestream folder, its project shows "(folder moved)" in the project picker and opens a **Choose the new location** screen. Choose the livestream folder in its new place: if it still has its `Clips` folder the project is reconnected (clips, edits, notes, export history; the saved paths are corrected), otherwise a new project is started there. Nothing is copied or deleted. The tool opens the newest project that is not missing.

### Start from one video file (audio for transcribing)
**＋ From a video file** (next to ＋ New project): choose the livestream video; its audio is saved beside it as `<name>.mp3` (mono, 64 kbps, small enough to upload to a transcription site) and an **Open the folder** button shows it. An mp3 already there is kept, never overwritten. No project is made yet: transcribe the mp3, give the transcript to ChatGPT, then put the video, the .srt and the .mp3 in one folder, use **＋ New project**, and **Replan from a timestamp file…** with ChatGPT's file.

### ChatGPT writes the plan.json directly (ChatGPT planning)
On the setup screen and in the Plan tab: **Copy ChatGPT instruction** copies the editing rules, a JSON example and, for Shorts, the B-roll catalog. Paste it into ChatGPT and attach the stream's **SRT file**. Then **Paste ChatGPT's plan.json…** opens a box: paste the whole answer (a ``` fence around it is fine; times may be seconds or m:ss). It is checked before anything is saved: valid JSON, every clip has usable segments (end after start), and for Shorts every clip has a distinct title within the plan. If something is wrong you get a plain message and nothing is saved; if it is fine it becomes `plan.json` (an older one goes to `backups`). The **Shorts titles come from the plan**: they name the clip, the video file and the title card. Next: **Check with Codex** (in a project that already has clips: Plan tab, **Use the new plan.json** first).

**Plan file next to the video.** If a plan leaves every `title` blank or omits it, the tool uses Long Clips. A Shorts plan needs a distinct `title` for every Short. If one valid JSON plan is next to the video, the tool picks it up. If several plans are valid, choose one by filename and type on the setup screen. The tool saves the chosen plan as `plan.json` and starts cutting if there are no warnings.

**B-roll from ChatGPT for Shorts.** The copied instruction lists the current B-Roll files. To add footage, click **Edit B-roll catalog → Open B-roll folder**, copy your new files there and click **Refresh list**. Add a short description for each shot and click **Save descriptions**. The next **Copy ChatGPT instruction** includes your updates. ChatGPT adds a `broll` array beside `segments` on each Short. Use the exact filename and original livestream seconds. An optional SRT quote lets the tool check nearby audio for the start. Click a shot under **Look → B-roll** or on the timeline to adjust its own position and size. **Reset selected shot** centers it at 100% size. Use **Move to playhead** to adjust a planned shot's timing or click **Remove**. An empty array leaves the Short without suggested shots. Older plans that omit the array use transcript name matching. To add a video or image from any folder, place the playhead and click **+ B-roll** above the timeline or **+ Add footage** under **Look → B-roll**. The new shot starts at the playhead and ends any shot playing there. You can add the same file again and adjust each placement separately. The project links to the selected file in place. Drag the bar or its edges in the timeline to move or trim the shot. It snaps to the clip boundaries and plays across consecutive kept segments.

### Convert ChatGPT's file (Codex conversion)
Setup screen: **Convert ChatGPT's file…** asks for the file the other AI gave you (where to cut, what to keep), then asks **which clips Codex should fix** (names or numbers, separated by commas; `all` for every clip; empty = convert only). It opens Codex (through the Hiddify launcher) with the instruction typed. Claude is **not the director**: it never adds, drops, merges or replaces a clip. It reads only the plan.json format and the few transcript lines around each cut (not the whole transcript), writes `plan.json` with the exact start and end phrases, and polishes only the clips you picked (a meaningful start, a finished end, a missing setup sentence), listing what it changed under needs your call. Every other clip is copied as in the file. This keeps the token cost low. The old "Claude chooses alone" button (**Start planning in Codex**) is unchanged.

### Replan and Recut
- **Recut from plan** (Notes, why, split → **↻ Recut from plan**): drops your edits on the selected clip (nudges, cut-outs, added parts) and finds its cut points again from `plan.json`, in the background. Other clips are untouched. **Undo** brings the edits back. A clip made by hand (new clip, split) is not in the plan and cannot be recut.
- **Use the new plan.json** (Plan tab, beside Replan): for a plan.json written by Codex from another AI's picks. The Plan tab shows a dot and a warning when plan.json is newer than your clips; check it there, then click the button: the project and old plan are backed up, the clips are cleared, plan.json stays, and **Check with Codex** is next.
- **Replan** (Plan tab → **↻ Replan**): back to "let Codex choose the clips". The current plan and project (clips, edits, notes) are first saved in `Clips\backups`; exports stay in History. `clip.py resolve ... --only "clip name"` does the single-clip recut from the terminal.

### Alerts
The setup screen warns (toast, beep, Windows notification if you click **Enable notifications**, and a mark in the window title) when: plan.json appears, plan.json is unreadable or empty (Codex probably stopped early), no plan.json 15 minutes after the brief (out of tokens or a lost connection), resolving fails, and when an export finishes or fails. The app cannot see inside Codex; it only sees what lands in the project folder.

### Learning (Step 4)
**Learn** (button in the clip list): recounts `editorial/decisions.jsonl` and proposes preferences (e.g. "end long clips about 4 s later", or a rule from a reason chip you used 3+ times), with the evidence and your notes. **Approve** (text editable) snapshots `preferences.json` to `editorial/history/vNNN` and adds an active preference; **Restore** brings any version back (the current state is kept as a new version first). Principles (Layer 1) are never touched. Tests can set `CLIP_EDITORIAL=<copy of editorial>`.

### Waveform, word transcript, cutting by text
- Waveform under the timeline follows the timeline zoom; **Playhead** zooms to 20 s around the playhead for exact cuts (use ←/→ for frames).
- `prepare` also starts `clip.py transcribe` in the background (cached distil-large-v3 in English, with GPU inference and CPU fallback): `.cache\words.json`, word-level times from the audio. When it exists the right pane shows these words: click = jump, Shift+click = select a range, then **✂ Cut out**, **＋ Add as segment**, **⏵ Start here**, **⏹ End here**; each segment also gets **⚡ word** buttons that snap an edge to the nearest spoken word. Without it the pane falls back to the subtitle file (word times estimated).

## Decisions and memory
`python clip.py decide "<folder>" "<clip>" approve|reject|include|exclude|rename [--reason R] [--scope always|this_stream|exception] [--value NAME]`
Each decision is saved in the project and appended to `editorial/decisions.jsonl` (the editorial memory).

## Editorial layers
- `editorial/principles.md`: Layer 1, permanent, edited only by hand.
- `editorial/preferences.json`: Layer 2, changed only by an approved proposal in the Learn tab.
- `<folder>\Clips\project.json`: Layer 3, this livestream's decisions and export history.

## Not built yet
Nothing from the original plan: project list, history (Step 3) and learning (Step 4) are built.
Old scripts and the previous skill are in `legacy\`; test plans in `fixtures\`.

### No repeated Short titles
Each Short needs a distinct title in its plan because the title also names the exported file. Titles from previous projects can be reused.

## Automatic context review and repair

Resolve uses the signed-in Codex CLI to read the full assembled transcript for each clip, with up to 40 neighboring source words on each side of each segment. This sends transcript text to the configured OpenAI service. The CLI must be available on PATH. Word alignment still runs against the local recording. A clip can receive up to two boundary repairs. Each repair is re-aligned and the entire revised transcript is checked again.

Resolve existing plans again to populate the review results. Export checks the effective cuts against the reviewed version. An edited or unresolved clip stays in the project for review. Inspect Cut sheet.md and export-review.json for reasons. To release a manually checked clip, use Approve after the last trim. For a fresh isolated batch, run:

    python auto_clip.py "stream folder" "plan.json" "new job folder"

Review failures (including an unavailable Codex CLI) keep the affected clips out of unattended exports.

## ChatGPT fallback

After importing the original plan, choose **Export ChatGPT review packet** in Setup or Plan.
Paste review-prompt.txt into a fresh ChatGPT chat and attach review-packet.json. The packet
contains each assembled clip and surrounding original words. The send folder also contains
the source SRT and per-clip playback SRTs with approximate timing for reference. For a clip
with an unlocated anchor, refer to the original SRT.

Save the reply as fixes.json and choose **Import ChatGPT fixes**. The fallback uses the
original plan and recording, independently of manual timeline edits. It verifies source
word ranges, aligns each opening and ending against recording audio, and checks overlap
and elapsed time. No Codex call is made in this path. A mismatched packet is rejected.
Missing decisions and unverifiable clips appear in **Review unresolved clips**. The final
plan.json includes verified clips only; needs-review.json explains every held clip.
**Export verified clips** renders from the saved verified cuts directly into a new renders
folder. The input plan and prior review runs are preserved.

CLI equivalents are `python chatgpt_review.py packet "stream folder"` and
`python chatgpt_review.py import "stream folder" --fixes fixes.json`. Both accept
`--out` for a project stored outside the default Clips folder.

### Spoken endings

Resolve and ChatGPT fix import now use the waveform at each proposed out-point. The
editor checks for a measured quiet interval and compares voiced pitch near the end
of the phrase with the speaker's pitch just before it. Rising pitch, a brief gap,
or uncertain pitch with a short pause can send the boundary back for repair or
review. Accepted boundaries retain a short quiet tail. Questions, background noise
and deliberate pauses can still need a listening check. Re-resolve existing plans
to run these checks on previously approved cuts.

## Video-only startup and captions

From **New project**, select a folder containing the recording. A supplied SRT is
used directly. If it is missing, a background preparation job transcribes locally
and creates both `<video stem>.srt` beside the source and `.cache/words.json` in the
project. The setup screen shows progress and the resulting SRT path. The default
local model is distil-large-v3; set `CLIP_WHISPER_MODEL` to your installed
faster-whisper model name or local model directory before starting run.bat if needed.

After cuts are resolved, open **Transcript → Add caption**. Select a transcript
word and choose **Edit selected word** to correct it wherever that timed word is
used in the project. Anchors and original transcript files are preserved.
Choose one word or short groups, a font (including imported TTF/OTF), horizontal
and vertical position, scale, Normal or Difference blend, and All caps.
**Make default for all clips** applies the settings to existing and future clips
in this project. Export burns the captions into the MP4 and writes a timed SRT.
Difference uses the underlying video colors to determine how the text appears.
The FFmpeg build must include the ass and blend filters.
