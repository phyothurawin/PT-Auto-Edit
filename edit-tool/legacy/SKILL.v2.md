---
name: cut-jonathan-livestream
description: Select the clips from one of Jonathan's livestreams (long-form topics, Shorts, AI Shorts) and write plan.json for the clip tool. Use when the user gives a Jonathan livestream project or folder and asks to select, cut, or clip it.
---

# Select clips from Jonathan's livestream

The mechanical work (transcript prep, cut points, rendering, SRT, XML) is done by the local clip tool at `D:\MY WORK\Acuna Jonathan\Tools\clip-tool\`. This skill does the one part that needs judgment: **choosing the clips**. Do not render, resolve or re-transcribe.

The editorial rules are not in this file. They live in two layers that the tool puts into `for_claude.md`:
- **Layer 1, principles** (`editorial/principles.md`): permanent. Never edit it, never propose edits to it.
- **Layer 2, preferences** (`editorial/preferences.json`): learned. Each rule has an id. Never edit it either; changes come only through proposals the user approves.
Layer 1 always wins over Layer 2. The final judgment is the user's.

## Steps
1. **Find the project.** Work in the project folder the user names. If `Clips\for_claude.md` is missing, tell the user to run `python clip.py new "<folder>"` then `python clip.py prepare "<folder>"` from the tool folder, and stop.
2. **Read `Clips\for_claude.md` once.** It has both layers, the project's mode (landscape or vertical), the SRT-based transcript with times, and the `plan.json` format. Do not re-read the Obsidian note or the whole SRT.
3. **Map topics.** He leaves topics and returns to them, so list all the pieces of a topic before choosing clips. Remove livestream-only interaction as Layer 1 says.
4. **Choose clips**, following the mode. There are no clip types to label; the mode decides:
   - **Landscape**: one topic per clip, over 3 minutes, related short topics merged. Skip a short topic with no related partner and say why.
   - **Vertical (Shorts)**: one takeaway each (a rule, a number, a strong opinion), or an AI tool, workflow, demonstration or explanation (name the tool, say what it does and why it matters). Under about 60 s.
   - Fewer strong clips beat many weak ones. No quota.
5. **Write `Clips\plan.json`** in this format (the same file the tool reads):
```
{
  "clips": {
    "Topic Name": {
      "why": "one line: why this is a good clip",
      "applied": ["P1", "P5"],
      "needs_call": ["anything borderline the user should decide"],
      "title": "Shorts only: catchy TikTok-style title for the on-screen card, max 8 words, a claim or a number, not a file name",
      "segments": [["first words of the segment", 123, "last words of the segment", 150]]
    }
  },
  "skipped": [{"what": "topic or time range", "reason": "why"}]
}
```
   - A segment is `[start phrase, start time in s, end phrase, end time in s]`. Copy the phrases from the transcript word for word (4-8 words), including its odd spellings, so the tool can find them. Times are estimates within a couple of seconds.
   - Segments play in the order listed. A clip may use several non-consecutive sections.
   - Name the clip after its topic (short, Title Case, no characters Windows rejects).
   - `applied` lists the preference ids the clip follows. Use `needs_call` for borderline choices, tight starts, read-out viewer questions, and anything Layer 2 says to flag.
6. **Reply briefly:** the clip names with kind and approximate length, what was skipped, and the `needs_call` items. Tell the user to open the tool and review. Nothing is rendered until they approve.

## Notes
- Token care: the transcript is already condensed, so do not paste it back. Keep `why` and `needs_call` to one line each.
- The previous, longer version of this skill (with the manual cutting recipes) is saved at `Tools\clip-tool\legacy\SKILL.v1.md`.
