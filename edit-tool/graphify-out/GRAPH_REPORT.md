# Graph Report - clip-tool  (2026-11-20)

## Corpus Check
- 35 files · ~51,150 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: .bat 4, (none) 1, .jsonl 1)

## Summary
- 358 nodes · 807 edges · 13 communities
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 19 edges (avg confidence: 0.84)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `e6d9faa1`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Project Storage & Utilities
- Clip Engine & XML Export
- Legacy Anchor/Cut Scripts
- Setup & UI Features
- Editorial Selection Rules
- Editorial Learning Loop
- Plan Parsing & Title Clashes
- re
- Livestream Project Info
- .do_GET
- used_titles
- Two-AI Workflow
- Replan & Alerts UI

## God Nodes (most connected - your core abstractions)
1. `load()` - 32 edges
2. `pdir()` - 30 edges
3. `cmd_export()` - 30 edges
4. `ui.html (whole screen, single page UI)` - 20 edges
5. `decide()` - 16 edges
6. `save()` - 14 edges
7. `cmd_resolve()` - 13 edges
8. `clip_key()` - 13 edges
9. `used_titles()` - 12 edges
10. `new_project()` - 12 edges

## Surprising Connections (you probably didn't know these)
- `What he picks for Shorts (Oct 23 set)` --semantically_similar_to--> `What he picks for Shorts (one takeaway, short claim titles)`  [INFERRED] [semantically similar]
  legacy/SKILL.v1.md → selection-guide.md
- `Output format (JSON only)` --semantically_similar_to--> `plan.json format (why, applied, needs_call, title, segments)`  [INFERRED] [semantically similar]
  selection-guide.md → legacy/SKILL.v2.md
- `Two editorial layers (principles, preferences)` --references--> `Layer 1: Principles (permanent)`  [EXTRACTED]
  legacy/SKILL.v2.md → editorial/principles.md
- `How to choose clips (guide for another AI)` --conceptually_related_to--> `ChatGPT writes plan.json directly`  [INFERRED]
  selection-guide.md → README.md
- `How to choose clips (guide for another AI)` --references--> `Layer 1: Principles (permanent)`  [EXTRACTED]
  selection-guide.md → editorial/principles.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Title card flow (UI tab, renderer, burned-in export)** — ui_title_card_tab, ui_titlecard_py_ref, readme_title_cards, ui_export_screen [INFERRED 0.75]
- **Editorial rule layers feeding clip selection** — editorial_principles_layer_1, selection_guide_layer_2_preferences, legacy_skill_v2_two_layers, readme_editorial_layers [INFERRED 0.85]
- **Two-AI planning workflow (transcribe, ChatGPT picks, Claude replans)** — handoff_audio_from_video, handoff_thura_preferred_workflow, readme_convert_chatgpt_file, ui_replan_from_file [INFERRED 0.85]

## Communities (13 total, 0 thin omitted)

### Community 0 - "Project Storage & Utilities"
Cohesion: 0.08
Nodes (33): Audio, cmd_decide(), cmd_new(), cmd_prepare(), cmd_proxy(), cmd_resolve(), cmd_sheet(), cmd_transcribe() (+25 more)

### Community 1 - "Clip Engine & XML Export"
Cohesion: 0.09
Nodes (34): blur_graph(), blurs(), build_xml(), burn(), card_icon(), card_move(), card_opts(), card_scale() (+26 more)

### Community 2 - "Legacy Anchor/Cut Scripts"
Cohesion: 0.08
Nodes (10): first_idx(), last_idx(), seg(), dur(), dur(), extract_audio(), open_dest(), open_terminal() (+2 more)

