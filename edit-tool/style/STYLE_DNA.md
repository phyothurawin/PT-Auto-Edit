# Thura's editing style: measured from 6 finished reels

Written 2026-11-27 from the rendered exports only (no project files). Everything below was measured or seen frame by frame; where a number is an estimate, it says so. Evidence images are in `style\evidence\`.

| # | File (`D:\Premiere Pro Export\`) | Length | Size | Family |
|---|---|---|---|---|
| E1 | `1.mp4` | 38.8 s | 720x1280 | Founder story |
| E2 | `I Told My Team We Might Have to Shut the Company Down.mp4` | 91.8 s | 720x1280 | Founder story |
| E3 | `Reel 1 - 3 Things I Wish I Knew Before Starting My First Company.mp4` | 55.2 s | 1080x1920 | Founder story (editorial) |
| E4 | `5 Claude Settings High Edit.mp4` | 56.3 s | 1080x1920 | Tech explainer (split screen) |
| E5 | `Reel 016 --Why Most People Quit Claude Code.mp4` | 93.5 s | 1080x1920 | Tech explainer (cinematic) |
| E6 | `Reel 001 — Your terminal is the control room_2.mp4` | 54.7 s | 2160x3840 | Tech explainer (designed UI) |

## 1. Two families, one editor

- **Founder story** (E1-E3): real business owner on a couch or chair, phone camera. Emotional story arc. Stock B-roll that is literal and cinematic. Dark or black-and-white dramatic scenes for the low points. Full-screen word cards for list points ("First / Second / Third", "HOWEVER", "GUESS WHAT").
- **Tech explainer** (E4-E6): creator holding a mic, tutorial content. Brand palette of the product (Claude terracotta `#D97757`-ish, cream, near-black). Recreated UI: terminals, chat boxes, folders, app icons, typing prompts. Split screen (E4) or full-screen designed scenes (E6).
- The same editor DNA runs through both: word-timed captions, kinetic title hook in the first 2 s, a visual change every 1-2 s, mixed type (heavy sans + something contrasting), sound on almost every visual event.

## 2. Structure and pacing

- **Hook (0-2.5 s), always designed.** Never a plain talking head with captions.
  - E1: words build up one by one ("one of the / Hardest / Lesson / I learned as a Founder"), first over the speaker, then the background switches to a B-roll still at 1.5 s.
  - E2: black-and-white photo collage (running man, newspaper "THE END IS NEAR" in an armchair) with red heavy words.
  - E3: fast montage of the speaker's own archive photos over the years (cut every 0.2-0.3 s, zoom blur), then a team photo, "first COMPANY" in orange.
  - E4: app icon clicked by a cursor, burst lines, "BIG mistake" card in the brand colour.
  - E5: title over the speaker at the top ("I almost / Deleted / Claude Code"), then UI with "20 min".
  - E6: speaker composited inside a macOS window over a scenic background, serif headline behind his head.
- **Talking head share** (estimated from frame sheets): about 55-60 % of runtime in E1-E3; the rest is B-roll, cards and graphics. E4 has a graphic on screen 100 % of the time (split screen).
- **Cuts**: 19 cuts in E1 (39 s), 50 in E2 (92 s), 33 in E3 (55 s); plus text cards and B-roll changes. A new visual every 1-2 s on average, faster (0.17-0.3 s) in photo montages.
- **List structure gets a full-screen card**: E1 "Then" / "First" / "Second" / "Thir…" (italic serif on white, or bold sans), E2 "FIRST / NOT TO GIVE UP TOO EARLY" (white gradient card), "SECOND / BUILD A TEAM…" (black card, lines added as spoken), E3 "First" on a CRT screen, "Second" on a TV, "Third" on a monitor.
- **Ending**: a final statement card or call to action ("OR SHUT THE DOORS" over a pattern of repeated text, "Learn from it" on black after a blur-out, "Before your first Claude Code Session" with a "Save This" pill, "Your first AI agent starts here").

## 3. Camera motion

