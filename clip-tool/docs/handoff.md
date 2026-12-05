# Livestream Clipping — handoff for local Codex

**Updated December 5, 2026.** Jonathan wants to import a ChatGPT clip plan, let the editor repair boundaries, and personally review only the clips it cannot verify. ChatGPT and Codex are the supported editorial tools. Whisper handles local word alignment, and FFmpeg renders from the recording.

## Identify the local version first

The delivered ZIP includes the feature changes through local commit `001ca9e`, on top of upstream `45f57a9` in `phyothurawin/Livestream-Clipping`. The changes listed below were not pushed to GitHub. An extracted ZIP has no Git history of its own. If the local checkout has newer edits, inspect its working tree and compare files before merging.

The older root `HANDOFF.md` contains project history, Windows setup notes and editorial preferences worth preserving. Its Claude planning instructions predate this update. On Windows, save this newer document as `docs/handoff.md` to keep both. Compatibility names such as `for_claude.md` and `/api/claude` still exist in the code. They are not reasons to install Claude or restore its proxy launcher.

| Local commit | Change to look for |
|---|---|
| `3979b14` | Full-clip context review, bounded repairs, audio alignment and export checks |
| `472390e` | Codex CLI handles review, optional local planning and titles |
| `a3ac1c1` | ChatGPT review packet, fix import, verified plan and unresolved queue |
| `01c4ef9` | Explicit **Check with Codex** button in Setup and Plan |
| `5d6f1da` | Check final voiced pitch and measured quiet at candidate spoken endings |
| `001ca9e` | Prepare projects without an SRT and add editable captions, font import, Difference blend and All caps |

## Video-only projects and captions

The New project button now accepts a recording without subtitles. When the source folder has an SRT, keep that reference for plan anchors. Otherwise the background prepare worker transcribes the recording locally once for both outputs, then creates the SRT beside the video. It reuses .cache/words.json on retry. The UI shows preparation status and the SRT path. CLIP_WHISPER_MODEL can specify a cached model name or an installed CTranslate2 model directory.

Transcript → Add caption enables captions for the selected clip. Text corrections are project-level display overrides keyed by timed source-word index. Keep the original SRT and words cache intact so review anchors remain valid. Caption groups are rebuilt from effective segments in playback order. Make default for all clips applies the settings across this project. Imported TTF and OTF fonts live in the app data caption-fonts directory. Both preview and FFmpeg export support Normal and Difference, position, scale, grouping and All caps. captions.py supplies caption timing and the ASS overlay; Difference uses an RGB blend on the composited picture.

Eight unit tests passed. A background worker integration test used a simulated local Whisper recognizer and produced both files with one model call. Real FFmpeg exports with an imported font verified white caption pixels in Normal and inverted caption pixels in Difference. On Windows, check the actual local model, custom font preview, font picker and editor controls.

## Follow a clip through the editor

ChatGPT uses the master prompt and the original SRT to produce `plan.json`. Each segment has four fields in playback order: opening phrase, source start seconds, closing phrase, source end seconds. Anchors come verbatim from the SRT. Preserve the clip keys, Shorts titles and segment order. A finished Short must be under 60 seconds; a long clip must exceed 180 seconds.

**Automatic path.** **Check with Codex** calls `/api/resolve`. In `clip.py`, `cmd_resolve` locates anchors and checks the words against the audio. In `context_review.py`, Codex reads the assembled segments and neighboring source words, checking the opening, every join and the ending. It may propose up to two rounds of boundary repairs within 40 words of each original edge per round. Revised boundaries are aligned against the audio and the assembled selection is reviewed again. `codex_client.py` uses the local signed-in Codex CLI. Check `codex login status` on the editing PC if review is unavailable. The normal project stores results in `project.json`; the original input plan is not rewritten with Codex’s repairs.

**ChatGPT fallback.** **Export ChatGPT review packet** calls `/api/reviewpacket`. It packages the original plan, assembled text and surrounding words into `review-packet.json`, alongside `review-prompt.txt`, `source.srt` and assembled SRTs for clips whose anchors were located. A fresh ChatGPT chat returns `fixes.json` with the packet ID, exact clip keys and a decision for each clip. Valid decisions are `keep`, `repair` and `needs_review`. Repair ranges use inclusive source-word indices. Assembled SRTs use an approximate playback clock; never feed that clock back as source timestamps.

**Import ChatGPT fixes** calls `/api/importfixes`. In `chatgpt_review.py`, the importer checks the packet identity, word ranges, actual audio boundaries, overlap and duration. It uses the original plan, independently of later manual timeline edits. It runs without calling Codex. A new `verified-*` folder under the project’s `ChatGPT review` folder contains:

- `plan.json` — verified clips only, in the existing interchange format.
- `project.json` — verified audio cut points used by **Export verified clips**.
- `needs-review.json` — held clip keys and specific reasons. The fallback result dialog lists these clips and a count of verified clips.

Keep the source project intact when retrying. A changed plan, source recording identity or SRT invalidates the old packet. A missing decision holds that clip; an unknown clip key rejects the reply. The normal Codex review screen still allows browsing the whole project.

## Preserve these behaviors when editing

- In `clip.cmd_export`, compare the **current effective segments** with `checked_cuts` or explicitly approved `approved_cuts`. A stale approval must not release a changed cut. **Approve** records the cut the editor actually reviewed.
- An unmatched spoken phrase, an unresolved context issue or an unavailable reviewer should leave an actionable reason. An SRT estimate alone is insufficient evidence of a clean audio cut.
- Keep transcript review and audio verification separate. Codex and ChatGPT read text. Neither workflow watches the rendered video. A passed check can still sound awkward.
- `ui.html` owns button labels and browser actions. `server.py` owns routes, project registration and job launches. `auto_clip.py` is the separate fresh-folder batch runner. Restart `run.bat` after changing Python code.
- Use disposable projects for tests. Preserve the editor’s existing footage, decisions, learned preferences and local changes.

## Verify a local change

From the editor folder run:

```powershell
python -m unittest -v test_chatgpt_review test_speech_ending test_captions
python -m py_compile clip.py server.py context_review.py codex_client.py chatgpt_review.py auto_clip.py
```

The fallback regression tests cover a valid repair, a missing decision, a held clip, an invalid range, a stale packet, and a failed audio match on retry. An additional synthetic run rendered one verified MP4 while holding another clip. Those checks used controlled word timings. A live Codex review and real Whisper-aligned render on the Windows editing PC remain unverified.

For an acceptance check, use a copy of one recording with a known bad cut. Run both review paths. Listen to the first and last words and every splice; verify that a missing setup or qualification was restored. Confirm a deliberately ambiguous boundary stays out of the export. Record what was actually heard before treating the change as an improvement on real footage.