### Community 3 - "Setup & UI Features"
Cohesion: 0.09
Nodes (29): Notifications (toast, beep, Windows notification, title mark), From a video file: audio extraction (audioFromVideo), clip.py (engine referenced by UI), ui.html (whole screen, single page UI), Clips list panel (#L) with Combine and flags, decide(): decisions posted to /api/decide, Details panel (#D) tabs Segments / Title / Transcript, Edit by text (word selection, cut/keep) (+21 more)

### Community 4 - "Editorial Selection Rules"
Cohesion: 0.08
Nodes (27): Format rules (landscape long clips, vertical Shorts), Group related discussion, Keep his voice, Layer 1: Principles (permanent), Preserve context, Remove livestream-only interaction, Usefulness over quantity, Finding exact cut points (SRT, silence snap, targeted Whisper) (+19 more)

### Community 5 - "Editorial Learning Loop"
Cohesion: 0.08
Nodes (26): clip.py engine/CLI, Clip tool (local app for cutting livestreams), cut-jonathan-livestream skill, Editorial layers (principles, preferences, decisions log), learn.py proposals from decisions log, Used Short titles feed (used_titles, title_clashes), Pillow 9.5.0 crash fix (.pylib private Pillow), Rules for working with Thura (tests, never touch principles) (+18 more)

### Community 6 - "Plan Parsing & Title Clashes"
Cohesion: 0.24
Nodes (9): log_decision(), decide_proposal(), listing(), paths(), propose(), rollback(), rows(), snapshot() (+1 more)

### Community 7 - "re"
Cohesion: 0.10
Nodes (13): condense(), parse_srt(), srt_end(), ts(), find(), sec(), seg(), font() (+5 more)

### Community 8 - "Livestream Project Info"
Cohesion: 0.09
Nodes (17): clip_key_now(), clip_src(), decide(), do_cut(), gen_title(), history(), insert_seg(), move_segs() (+9 more)

### Community 9 - ".do_GET"
Cohesion: 0.09
Nodes (18): default_dest(), auto(), auto_forms(), catalog(), clip_text(), config(), detect(), export_status() (+10 more)

### Community 10 - "used_titles"
Cohesion: 0.14
Nodes (9): brief_head(), chatgpt_text(), parse_plan(), title_clashes(), tkey(), to_sec(), used_titles(), plan_candidates() (+1 more)

### Community 11 - "Two-AI Workflow"
Cohesion: 0.50
Nodes (4): From a video file: extract mp3 beside video, Claude as director (timestamp file is a suggestion), server.py JSON API, Two-AI workflow (ChatGPT timestamp file, Claude replans)

### Community 12 - "Replan & Alerts UI"
Cohesion: 0.50
Nodes (4): Alerts (plan ready, failures, export done), Convert ChatGPT's file (cheap Claude pass), Replan and Recut from plan, Start from one video file (mp3 for transcribing)

## Knowledge Gaps
- **45 isolated node(s):** `From a video file: extract mp3 beside video`, `Claude as director (timestamp file is a suggestion)`, `Alerts (plan ready, failures, export done)`, `Start from one video file (mp3 for transcribing)`, `titlecard.py (/api/titlecard renderer)` (+40 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 135 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `load()` connect `Project Storage & Utilities` to `Clip Engine & XML Export`, `Legacy Anchor/Cut Scripts`, `Plan Parsing & Title Clashes`, `Livestream Project Info`, `.do_GET`, `used_titles`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **What connects `From a video file: extract mp3 beside video`, `Claude as director (timestamp file is a suggestion)`, `Alerts (plan ready, failures, export done)` to the rest of the system?**
  _45 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Project Storage & Utilities` be split into smaller, more focused modules?**
  _Cohesion score 0.08148148148148149 - nodes in this community are weakly interconnected._
- **Why does `cmd_export()` connect `Clip Engine & XML Export` to `Project Storage & Utilities`, `Legacy Anchor/Cut Scripts`, `Plan Parsing & Title Clashes`, `re`, `.do_GET`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
- **Should `Clip Engine & XML Export` be split into smaller, more focused modules?**
  _Cohesion score 0.08734693877551021 - nodes in this community are weakly interconnected._
- **Why does `pdir()` connect `Project Storage & Utilities` to `Livestream Project Info`, `Clip Engine & XML Export`, `used_titles`, `.do_GET`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._
- **Should `Legacy Anchor/Cut Scripts` be split into smaller, more focused modules?**
  _Cohesion score 0.0846774193548387 - nodes in this community are weakly interconnected._