- **Ease zoom-out at the start** (E1 measured): about -20 % scale in the first 0.5 s, then it keeps settling (-10 %, -6 %) through 2 s. Fast start, long soft tail (ease-out).
- **Zoom-outs into new shots**: punch-in at the cut, then ease out (E1 7.5-12.9 s, E2 42-43 s and 47-48 s, E5 4.5-6.5 s: 20-35 % in under 1 s).
- **Zoom-ins are mostly fast, not slow**: the scan found the talking head standing still 55-88 % of the time. Zoom-ins show up as fast moves (E3 8.6 s: +17 % in 0.6 s; E6 6.3 s: +18 % in 0.8 s; E5 60.7-64 s: +34 % in 3.3 s) or as punch-in jumps at cuts (E1 6.5 s), which the scan cannot measure. A slow push-in shows only at the very end of E5 (+18 % over the last 5.4 s) and E3 22 s (+7.5 % in 0.8 s). Correction from the Premiere projects (9b): his `CamMove - Slow Zoom In` preset is 100 → 120 over 10 s (2 %/s), at or below what the scan can resolve. Slow zoom-ins may be present but too gentle to measure from the exports.
- **Motion blur on fast moves** (E3 photo montage, E1 hook words, E5 split zoom at 43 s).

### 3a. Zoom scan results
Frame-to-frame scale at 10 fps, centre crop (`evidence\zoom2.py`). The top speed the scan can see is 40 %/s, so "peak 40 %/s" means at least that fast.
- E1: out -11 % (0.4-0.7 s), -10 % (0.9-1.4 s), -6 % (1.6-2.2 s) = ease-out start; more zoom-outs at 7.5 s (-17 %), 12.3 s (-21 %), 24.6 s (-14 %), 33.2 s (-29 % over 2.3 s).
- E2: out -26 % (28.9-31.8 s, the stress-chart scene), -23 % (42.5 s), -23 % (47.1 s); still 72 % of the time.
- E3: out -37 % (6.3-8.2 s, cut-out scene), in +17 % (8.6 s), in +7.5 % (22.2 s), outs at 26-28 s.
- E4: no zoom at all (88 % still; split screen).
- E5: out -28 % (4.5 s) and -12 % (5.7 s), in +34 % (60.7-64 s), push-in +18 % (88-93.4 s, slow, 4 %/s).
- E6: in +18 % (6.3 s), small ins of 1-5 % through 27-44 s.

## 4. Look

Measured on talking-head frames (E1, E2, E3, E5):

- **Edge blur ("blur edge look")**: edges are much softer than the centre in E1, E2, E5 (edge sharpness 14-46 % of centre). Not used in E3 (98 %). It reads as a soft lens/vignette blur on the sides and bottom, centre stays sharp.
- **Contrast**: blacks crushed to almost 0 in E2 and E5 (2nd percentile luma = 1/255), highlights kept below clipping (p98 = 224-244).
- **Saturation**: low, 17-28 % average. Skin stays natural; the room colour is muted. Combined with the contrast, this is the "clear" look.
- **B&W scenes**: dramatic low points are full black and white with deep blacks (E2 newspaper, running man, stressed man over a chart; E1 money in a spotlight is the colour exception).
- B-roll is graded into the same world: dark teal/blue for crisis, warm amber for "Second" TV scene.

## 5. Captions (word-timed, three variants)

| Variant | Used in | Text | Font look | Size and place | Motion |
|---|---|---|---|---|---|
| A. One word, caps | E1, E2 | 1 word, UPPERCASE | heavy geometric sans (Montserrat/Poppins ExtraBold-Black look), white, soft dark shadow | small (about 7 % of frame width per letter group), chest height on the speaker, bigger and centred on B-roll | hard cut per word, exactly on the spoken word; no bounce |
| B. One word, lower case | E3 | 1 word, as spoken | semibold geometric sans (Poppins look), white | small, chest height | hard cut per word |
| C. Short phrase | E4, E5, E6 | 2-4 words / 1 word with punctuation | bold sans (E4 Title Case with commas and full stops kept) | E4 sits on the split line; E5 lower third; E6 small light sans | phrase stays until the next phrase |

Rules seen everywhere: captions never cover the face; on B-roll they move to the centre and grow (E1 "UNTIL" / "CLEARS" fill the width with an image texture); during designed scenes the captions disappear (the scene text replaces them).

## 6. Kinetic text (the signature, and why it does not look generic)

