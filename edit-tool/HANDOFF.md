# Handoff: clip tool (read this first in a new chat)

## Edit Tool (added 2026-11-24, in this same folder)
A second page, `/editor`, for editing ONE video with layers (subtitles, text, PNG pictures; later B-roll, color, effects, motion). Roadmap and decisions are in `PRD.md` (read it). Phases 1-4 are done (moving text exports through Puppeteer, see PRD Phase 4b; no tabs, the Motion button opens the animation card) (subtitles, text, PNG, cut/trim, color, B-roll, settings, Effects tab with nesting). Phase 4a done: Motion tab with live GSAP preview and an editable animation library (vendor/gsap.min.js); effects preview live while playing. Phase 4b is done (moving text exports through Puppeteer, PRD Phase 4b). The toolbar update (one + Add, Effects groups, track mute, text-animation sound) is done too; see PRD. Run tests: `python -m pytest tests` and `node tests/smoke_editor.js <project dir> out.png 8766` (server on 8766; start it as a background shell, not Start-Process).
- Start: `run-editor.bat` (same server as `run.bat`, opens http://localhost:8770/editor). `server.py` only forwards `/editor` and `/api/ed/*` to `editor.py`. **editor.py changes need the server restarted; editor.html is read fresh on reload.**
- `editor.py` = engine (projects, whisper words, subtitle lines, ASS file, text-to-PNG, ffmpeg graph, export). `editor.html` = the page (one file, no build step). The preview and the export share code: text PNGs are the same file; subtitle lines come from the same `sub_events` list.
- Project data lives next to the video: `<video> (edit)\project.json` (+ `words.json`, `proxy.mp4`, `export\`). Settings (fonts folder, recent files): `%APPDATA%\clip-tool\editor.json`. Caches: `%APPDATA%\clip-tool\editor-cache`.
- Gotchas learned: ASS font size is line height, not em (`font_ratio` fixes it); video paths often contain an apostrophe, so the ASS file is copied to the cache and ffmpeg gets that path; variable fonts are hidden from the list (weight cannot be matched in preview and export).
- Tests: `python -m pytest tests/test_editor.py`; real-browser smoke: `node tests/smoke_editor.js "<project folder>" out.png [port]` (set `NODE_PATH` to the global npm modules; uses installed Chrome).
- Habits to keep (borrowed from the superpowers framework): write the test first for engine changes, verify with a real exported frame before saying done, small commits.

# Clip tool

## What this is
A local app that turns one of Jonathan's livestreams into clips for Thura (the editor). Python standard-library server + one HTML page, no build step, no API calls. Selection of clips is done by an AI (Claude Code or another model) that writes `plan.json`; everything else is local.
Folder: `D:\MY WORK\Acuna Jonathan\Tools\clip-tool` (git repo, no remote). `README.md` explains every feature; this file explains how to work on it.

## Run it
- `run.bat`: starts `server.py` on http://localhost:8770 (port 8765 is taken by the cut tool) and opens a Chrome app window. The page (`ui.html`) is read fresh on reload; **server.py / clip.py changes need run.bat restarted**.
- `demo.bat`: builds a demo project from `fixtures`. `claude-launch.bat`: checks the Hiddify proxy (127.0.0.1:12334), sets it, then starts Claude Code or PowerShell (used by the "Start planning in Claude Code" and "Open PowerShell here" buttons).

## The flow
New project (folder with the video and .srt) -> a plan.json is written into `<livestream folder>\Clips` (Claude Code with the `cut-jonathan-livestream` skill, or another AI using `selection-guide.md`) -> **Cut the clips** (resolve: exact cut points with Whisper + audio) -> review/edit -> **Export** (always from the ORIGINAL file; fast no-re-encode only for single-piece clips; videos in the chosen folder, title cards in `Title cards`, Premiere XML in `XML`).

## The workflow Thura prefers (tested 2026-11-02, he likes the result)
1. Give the transcript file (`Clips\for_claude.md` or the SRT) to ChatGPT Pro; it decides the clips and returns a **timestamp file** (where to cut, what to keep).
2. Give that timestamp file to Claude Code in the terminal; Claude **replans from it** into `plan.json` and fills in the parts that need polishing (start/end sentences, joins, titles).
3. In the app: Plan tab -> **Use the new plan.json** -> **Cut the clips** -> review -> Export.
Claude is the **director** (changed 2026-11-02 at his request): the timestamp file is a strong suggestion, not an order. Claude reads the original .srt (always in the video's folder), keeps picks that are good and meaningful, and changes/replaces/adds where they are weak, listing kept vs changed in needs_call. Prompt is in `server.py` `claude_prompt`; not yet tested on a real stream. The setup screen has the button for step 2: **Convert ChatGPT's file…** (cheap pass: Claude only converts and fixes the clips Thura picks, never decides clips; `claude_prompt(a, ts, fix)` in server.py) (opens Claude Code with the instruction and the file path typed).

## Files
- `clip.py` engine/CLI (new, prepare, resolve [--only], export [--copy --dest --threads --nvenc], transcribe, proxy, sheet). `server.py` JSON API + range video. `ui.html` the whole screen. `icons.py` + `icon-aliases.json` tool icons from `D:\MY WORK\Acuna Jonathan\Footages`. `titlecard.py` title card PNG (layout of the user's `title-short-template.html`). `learn.py` proposals from the decisions log.
- `editorial/principles.md` = Layer 1, only Thura edits it by hand. `editorial/preferences.json` = Layer 2, changed only by an approved proposal in the Learn tab (versions in `editorial/history`). `editorial/decisions.jsonl` = every decision Thura makes in the app (his real data).
- The skill: `C:\Users\TUF A15\.claude\skills\cut-jonathan-livestream\SKILL.md` (old versions in `legacy\`). The user's note: `D:\Obsidian\Theo_Win\Jonathan – Livestream Editing Workflow.md`.
- Per project (in its Clips folder): `project.json` (clips, decisions, history), `plan.json`, `for_claude.md` (brief), `.cache\` (audio, proxy, silence, words.json), `backups\`.

## Rules for working with Thura
- Thura is not a developer: explain in plain words, say what was and wasn't tested, keep replies short. Tokens are limited.
- **Never touch `principles.md` or `preferences.json`** (and never run Learn approvals) during tests. Tests: use `CLIP_EDITORIAL=<temp copy of editorial>`, create projects with `--out <scratch dir>`, never write into the real `Clips` folders, delete test rows you add to `decisions.jsonl`, remove test projects from `%APPDATA%\clip-tool\projects.json`.
- `git commit -a` sweeps up Thura's own changes to `decisions.jsonl` / `preferences.json` made by the running app. Prefer `git add <your files>`.
- Ask before anything that sends, installs, deletes or overwrites his data. He decides editorial rules, not you.
- Stop when he says stop; don't rebuild features he rejected (the title-card look he did not like was replaced by his template).

## State at the end of this chat
Everything in the README is built and committed (last commit: "＋ From a video file": `server.py` `extract_audio` / `reveal_audio`, `/api/extractaudio`, `/api/revealaudio`, `audioFromVideo()` in `ui.html`; it saves `<video>.mp3` beside the video, mono 64k, never overwrites, and shows an Open the folder button; no project is created at that step).
**Step 0 of Thura's workflow is now that button**: pick the stream file -> mp3 appears beside it -> he transcribes it and gives the transcript to ChatGPT Pro -> he brings back ChatGPT's timestamp file (he will give its path) -> continue from step 2 above (Replan from a timestamp file / Claude Code writes `plan.json`). He must first put video + .srt + .mp3 in one folder and click ＋ New project.
Tested: audio extraction on a scratch video (new, already-exists, missing file). NOT tested: the new button, file dialog and page in the real app (restart run.bat first), a real long stream. Also not verified: fast export on the TikTok HEVC files, Recut/Replan on real projects, the Windows folder/image pickers.
Later in the same chat (all uncommitted; `server.py`, `clip.py`, `ui.html` also hold edits from another chat, so review `git diff` before committing): moved-folder reconnect (`relink`), clip totals in minutes (`dur`), **＋ New clip** button, 3-minute-minimum length line in `claude_prompt`, **Videos tracker** (`/api/tracker`, `project_info`, `scan_streams`, `p["uploaded"]`) and default output `Youtube Clips\<date folder>` (`clip.default_dest`, used by `cmd_export` and `start_export`) with a framed, obvious output-folder box. Tested in a scratch copy (real export to the new folder, tracker states, uploaded mark, screens in the browser pane); not tested on the real Livestreams tree. Thura's original-folder mix-up is why exports no longer default to the Clips folder. Then (2026-11-04): the Videos tracker got two parts (Livestreams / Clips and Shorts), a Refresh button and a **Done** button (`done_stream`: moves video + .srt into `<stream folder>\Done`, updates the project paths), output folder by platform (`TikTok` in the folder name → `TikTok Shorts`, `YouTube` → `Youtube Clips`, `clip.default_dest`), and uploaded marks as a `.uploaded` file in each output date folder. Thura said "bat file" but meant a button (voice typing). Tested in a scratch tree (platform rules, Done incl. rollback and project update, markers, screens); not on the real folders.
UI v2 (2026-11-05, uncommitted): `ui.html` re-laid out (top bar `#top`, clips `#L`, preview `#C`, details `#D` with tabs Segments/Transcript, bottom timeline `#TLP`; all JS element ids unchanged, `drawL` now also fills `#tnav/#tmid/#tright`); backup of the old page: none in the repo, use `git diff`. Tested in a scratch project at 1600x900 (dark, light, Segments, Transcript, Export screen); not tested at small window sizes or on a real stream.
**2026-11-09 crash fix:** the tool closed ~30 s after opening because the global Pillow had been downgraded to 9.5.0 on 2026-11-07 (python 3.12 + Pillow 9.5.0 crashes the whole process in `ImageFont.getlength`, no traceback; found with `python -X faulthandler server.py 8765`). Fix: a private current Pillow in `clip-tool\.pylib` (installed with `python -m pip install --target .pylib --no-deps "pillow>=11"`, git-ignored) that `titlecard.py` puts first on `sys.path`; card rendering is also behind a lock. If the tool ever dies silently again, run it with `-X faulthandler`. Global Pillow was left alone (rembg, scikit-image, psd-tools want 10+; moviepy 1.0.3 wants <10).
Small README leftovers to fix if asked: `Clipsackups` typo (should be `Clips\backups`), "Not built yet" still lists learning (Step 4 is built), preferences line says "not built yet".
Idea Thura may want: create the project automatically when he picks the video (one step less). Other ideas not built: a Setup tab to reach the setup screen without clearing clips; model choice on the Start planning button; few-shot examples in the brief.

Also 2026-11-19: added **☑ Select all** / **☐ Unselect all** above the clip list in `ui.html` (`setAll(on)` → `/api/decide` actions `includeall` / `excludeall`, handled in `server.py decide()`). One click changes every clip, writes one decisions.jsonl row, and is one Undo/Redo step; the row shows "n ticks ticked". Tested: the server branch in memory (includeall, excludeall, undo, redo) and `node --check` on the page script; NOT tested in the browser or on a real stream. `server.py` changed, so restart run.bat.

Also 2026-11-20: added **blur squares** (new **Blur** tab in Details, both modes) to hide private details. Data: `decisions[c]["blurs"] = [{x, y, w, h, s}]` (fractions of the frame, x/y = top left, s = strength 1-100), saved wholesale by the `/api/decide` action `blurs` (`server.py decide()`, values clamped). Export: `clip.blur_graph()` adds `split`/`crop`/`gblur`/`overlay` to the ffmpeg graph right after the concat and before the title card / landscape scale; sigma = s/100 * 4% of the frame height, the preview (`layBlur()` in `ui.html`, CSS `backdrop-filter`) uses the same rule. Blurs are part of `clip_key` and make `copy_ok` false (always re-encoded). Also 2026-11-20: export screen now has **GPU ticked by default** (NVENC `h264_nvenc`, RTX 3050 confirmed working; the option already existed and was off). The saved export choices moved to localStorage key `clipExport2` so old "GPU off" settings don't override it. Only the encode runs on the GPU; blur (gblur/geq), scaling and title overlay still run on the CPU. UI only; not clicked in the browser.

Also 2026-11-20: Blur tab button **Make default for all blurs** (`/api/decide` action `blurdefault`, index of a box): that box's x/y/w/h/s/f go to `p["blur_default"]`, every existing box takes them (keeps its t0/t1), and new boxes start with them (`addBlur()` reads `D.p.blur_default`). Like the title default, Undo reverts the boxes but not `blur_default` itself. Tested in memory; not in the browser. Restart run.bat.

Also 2026-11-20: new transport button **▶ Around cuts** (`playJoins()` in `ui.html`, MODE "joins"): plays only the 3 s before and after every cut of the clip using the same `PLAY` range list as "Selected parts" (tails and heads merge if they overlap; one-piece clips just show a message). UI only, no server change; not tried in the browser.

Also 2026-11-20: Title tab has a second button **Generate with OpenCode**: `/api/gentitle` takes `engine` ("claude" default, or "opencode" = `opencode run -m mixroute/claude-haiku-5-5`, prompt on stdin, no proxy). Same prompt and parsing; tested the opencode command from the shell, button not clicked in the browser. Restart run.bat.

SAFETY FIX 2026-11-20: a blur box now covers every segment its t0/t1 overlaps (>0.1 s) in full, plus 0.08 s (2 frames) margin each side, in both the export (`blur_graph`) and the preview (`blurVis`). Before, the 2-decimal rounding of t1 or a later trim could leave the last frame of a segment unblurred. The margin can blur a frame of the neighbouring part. Tested on a scratch video (short t1: all frames of the segment blurred, frame after the margin clear).

Update 2026-11-20 (later): each box now belongs to one segment (`t0`/`t1` = that segment's source seconds, set when added at the playhead) and only shows/blurs while it plays (export uses `enable=between(t,..)` mapped through `eff_segs`; boxes without t0/t1 = whole clip); new `f` feather 0-100 (alpha mask via `geq` in export, CSS mask in preview). If a segment is later extended, the box keeps its original time range. Tested the export on a scratch video; browser not tested.  Not in the Premiere XML (burned into the MP4 only). Tested: real ffmpeg run on a scratch video (boxes changed, rest of frame untouched), the server action with undo/redo and clamping, `node --check` on the page script; NOT tested in the browser or on a real stream. `server.py` and `clip.py` changed, so restart run.bat.

## Titles (added 2026-11-02)
clip.py used_titles / title_clashes feed for_claude.md, the Claude prompt (server.py claude_prompt) and a red warning in the setup screen, so Claude never reuses a Short title from another project. Syntax-checked and run on the real projects (read-only); not tested with a live Claude run.


## Sound, silence, background removal
- Video panel: Sound (Clean the noise = afftdn, Volume dB; applied on export only), Cut out the silent parts (/api/ed/silence, undoable), Duplicate as layer, Remove background (D:\Tools\removebg, ~5 fps, background job /api/ed/rmbg + rmbgstatus, result is an alpha .webm broll layer above the original).


## Text scenes (AE to GSAP exports)
- Motion library kind `scene` = a whole `.js` export with an `initMotion` function (words are `const <name>_text_content = "..."`). Upload it under Motion library > Text scenes.
- A scene layer is a `motion` layer with `words: [...]`. `vendor/scene-core.js` runs it for both the preview and `render_motion.js` (export). `vendor/CustomEase.min.js` is the GSAP plugin these exports need. Canvas is 2160x3840 fitted to the frame; plays at its own speed.
- Fonts: every file in the Fonts folder is also registered under its file name without extension (e.g. `Poppins-Bold`), so a scene finds its fonts by name. Missing fonts fall back to a default font.

## Timeline rows, hide, volume
- Layers have a `row` (several non-overlapping layers share a row; drag a bar up/down to change rows, an occupied overlapping row is swapped; broll `track` follows row order). `off` hides a layer (preview + export). B-roll `vol` (0-3) in export; preview caps at 100%. Mouse wheel over the video scales the selected layer. Main volume up to +30 dB.

## Edit subtitle words and grouped scene text
- Subtitles panel has a 'Delete part of the subtitles' section: delete the word at the red line, search lines, delete a whole line with X, and undo the last delete. POST /api/ed/words writes words.json; the source video sound is untouched.
- A text scene bar shows all its words grouped as 'word / word / ...'. Clicking a word opens and selects that word's box in the side panel.

