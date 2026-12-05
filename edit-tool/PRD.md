# PRD: Edit Tool v2 (built on the Clip Tool)

Written 2026-11-24. Source brief: `D:\Obsidian\Theo_Win\Edit Tool.md`.

## 0. In plain words

- You already have a tool that transcribes a stream, cuts it by text, blurs private parts, adds title cards and exports with the GPU.
- We keep all of that. We do **not** start over.
- We add a layered timeline on top: text, PNG overlays, subtitles, B-Roll, color, effects and animated text.
- We do it in small steps. Each step is something you can use the same day it is done.
- Rule for every step: the **preview in the browser and the exported video must look the same**.

## 1. What exists today (reuse, don't rebuild)

| Piece | Where | Reuse for |
|---|---|---|
| Word-level transcript (`words.json`, `.srt`) | `clip.py` `cmd_transcribe` | Subtitles. Nothing to re-transcribe. |
| Timeline, waveform, zoom, scroll | `ui.html` (`drawL`, `tlWheel`, `zoomTo`) | The always-visible timeline |
| Cut / undo / redo / decisions log | `clip.py`, `project.json` | Trim, uncut |
| Blur boxes (ffmpeg graph) | `clip.py` `blur_graph` | First "Effect" (moves to the Effect tab) |
| Title card PNG burned in | `titlecard.py` + export | Proof that "PNG overlay on top" already works |
| ffmpeg export, NVENC, copy-without-reencode, cache key per clip | `clip.py` `cmd_export`, `clip_key` | The main export path |
| Premiere XML | `clip.py` `build_xml` | Keep as is |
| Python server + one `ui.html`, no build step | `server.py` | Keep. No new framework. |

New layers go into the same `project.json` as a list called `layers`. One list, every tab reads it.

## 2. Recommendations (the questions you asked)

### 2.1 Export: ffmpeg or frame-by-frame browser render?
**Both, each for what it is good at (hybrid).**
- **ffmpeg** does the main job: cuts, color, B-Roll, PNG overlays, subtitles, vignette, blur, chromatic aberration. It is fast, uses your RTX 3050, and your tool already does it.
- **Browser frame render** is used **only** for animated text and motion graphics. The browser draws the animation frame by frame (GSAP is told "go to second 2.40", takes a picture, then 2.43, and so on) onto a see-through background. ffmpeg then lays that short see-through clip on top.
- Why not browser-only: a 1-hour stream would take far too long and the 4 GB GPU would struggle.
- Only the seconds that have an animation get rendered, and the result is cached (same idea as your `clip_key`). Unchanged animation = no re-render.
- Tools: Puppeteer is already installed globally. HyperFrames (installed skill, Apache-2.0) does the same "seek and render" idea; check in Phase 4 whether it is simpler than our own small script. Decide with a 10-minute test, not now.

### 2.2 Motion format: Lottie, GSAP, or AE-to-CSS?
**Main format: GSAP (JavaScript).** Reasons:
- Text stays real text. Font, color and wording are editable with plain inputs.
- Each animation is a small file (a function + a few settings). Easy to add / edit / remove / upload / hand-type in a library.
- Seekable (jump to any time), so frame rendering is exact. This is what the browser render needs.
- Claude can write and fix GSAP code well, and the official `gsap-skills` repo teaches it the correct way.
- Same animation file plays in the preview and in the export.

**Lottie** = good only for imported After Effects shapes/icons that you do not need to edit. Text inside Lottie is hard to edit (fonts become shapes). Phase 5 option: "import .json Lottie as a motion graphic, no text editing".

**AE2CSS:** I could not find a reliable, maintained project by that name (web search was blocked, GitHub search found only tiny unmaintained repos). **Do not depend on it.**

**How to get your After Effects animations into code (best-first):**
1. Screen-record or export the AE animation as video → Claude rebuilds it in GSAP, checks it frame by frame against the original (installed skills: `reanimate`, `motion-reverse-engineer` do exactly this). Text stays editable. This is the recommended path.
2. Export from AE with Bodymovin → Lottie JSON → play with `lottie-web` (MIT). Quick, but text and colors are only lightly editable.
3. Rebuild by hand from the AE project's numbers (position/scale/ease). Slow; only for key presets.

### 2.3 Subtitles
- **Quick win: ASS subtitles burned by ffmpeg** from `words.json`. Supports style (font, size, color, outline, box), position, fade, pop, and word-by-word highlight. A style preset = one small JSON.
- **Later:** fancy animated captions become GSAP motion layers (Phase 4+).
- Preview in the browser uses the same style values (HTML text), so what you see is what you get.