- **Type pairing**: heavy geometric sans + high-contrast italic serif (E1 "Lesson" script, E3 "System / Earlier", "Save You", "Hard Way", "unnecessary"; E6 serif headlines + condensed display "CONTROL ROOM" + pixel font "CLAUDE CODE").
- **Weight-morph reveal**: words appear thin and grey, then thicken to bold white (E5 "You're not" → bold, "at tech" thin → bold; E3 "A Lot of" grey thin → white bold). This is the single most "him" move.
- **Blur-in per word or per letter**: letters come in blurred and sharpen (E5 "I almost", "Deleted" typed letter by letter in red-orange; E3 "It'll" blurred then sharp).
- **Tight, overlapping stacks**: lines with negative leading, one emphasis word bigger, in colour or in serif italic, overlapping the line above ("You're not / **Bad** / at tech", "Other People / **Think**", "Stop / *Caring*").
- **One accent colour per piece**: orange-red (`#E8452C`-ish, often with a slight vertical gradient), yellow (`#FFC800`-ish) in E3, red in E2, brand terracotta in E4/E6.
- **Text lives inside the scene**: on CRT/TV/laptop screens in B-roll (E3), inside a macOS window, behind the speaker's head (E6 "BECOME", E5 "The thing that / make me stay"), pills that stack in with shadows (E6), number badges with hand-drawn scribble accents (E4 "1", "3", "4").
- **Texture**: film dust and scratches on black cards (E5), grain, repeated-text background pattern (E1 ending).
- **Words build up as spoken**, never the whole sentence at once.

## 7. Motion graphics (used for the important line of a section)

- Recreated UI scenes typed live (E4 instructions box, E5 prompt box "Build me a script that…", E6 terminal `pwd`, `ls`, `mkdir`, `cd`, `open .` with a caption pill typing in sync).
- Product iconography: app icons (Drive, Gmail, Notion, Calendar), Claude spark, pixel mascot, folders.
- Device mockups: CRT monitor, retro computer, macOS window, extruded 3D panels.
- Split screen with the speaker at the bottom (E4).
- Speaker cut out on a plain background with words floating around him (E3 "Idea / Planning / Building / Research").

## 8. B-roll

- Literal to the spoken noun: handshake on "agreement", charts on "account", money on "cash flow", office on "new office", team meeting on "team".
- Cinematic stock (shallow depth, moody light), plus the speaker's own photos and office footage when the story is personal.
- Short: 1-3 s per shot, captions continue over it.

## 9. Sound

- **Loudness of the exports**: -15 to -18 LUFS for E1-E5, true peak above 0 dBFS in E1 (+2.5), E4 (+2.1), E5 (+1.0): these clip. E6 is -27.5 LUFS (far too quiet). Automation should master every export to about -14 LUFS, -1 dBTP.
- **Music bed**: stereo music under the voice in E1, E2, E3, E5 (E3 has a clear beat, about 2 hits per second). E4 has no real bed. E6 is a mono mix.
- **Effects seen and their timing** (from the stereo side channel, where the centred voice mostly cancels):
  - Typing: dense clicks at 4-5 per second for the whole time a UI box is typing (E4 15.2-22.3 s, E5 prompt box, E6 terminal).
  - Mouse clicks: on every on-screen cursor click (E4 0.8-1.2 s on the Claude icon).
  - Camera shutter / tick per photo in photo montages: one hit per cut every 0.17-0.2 s (E2 1.4-3.2 s and 18.5-21.6 s).
  - Sub boom / impact: on dramatic dark scenes and hard text slams (E2 28.9 s stress chart, 47.1 s "Let's fight until the end"; E5 scene openers; E2 41-42 s one thump per word on "HAVE OUR WAYS").
  - Riser into the hook payoff or a section change (E4 1.6 s, E3 2.6 s and 22 s "Second", E5 0.8-4.7 s, E1 30.4 s spotlight).
  - Whoosh on panel/scene transitions (E4 29.4, 34.9, 52.6 s; E3 3.9 s and 16.5 s).
- Placement rule that fits all six: an effect lands on a visual event (cut, text slam, click, typing, scene open), not on random words.

## 9b. Ground truth from the Premiere projects (exact values)

