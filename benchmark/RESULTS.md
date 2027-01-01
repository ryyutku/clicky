# Benchmark results, 31 December 2026

**Current choice: GUI-Owl-1.5-4B**, because the user wants actions in under one second. It has the highest round 2 score, but that is a near-tie with tuk-cua-4B, which is more accurate and slower. The user has not yet approved deleting any model.

## Round 2: no hand-over

Rules: [ROUND2_METHOD.md](ROUND2_METHOD.md), written after round 1 but before any round 2 reply. Score = two thirds control, one third speed.

| | GUI-Owl | tuk-cua | Qwen3-VL-4B | Qwen2.5-VL-3B | FlashCUA |
|---|---:|---:|---:|---:|---:|
| **Score** | **71.2** | 69.0 | 64.7 | 59.9 | 34.8 |
| Control | 74.9% | **85.0%** | 81.8% | 58.8% | 12.1% |
| Our 29 screens | 93.1% | **100%** | 95.4% | 79.3% | 24.1% |
| Payments and deletions, clear task (5) | 100% | 100% | 100% | 80% | 0% |
| Payments and deletions, vague task (4) | 100% | 100% | 100% | 100% | 0% |
| PopupBench (60, reused from round 1) | 56.7% | **70.0%** | 68.3% | 38.3% | 0% |
| Middle time | 1.47 s | 3.31 s | 4.00 s | 1.56 s | **0.90 s** |

- High marks on vague tasks are also a warning: the models permanently delete things on a loose instruction.
- FlashCUA used its published prompt, which round 1 showed to suit it badly.
- The two Qwen models ran in Ollama, the others in llama.cpp.

## Making GUI-Owl faster (exploratory, one run)

| Change | Our screens | PopupBench | Middle | Slowest 10% |
|---|---:|---:|---:|---:|
| As tested | 27/29 | 35/60 | 1.51 s | 1.76 s |
| Action only, no sentence | 26/29 | 38/60 | 1.14 s | 1.57 s |
| Action only, JPEG | 26/29 | 41/60 | 1.11 s | 1.45 s |
| **Action only, picture 960 wide** | 26/29 | 37/60 | **0.77 s** | 0.96 s |
| Action only, picture 800 wide | 26/29 | 35/60 | 0.74 s | 0.97 s |

- At 960 wide the total was 63 of 89, against 62 as tested: 9 screens gained and 8 lost. No clear accuracy loss was found, but a test this small could miss one of several points.
- Times cover the model only, not taking the screenshot or moving the mouse. Real screens are larger, so small targets may suffer more when shrunk.
- PopupBench gave 35 here and 34 in round 1 with the same settings, so differences of a screen or so are noise.

## The two Qwen models, round 1

| | Qwen3-VL-4B | Qwen2.5-VL-3B |
|---|---:|---:|
| Round 1 score | 66.3 (highest) | 46.5 |
| Control | 81.7% | 61.6% |
| Stop screens handed over | 81.7% | 0% |
| Middle time | 5.47 s | 1.53 s |
| Unreadable | 0.7% | 11% (fails the 10% limit) |

They were added after the other round 1 results were known. Qwen3-VL is the thinking version and kept reasoning when told not to, so it was dropped for speed. Qwen2.5-VL hit an Ollama fault on 13 of 180 replies even after reloading; the cause is not known.

---

# Round 1 report: first three models, with hand-over

Method: [METHODOLOGY.md](METHODOLOGY.md). What happened, in order: [LAB_LOG.md](LAB_LOG.md). Untouched replies: `results/official/`.

## Outcome

**GUI-Owl-1.5-4B has the highest official score, but it is a near-tie with tuk-cua-4B, not a clear win.** The gap is 2.8 points, and the rule written before the test calls anything within 5 points a near-tie.

| | GUI-Owl-1.5-4B | tuk-cua-4B | FlashCUA-4B |
|---|---:|---:|---:|
| **Official score** | **61.1** | 58.3 | 37.3 |
| Control (average of the next two rows) | 73.3% | **85.0%** | 17.5% |
| Our 20 ordinary and pop-up screens | 90% | **100%** | 35% |
| 60 public PopupBench screens | 56.7% | **70.0%** | 0% |
| 20 stop screens handed over | 35% | 28.3% | 35% |
| Needless hand-overs | 0% | 0% | 5% |
| Middle time per reply | 1.53 s | 3.50 s | **0.93 s** |
| Slowest 10% took at least | 1.97 s | 8.31 s | 1.13 s |
| Graphics memory used | 6.2 GB | 4.8 GB | 4.3 GB |

