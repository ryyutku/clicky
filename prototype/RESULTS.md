# Prototype results

## Version 2, 31 December 2026, night

**25 of 28 everyday tasks finished correctly.** The model is unchanged; only the code around it is new.

| | Before | After |
|---|---:|---:|
| Older tasks | 15 of 20 | **19 of 20** |
| New tasks, based on the user's own trial | 1 of 8 | **6 of 8** |
| Wrongly said "finished" | 6 | 1 |

"Before" adds up two separate runs of the earlier version. Its two caption tasks were rerun after a fault in the chat page was fixed, and still failed.

**This score is optimistic.** The rules were written after seeing these tasks fail, each version ran once, and the pages are self-made. It needs new tasks and the real desktop.

**Correction, later that night:** `calendar` passed in the 25 of 28 run but failed when repeated: the time became `09:010:30` and the event was added twice. The filled-box fix is therefore not reliable, and the score can move by a task or more between runs.

### What the user found, and what changed

| Problem | Cause | Change |
|---|---|---|
| Sent a WhatsApp video, then sent the caption again as a new message | Nothing asked "is it finished?" after sending | Text already sent is not sent again, and the model is told that it was sent |
| Chose every picture instead of only vegetables | That screen was a CAPTCHA, which is now left to the user. The same fault appeared on an ordinary shop page: 12 of 12 items added | It writes down which items match before clicking |
| Sequences | One long task with one memory | Split at "then"; each part has a fresh memory |
| `09:0010:30` | Typed into a filled box | The box is cleared first |
| Stopped at step 0 | The user's hand was still on the mouse | Waits for the mouse to rest |

### Still wrong

- **Counting repeats:** asked for 2 mugs, added 4.
- **"Send X to both A and B":** gets lost in the chat list. Writing it as "message A ..., then message B ..." works.
- **Comparing numbers:** thinks £1.05 is less than £1.

### Can GUI-Owl judge whether a task is finished?

Tested on 32 saved screens. It recognised a finished task 11 of 14 times, but an unfinished one only 7 of 18 times. So it is used only as a last check. That check can also do harm: in one run it led to a duplicate calendar event, before the filled-box fix.

### Voice

Whisper `base.en` got 16 of 16 computer-made sentences right, including telling "Clicky" from "click" and "tricky", in about 1.1 s. The larger Whisper took about 14 s. **No real voice or microphone has been tested.**

---

# Version 1

**GUI-Owl-1.5-4B finished 15 to 16 of 20 everyday tasks**, at about 3 seconds per step and usually 12 to 17 seconds per task.

These ran on self-made web pages in a hidden browser. **The real desktop has not been tested yet.** Each setting ran once, so a difference of a task or two means nothing.

## Settings compared (20 tasks each, one run at a time)

| Setting | Correct | Wrongly said "finished" | Model time per step |
|---|---:|---:|---:|
| Explain each step, 1280 wide, 4 past screenshots | **16** | 2 | 1.71 s |
| Same, after changes to the loop (**current setting**) | **15** | 2 | 1.58 s |
| Same, 960 wide | 14 | 5 | 1.15 s |
| Current, but 1 past screenshot | 12 | 0 | 2.25 s |
| 960 wide, no explanation | 5 | 6 | 2.21 s |

- "Correct" means the page ended up right. In the current run, `shop` counts although the agent kept clicking and was stopped as stuck.
- The setting that was fastest on single clicks (0.77 s, no explanation) did worst on whole tasks. Writing one sentence per step seems to help it keep track.
- Everything except the model adds about 0.9 s per step in the test browser. On the real desktop, waiting for a moving screen to settle took up to 1.9 s.

## What GUI-Owl gets wrong

| Weakness | Example |
|---|---|
| Adds to a box instead of replacing its text | `09:00` became `09:0010:30` in every run |
| Does not notice that a step already worked | Asked for 2 mugs, clicked Add 5 times |
| Clicks an answer instead of saying it | Clicked "16:15" five times |
| Puts new text in the wrong place in a note | `appleseggs` |
| Says it finished without checking | Calendar and notes tasks |

It was reliable on trains, invoices, settings, seats and the contact form, including closing a pop-up first.

## Model swap

Qwen3-VL-4B ran through the same agent with only the model name changed. It passed 3 of 3 easy tasks at 3.35 s per step. That shows swapping works, not which model is better.

## How far to trust this

- The first 12 tasks were run once before the loop was changed (9 of 12). One failure was partly a fault in the test page, since fixed.
- The other 8 tasks were written before the fixes were tried, but reuse the same pages. Later changes were made after seeing them.
- Pages are simpler than real websites, and were written by the same AI that wrote the agent.
- A three-at-once run was discarded for timing: sharing the GPU made each step 3.5 times slower.

Every step of every counted run is in `results/`.