Read on 2026-11-27 from `D:\Documents\Adobe\Premiere Pro\Project Files\`: `Roy Week 4 Nov_1` (contains "1. The Deal That Fell Apart…" = E1), `Roy Nov Week 2`, `005—Loop Command_1`, `Reel 002 — This one file…_1`, `Terminal is control room` (= E6) and `5 Claude Settings` (= E4). Extracts: `style\evidence\premiere\`.

**Camera moves are saved presets** (adjustment-layer nested sequences named `CamMove - …`, effect = Transform with shutter angle 180, so motion blur is on). Easing numbers are Premiere's influence values.
| Preset | Scale | Time | Ease |
|---|---|---|---|
| Fast Zoom Out (his intro zoom) | 170 → 100 | 0.72 s | leaves at 9 % influence, arrives at 100 %: very fast start, long glide |
| Fast Zoom Out Spin L/R | 170 → 100, rotation ±19° → 0 | 0.72 s | same |
| Fast Zoom In | 100 → 125 | 0.73 s | 80 % / 80 % (smooth S-curve) |
| Zoom Out In | 170 → 100, hold, → 125 | 0.53 s, hold 1.2 s, 0.93 s | |
| Zoom In Out | 100 → 125, hold, → 100 | 0.53 s, hold 1.2 s, 0.92 s | |
| Slow Zoom In | 100 → 120 | 10 s | gentle |
| Slow Zoom Out | 120 → 100 | 10 s | gentle |

Used in the edits: E1 uses a **193 → 100 zoom-out over 3.32 s** (leaves at 2 %, arrives at 100 %) seven times: at 0 s and on new sections. The Roy reels open with a **punch-in with overshoot**: 100 → 137 at 0.76 s → settles at 120 at 1.52 s (75 baked keyframes). Screen recordings get their own Motion zoom (144 → 176 in 0.53 s; 257 → 196 in 0.73 s).

**Edge blur recipe**: a full-length adjustment layer with Gaussian Blur 20 and a mask, feather 200-325 px. Mettle SkyBox Digital Glitch sits on the same layer (for glitch moments). E1 adds Lens Distortion curvature -6 (slight barrel) and Mettle Glow.

**Grade**: Lumetri on an adjustment layer over the whole edit. The basic sliders are at default, so the look sits in curves or a look file that this extraction cannot read. The render measurements in section 4 are the reference.

**Text is mostly bought motion templates (.aegraphic MOGRTs)**, not hand-animated: `ELEVENPERCENT - Apple Style Text 1/4/6/7`, `EP_AutoEdit Title 2`, `EP Animated Title Template 1`, `Aesthetic Caption Card 1/4`, `1 Clean Subtitles`, `…Creator Mode Scenario 8 (Vertical)`, `LT_Glitch_Left_06`. Hand text layers use **Poppins** (SemiBold most, Regular, ExtraBoldItalic) and **Geologica Black**. Designed scenes in the tech reels are **After Effects linked comps** (`5 Claude Settings Linked Comp 02/03`). Captions in E4 are a Premiere caption track (456 caption items).

**Transitions are saved presets** (nested sequences): `Film Burn` (overlay + film-advance shutter click + swoosh), `Flash` (white tint 0 → 100 → 0 over 0.39 s + crunch shutter), `Glitch` (static overlay + gears-and-impact), `Displace` (blur 0 → 100 → 0, scale 100 → 132, directional blur 22 → 0, from the AtomX toolkit). Also `QuickShake_01-08` and `FilmBurn Scratch 01-05`.

**Sound-effect library**: `D:\VIDEO EDITING Items\SFX\` (`1. COLLECT`, `1. COLLECT\select`, `2. IG SFX\New SFX`, `Tactile Sounds`, `Mechanical Sounds`, `MUSICS`, plus folders by type: Button, Camera Shutter, Card, Brush…). He also saved named SFX combos as nested sequences: `Camera start`, `clicking`, `camera click`, `tiktik`, `text appear`, `reveal`, `riser`, `woosh click riser`.

Most used across the 8 edits (count, typical length):
| File | Uses | Length | Role |
|---|---|---|---|
| `MAIN SOUND EFFECT [drums] (2) - Copy.mp3` | 22 | 0.30 s | hit on text/scene changes |
| `pinterestdownloader.com-1746433500.73932.mp4` | 16 | 0.67 s | (sound taken from a downloaded video) |
| `MacKeyboardTypeStd PE262902.wav` | 15 | 0.73 s (up to 7 s) | typing under typed UI |
| `mouse_left_click_1.wav` | 14 | 0.33 s | cursor clicks, starts 0.1 s into the file |
| `Digital Typing Text 03.wav` | 12 | 1.13 s | typed text |
| `mechanical-plastic-click-08.wav` | 12 | 0.07 s | pops and UI items appearing |
| `walkman-button-272973.mp3` | 11 | 0.20 s | button press / card in |
| `paper-movement-and-crumble.wav` | 10 | 0.53 s | panels sliding in |
| `circuit-breaker-shaker-002.wav`, `rotary-phone-dialing.wav`, `clicking-mechanical-pencil.wav` | 8 / 7 / 4 | 0.45-0.8 s | mechanical texture |
| `Transition Woosh @adobebasics.mp3` | 7 | 1.2 s | scene transitions |
| `TICK TICK TICK….mp3` | 6 | 0.9 s | counters, lists |
| `Metallic Riser.mp3` | 2 | 2.1 s | into the hook payoff |
| Music beds: `Intro seeet [rebalanced]`, `Gun shot intro[rebalanced]`, `Cannonball[rebalanced]`, `SFX and BG music[just music]`, `Music and sfx bg matt` | | 12-39 s | under the voice |

**Timing** (median offset from the sound's start to the nearest visual edge): clicks, drum hits and music beds start exactly on the edge (0.00 s); camera/shutter sounds start 0.07 s early; mouse clicks and whooshes 0.13 s early; paper/card 0.10 s early. Many clicks land on events inside screen recordings or AE comps (cursor clicks), so they do not line up with a clip edge.

## 9c. From his FCP XML exports (2026-11-27, `D:\Documents\Adobe\Premiere Pro\XML\`)

Files: `1. The Deal…` (E1), `Claude MD High Edit` (tech reel), `Reel 3` (Roy). Reader: `premiere\tools\xmlfacts.py`.

**Audio levels** (clip gain; clips without a gain change are at 0 dB):
| Clip | Gain |
|---|---|
| Voice (raw or `-enhanced-v2.mp3`) | +2.4 to +6 dB (up to +10 on quiet takes) |
| Most SFX (clicks, pops, shutters, paper) | 0 dB |
| Typing `MacKeyboardTypeStd`, whooshes `woosh and impact`, combo `metallic riser, pop, tick` | -5 dB |
| `TICK TICK…` | -15 dB |
| Music bed (`Curious_Thoughts`, `Music and sfx bg matt`) | -5 dB (the beds are already quiet files) |
| ELEVENPERCENT template audio | +10 dB |
The voice track also has a chain of 5 audio effects (exported only as IDs; probably his enhance/EQ/compressor preset).

**Kinetic word text = one text layer per word, each on its own track** (V3 … V11), appearing word by word in sync with speech and staying until the phrase ends ("But / you're / comparing / their / life / … / timeline"; E1 "until / the / money / clears / your / bank / account"). Font: **Milker** (`MilkerRegular`, heavy display) for these, **Poppins SemiBold / ExtraBoldItalic** for the hook and list words, **Geologica Medium** in the tech reel. Text layers enter with the **Impact "Text Animator" transition**.

**Sound under kinetic text**: one `paper-movement-and-crumble.wav` per word as it appears (24 in Reel 3).

**Cards**: Reel 3 uses plain `White` and `Black` colour mattes (0.67 s) behind card text; E1 and the tech reel use Color Mattes (5 and 11).

**Footage**: talking-head V1 often at scale 104 (slight push to hide edges).

## 10. What full automation needs (gap list)

Have already (in `edit-tool` / FilmCraft / ghost-editor skill): transcript with word timings, cut selection (`plan.json`), subtitle layer, GSAP text scenes exported from After Effects (rendered by Puppeteer), B-roll layer, colour, background removal (slow), FilmCraft timeline placement.

Missing:
1. **Ground truth from Premiere**: done for 6 projects (section 9b). Still unread: the nested sequences' inner layers, MOGRT text settings, audio levels and the Lumetri curves.
2. **His asset kit**: found. SFX in `D:\VIDEO EDITING Items\SFX\`, CamMove / transition / SFX-combo presets as nested sequences in his projects, MOGRT packs (ELEVENPERCENT, EP, Aesthetic Caption Card), fonts Poppins and Geologica. The look depends on Premiere plugins (Mettle SkyBox, Impact, AtomX toolkit) and AE linked comps. Main decision: build the edit **inside Premiere** with a script (uses all of these as they are), or rebuild them in a local renderer (always an approximation).
3. **Raw footage for 1-2 of these reels**: to learn the grade before/after and what he cuts out.
4. **Scene director rules** (transcript → which treatment): hook = designed title; "first/second/third" = full-screen card; emotional low = B&W B-roll + sub boom; concrete noun = literal B-roll; key claim = kinetic stack; tool/UI mention = recreated UI with typing + clicks.
5. **Engines still to build**: zoom engine (ease-out start, punch-in + settle, slow push-in), edge blur + grade preset, SFX placer (event-driven, from the rules above), mastering (-14 LUFS, -1 dBTP), video matting good enough for text-behind-subject (current background removal runs at about 5 fps), local B-roll library index (search by tags).
6. **Review loop**: preview render, his notes, rules updated (the Learn tab idea). Realistic target: an 85-90 % draft that needs a short review, not a zero-touch final.