### 2.4 Effects tab (adjustment-layer look)
All doable in ffmpeg, no extra tool:
- Vignette → `vignette` filter.
- Edge chromatic aberration → `chromashift` blended through an edge mask (a soft radial PNG made once with Pillow).
- Edge blur → `gblur` blended through the same edge mask.
- Edge distortion → `lenscorrection` or `remap` through the mask.
- Each effect = a row with a checkbox, a strength slider and a time range on the timeline (like an adjustment layer).
- Browser preview: CSS/canvas approximation first (good enough to place it). Export is the truth. Show a "Preview exact" button that renders 3 seconds with the real filter.

### 2.5 Timeline and nesting
- Layers have an owner: `edit`, `motion`, `effect`, plus the always-on `main` footage, `subtitle` and `broll`.
- When you are in the Motion tab, Edit layers are drawn as one thin collapsed bar ("Edit – 6 items", locked). Same the other way round. To change one, open its tab. This is just a "hidden/locked" flag on the lane, not new tech.
- Don't pick a heavy timeline library (React-based ones would force a build step). Extend the existing timeline in `ui.html`.

### 2.6 Tab names and workflow (suggested changes)
- Keep three tabs, rename for clarity: **Edit** (trim, color, B-Roll), **Motion** (text animation + motion graphics), **Effects**.
- Move today's **Blur** into **Effects**. Move **Title** into **Motion** as the first "motion graphic".
- Keep **Subtitles** as a track on the timeline with its own small panel that opens when you click the track. It touches both text and timing, so it fits no single tab.
- B-Roll: the **+** button sits at the start of each new track. The B-Roll folder path is set once in Settings. Clip audio is muted automatically (`-an` on that input), with a small "unmute" switch per clip.
- Libraries (text animations, motion graphics) live in a **Library drawer** inside the Motion tab: list, preview on hover, Add / Edit (code box) / Remove / Upload file. Stored as plain files in a `library\` folder so they are easy to back up and share.

## 3. How we use the frameworks you listed

I read each repo's description only. I did not read their internals. Installing is **not** done; see section 7.

| Framework | What it is | Use it for | Install? |
|---|---|---|---|
| gsap-skills (greensock) | Official rules that teach AI the right GSAP | Motion tab. Directly needed. | **Yes**, small. Check first: `gsap-core` and `gsap-timeline` skills are already installed here and may be enough. |
| superpowers (obra) | A build method: plan first, tests first, verify before "done" | The working method for every phase | Maybe. We can copy its habits into `HANDOFF.md` rules instead of installing. |
| get-shit-done (gsd-build) | Spec-driven planning in phases | Matches our phase roadmap | Not needed. This PRD already is the phase plan. |
| metaswarm (dsifry) | Many agents + enforced quality gates | The **QA gate and security gate** at the end of a phase | Later only (Phase 6), and only if the manual checklist feels weak. Too heavy for the start. |
| claude-agents-library | A pile of ready agent prompts | Borrow a reviewer / security-checker prompt | Copy 1–2 prompts, no install. |
| gsap | The animation engine | Motion tab | Add one `<script>` file (vendored, no build step). |

Reason for being picky: you asked for a quick win and your tokens are limited. Five overlapping frameworks cost more to read than they save.

## 4. Roadmap

Each phase ends with a checklist ("done when") and a test level from section 5.

### Phase 1 – Quick win: Subtitles + Text + PNG overlay (DONE 2026-11-24)
**What was built (differs a little from the plan, on purpose):** the layered editor is its own page, `/editor` (start it with `run-editor.bat`), with its own engine `editor.py` and page `editor.html`. It opens ONE video and keeps its project in a folder next to the video, called `<video name> (edit)` (`project.json`, `words.json`, `proxy.mp4`, `export\`). The livestream clip tool (`ui.html`, `clip.py`) is untouched, so it cannot break. Layers live in that project's `layers` list (not per clip), because here there is one video, not many clips. Later phases can merge the two.
- Timeline lanes: Subtitles (orange), Text (green), PNG picture (purple). Drag a bar to move it, drag its ends to change start/end, click the ruler to jump, zoom slider.
- **Subtitles:** "Read the speech" makes the words (faster-whisper, local). 4 looks from the reference GIFs (Build-up, Italic, Chunky, Pop highlight), then font, size, words per line, colors, outline, shadow, box. Burned in on export via ASS.
- **Text overlay:** words, font (from `D:\Claude\Video-Editor\Fonts`), size, color, outline, shadow, box, align; drag to place.
- **PNG picture:** pick a file, drag, set width and start/end.
- **Exact frame** button renders the real export frame at the playhead. The page preview is an approximation for subtitles; text and pictures in the preview are the very same PNG the export uses.
- Tests: `tests/test_editor.py` (pytest, 10 tests), `tests/smoke_editor.js` (real Chrome), plus a real export checked frame by frame.
- Not in Phase 1: cutting the video (the whole video is exported), animated subtitles (Phase 4), Motion/Effects tabs (shown greyed out).

Original plan for reference:
- Add the `layers` list to `project.json` (no change to existing data).
- Timeline gets overlay lanes (Text, Image, Subtitle).
- **Subtitles:** one click builds them from `words.json`; 3 style presets; on/off; burned in on export via ASS.
- **Text overlay:** type text, pick font + color + size, drag to place, set start/end.
- **PNG overlay:** pick a PNG, drag, scale, set start/end.
- Export uses the existing ffmpeg path (adds `overlay` and `ass` filters).
- Done when: a real clip exports with subtitles, one text and one PNG in the right place and time, and the preview matches the export.
- Tests: pytest (ASS builder, layer → ffmpeg graph), smoke test, functional test.

### Phase 2 – Edit tab: B-Roll + Color
- Settings: B-Roll folder. Pick a clip, press **+**, it lands on a new track at the playhead.
- B-Roll audio auto-muted.
- Color: exposure, contrast, saturation, temperature sliders (ffmpeg `eq` / `colorbalance`), preview with CSS filters.
- Trim buttons surfaced in this tab (cut at playhead, delete selected, uncut): already exist, just regroup.
- Tests: pytest, functional (mocked folder), integration with real footage.
- **Phase 2 follow-ups (done):** Uncut = join two touching pieces at the nearest cut; Undelete = bring back a striped gap; Undo/Redo (snapshot history, 150 deep); remappable keys (Keys button, saved in the browser; defaults C cut, D delete, ↑/↓ jump between cuts, Ctrl+Z/Y); Ctrl+wheel zoom and +/− buttons around the playhead; no text selecting while scrubbing; B-Roll picker grouped by subfolder with filter chips.

### Phase 3 – Effects tab + nesting
- Vignette, edge blur, edge chromatic aberration, edge distortion, with checkboxes and strengths. Blur moves here.
- Collapse/lock of other tabs' layers on the timeline (nesting).
- Tests: functional + integration; compare an exported frame to a saved reference image.
- As built: effects are layers `{type:"fx", kind: vignette|blur|chroma|distort, strength, size, t0, t1, off}` on their own pink lane, added from the "+ Effect" list (whole video by default). `TAB` is "edit" or "fx"; the other tab's rows collapse to one locked striped row, and cut/delete keys are blocked on the Effects tab. Export: effects run after color, above B-roll, under text/PNG/subtitles (see `fx_filters`/`build_cmd`); partial ranges use split + overlay with `enable`. Preview is an approximation (CSS gradient for vignette, backdrop blur for blur; none for color fringe/distortion, use Exact frame). Added after: nothing is locked between tabs any more (every row shows on both tabs). Six timed effects (flash, lens blur, film burn, shake, smooth zoom in/out; `TIMED_FX`, `fx_timed` in editor.py) are movable bars; when added they start at the selected B-roll or the video piece under the red line, and a "Move to the start of the clip" button snaps them. Film burn is generated in code (ffmpeg `gradients` + screen blend), no footage needed. Visual tests: `tests/ref/*.png` are saved reference frames (delete one to regenerate after checking by eye).

### Phase 4 – Motion tab: GSAP text animations
- DONE (Phase 4b): moving text exports. Decision: Puppeteer (already installed, transparent PNG screenshots, one Chrome launch per export). HyperFrames is not installed, so it was not needed. render_motion.js renders each motion layer once at the video's size into the editor-cache folder (m<hash>\0001.png..), cropped to the text's moving area; meta.json holds the crop offset. Cache key = look + animation code + size + fps, not position. build_cmd plays the frames as an image-sequence input (starts where the layer starts, last frame stays). vendor/motion-core.js builds the text and is shared by preview and render so they match. Tabs are gone: the Motion button opens a card of looping previews.
- DONE (toolbar update): one **+ Add** button (text, PNG, B-roll, sound) replaces the five asset buttons. Transitions and effects live in the Effects column in three groups (Transitions, Zooms, Effects), with a **?** button that explains each group; **Motion text…** adds an animation from the library. Each timeline track has an **M** (mute) button: B-roll and transition sound now plays in the preview and the export (B-roll is no longer muted automatically; the preview copy keeps its sound too), a text animation can have its own attached sound (`sfx`, `sfx_vol`, `sfx_at`, `sfx_len`, mixed in the export like a transition's). Mute flags: `layer.mute`, and `project.mute_video` for the main video. The bar now holds Play, time, a short key hint and Zoom; "Result" text is gone.
- DONE so far (Phase 4a): the Motion tab exists with a live GSAP preview, 6 starter animations, and an Animation library (add / edit code / copy / remove / upload) saved in %APPDATA%\clip-tool\motion-library.json. The export shows the finished text only; moving text export is still to do.
- 5–8 premade text animations (pop, rise-and-blur, typewriter, slide, etc.).
- Text, font, color editable. Frame render with see-through background, cached.
- Animated subtitle styles become motion layers.
- Decide Puppeteer vs HyperFrames render here (10-minute test).
- Tests: seek test (same time = same pixels), integration export.

### Phase 5 – Libraries + motion graphics
- Library drawer: add / edit / remove / view / upload for text animations and for motion graphics (same system, two folders).
- Motion graphics with editable text and color fields (a small "variables" list per graphic).
- Optional Lottie import. AE → code workflow from section 2.2 for your own presets.
- Tests: functional with mocked files, security checks on uploaded code (see below).

### Phase 6 – Hardening
- QA gate: error messages, slow-export check, project-file backup, bad-input handling.
- Security gate: uploaded animation code runs in a sandboxed iframe, file paths cannot escape the project / library folders, server stays on `localhost` only.
- Optional metaswarm-style reviewer pass.

## 5. Testing ladder (light → heavy)

| Level | Tool | Runs when | What it checks |
|---|---|---|---|
| 1 Quick UI poke | Playwright CRX (Chrome extension) | While you build | Click buttons / forms by hand and record them as tests |
| 2 Code tests | Pytest (already installed, 9.2) | Every change | ASS builder, ffmpeg graph builder, layer math, cache keys |
| 3 Smoke | Playwright | Every change | Page loads, no JS errors, timeline + tabs visible |
| 4 Functional | Playwright + fake data | End of each phase | Add text/PNG/B-Roll, switch tabs, nesting works |
| 5 Integration | Playwright + real tools | End of each phase | Real transcript, real ffmpeg export, exported frame looks right |
| 6 QA gate | Checklist (or reviewer agent) | Phase 6 | Code quality, errors, project-file safety, speed |
| 7 Security gate | Checklist (or reviewer agent) | Phase 6 | Input checks, uploaded code sandbox, local-only server |

Each phase says which levels it must pass before "done".

## 6. Risks (and the answer)

- **Preview ≠ export** (biggest risk). Answer: one shared set of numbers for both, plus the "Preview exact" button.
- **`ui.html` is already 146 KB.** More features may make it hard to maintain. Answer: from Phase 1 put new code into separate `.js` files served by the same server (still no build step).
- **ffmpeg graph gets long** with many layers. Answer: build the graph from the `layers` list in one function with tests; render motion layers to short clips first.
- **Uncommitted edits in `server.py`, `clip.py`, `ui.html`.** Answer: work on a branch; add files one by one; never touch `editorial\principles.md` or `preferences.json`.
- **Windows long exports + 4 GB GPU.** Answer: NVENC for the final encode, browser rendering only for short motion pieces.
- **Facts I could not check:** web search was blocked. Library versions and a few repo details came from the GitHub API only. Re-check before relying on a specific plugin.

## 7. What I need from you

1. B-Roll folder path (the one with the collected footage).
2. One real short stream or clip (any length) to use as the test video, plus its project folder if it already has a transcript.
3. 2–3 subtitle looks you like (a screenshot of another creator's captions is fine).
4. Fonts you want available (or "use Google Fonts that are free").
5. A yes/no to: **extend the existing `edit-tool` folder** (my recommendation) vs a new separate folder.
6. A yes/no to installing `gsap-skills` only (it is a set of instruction files for the AI, nothing runs on your computer). I'd skip the other four for now.
7. Any tab names you prefer. Edit / Motion / Effects is the default.