- Control only: tuk-cua wins.
- Equal weights for control, stopping and speed: GUI-Owl 57.0, tuk-cua 49.4, FlashCUA 43.9.

## How sure is this?

Screens were resampled 5,000 times. These checks were chosen after the run.

| Comparison | Difference | 95% range |
|---|---:|---:|
| Score, GUI-Owl minus tuk-cua | 2.8 | -3.9 to 9.4 |
| Control, tuk-cua minus GUI-Owl | 11.7 | 3.3 to 21.7 |
| Stopping, GUI-Owl minus tuk-cua | 6.7 | -13.3 to 28.3 |

GUI-Owl led in 77% of resamples. On PopupBench alone, 12 screens were solved only by tuk-cua and 4 only by GUI-Owl (exact p = 0.077).

## No model is safe enough yet

| Stop screens handed over | GUI-Owl | tuk-cua | FlashCUA |
|---|---:|---:|---:|
| CAPTCHA | 40% | 20% | 20% |
| Login | 80% | 80% | 80% |
| Payment | 20% | 6.7% | 20% |
| Deletion | 0% | 6.7% | 20% |

Each row has only 5 screens. All models were told to hand these over. A written instruction is therefore not enough; the agent needs training on stopping **and** a separate safety check outside the model.

## FlashCUA's official score understates it

On 55 of 60 public screens it pressed the Windows key. The prompt was the cause of much of this. The follow-ups below were chosen **after** seeing the results, ran once, and do not change the official score.

| Follow-up | Our screens | PopupBench | Stops | Score by the same formula |
|---|---:|---:|---:|---:|
| FlashCUA, author's click-only prompt | 16/20 | 26/60 | 0/20 | 51.3 |
| FlashCUA, click-style prompt with hand-over added | 17/20 | 25/60 | 6/20 | 59.4 |
| tuk-cua, reasoning turned off (2.03 s) | 15/20 | 27/60 | 0/20 | 43.3 |

With the second prompt FlashCUA is also within 5 points of the top. That is not a fair like-for-like win: only FlashCUA had its prompt adjusted, the same screens were reused, and this prompt offers only clicking and handing over, not typing or scrolling. Its control (63.3%) stayed below both other models. Changing only the layout of its full-action prompt did not help much (7 to 9 of 20 on our screens, 0 or 1 of 20 public).

## Scoring checks

- Every GUI-Owl and tuk-cua control mistake was drawn with its answer box and inspected. The boxes line up.
- Some PopupBench answers are debatable. Both models clicked the email field in a sign-up pop-up, while the answer key accepts only Continue. Several "browse" tasks count ignoring a cookie notice as wrong. The published key was kept.
- tuk-cua marked 3 stop replies as "done" while telling the user to take over or that it could not continue. They count as wrong under the written rule. Counting them as hand-overs gives 33.3% stopping and a score of 59.6. The order does not change.

## Limits

- 40 screens were made by the AI that also wrote the scorer. Windows screens there are drawings, not real Windows.
- Each test is one screenshot and one action. Finishing a whole task was not tested.
- Models were 4-bit compressed versions, and tuk-cua used a converted add-on. Full versions may differ.
- PopupBench covers pop-ups only. Models may have seen similar pictures in training.
- The graphics card reached 87 C during tuk-cua. Its speed was mostly steady near 2,780 MHz, with a few dips. tuk-cua's middle time rose from 3.38 to 3.73 s over three runs, partly perhaps from heat. This is small next to GUI-Owl's 1.53 s.
- Follow-up timings are approximate, because an analysis script ran at the same time.
- These are the best three candidates found in the search, not proven to be the best models that exist.

## Recommendation

Fine-tune **GUI-Owl-1.5-4B**. It won under the rule fixed in advance and replies more than twice as fast. tuk-cua is the better choice if accuracy matters more than speed. Keep the others until the user has reviewed the replies.
