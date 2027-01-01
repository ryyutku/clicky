# How our agent works, its machine vision, and how to make it faster

Written on 1 January 2027 from the code in `prototype/`, its saved results, new timings on this laptop (RTX 5050 Laptop, 8 GB), and the papers linked below.

## 1. Is this an optimisation problem?

Yes. We want the most tasks finished correctly, within two limits: **8 GB of graphics memory** and **about one second per step**. It is not only about speed. The setting that was fastest on single clicks did worst on whole tasks:

| Setting (20 tasks, one run each) | Tasks correct | Model time per step |
|---|---:|---:|
| 1280 wide, explains each step, 4 old screenshots | **16** (15 when repeated after loop changes) | 1.58 to 1.71 s |
| 960 wide, explains each step, 4 old screenshots | 14 | 1.15 s |
| 1280 wide, explains each step, 1 old screenshot | 12 | 2.25 s |
| 960 wide, no explanation | **5** | 2.21 s |

Source: `prototype/RESULTS.md`. Gaps of one or two tasks mean nothing here.

## 2. How our agent is built

It follows a common pattern: **look, decide, act, check, repeat**. It is our own code, not a copy of one published design. One model does both the planning and the clicking, as in GUI-Owl and UI-TARS. Agent S3 uses separate models for these.

| Part | What it does | File |
|---|---|---|
| Eyes | Takes a screenshot and shrinks it to 1280 wide | `desktop.py`, `models.py` |
| Brain | GUI-Owl-1.5-4B, compressed to 4-bit, writes one sentence and one action | `models.py` |
| Memory | Up to 4 old screenshots, plus one sentence for each older step | `models.py` |
| Hands | Moves the real mouse and types | `desktop.py` |
| Wait | Watches until the screen stops changing, 1.5 s at most plus a short start | `agent.py` |
| Checks | Did the screen change? Same action again? Is the task finished? Pay or delete without being asked? | `agent.py` |
| Planner | Splits "do A, then B" into parts using simple rules | `agent.py` |

The best result so far is **25 of 28** tasks. That is optimistic: the rules were written after seeing those tasks fail, and the pages are self-made.

## 3. Which models the other projects use

| Project | Main model | Separate vision model |
|---|---|---|
| **Ours** | GUI-Owl-1.5-4B, 4-bit, local | None |
| Agent S3 | GPT-6.1 Sol by default (cloud) | UI-TARS-1.5-7B recommended for finding buttons |
| Agent S4 | Qwen3.8-27B for its published score | Not checked |
| Agent S Windows app | `nemotron-3-nano:4b` by default, or `gemma4`, through Ollama, for its private mode | It can also read controls directly from apps |
| GUI-Owl 1.5 | Its own models from 2B to 32B, built on Qwen3-VL | None |
| UI-TARS 1.5 | Its own 7B model, built on Qwen2.5-VL | None |
| UI-TARS Desktop | Could not be checked; the link is gone | - |
| ShowUI | Its own 2B model, built on Qwen2-VL | None |
| OmniParser | None; it is only the "eyes". Its demo defaults to GPT-4o | YOLOv9-E finds buttons, Florence describes icons, OCR reads text |
| Windows Agent Arena's "Navi" | GPT-4o, GPT-4V or Phi-3-Vision | OmniParser or Grounding DINO |
| Clicky | Claude Sonnet 4.6 or Opus 4.6 (cloud) | None |
| clicky-windows | `qwen2.5vl:3b` for local use | None |
| OSWorld, BrowserGym, AgentLab | None; these are tests and tools that accept many models | - |

GUI-Owl, UI-TARS and ShowUI are all built on Qwen vision models.

## 4. The machine vision inside it

| Topic | What it means here |
|---|---|
| **Image preprocessing** | The screenshot is shrunk and saved as a JPEG. Small text and icons lose detail |
| **Feature extraction** | A vision transformer with 24 layers cuts the picture into 16x16 squares and merges each 2x2 group. The model therefore gets **one picture token for every 32x32 pixels** |
| **Small objects** | At 1280 wide, one token covers about 48x48 pixels of a Full HD screen, larger than many close buttons |
| **Visual grounding** | Turning "the Save button" into a position. GUI-Owl answers from 0 to 1000 across and down |
| **Text reading (OCR)** | Done inside the model; no separate reader |
| **Object detection** | Not used. OmniParser does this with YOLO |
| **Change detection** | Ordinary picture comparison shows whether the screen settled and whether a click did anything |
| **Visual state checking** | "Is the task finished?" GUI-Owl is weak here: it recognised unfinished tasks only 7 of 18 times |
| **Visual memory** | How many old screenshots to keep, the largest speed problem we measured |

llama.cpp warns that this model family needs **at least 1,024 picture tokens** to find things reliably. We use about 920 at 1280 wide and about 510 at 960. Our single-click test found no clear loss at 960 (63 of 89 against 62), but it was too small to rule one out.

## 5. Where the time goes, and what made it faster

**One simple click** (no old screenshots, short answer, middle of 8 requests, cache saving off):

| Picture width | Picture tokens, about | Seeing and reading | Writing the action | Total |
|---:|---:|---:|---:|---:|
| 640 | 240 | 0.14 s | 0.13 s | 0.30 s |
| 960 | 510 | 0.27 s | 0.14 s | 0.46 s |
| 1280 | 920 | 0.52 s | 0.25 s | 0.79 s |

With cache saving on, 1920 wide took 2.03 s.

**Real agent steps.** I replayed 28 saved steps from three of our test tasks through the agent's own code. Nothing was clicked.

| Setting | Average step | Steps with 5+ old steps (middle) | Same action as now |
|---|---:|---:|---:|
| **Now** | **2.83 s** | **4.37 s** | - |
| Now, repeated | 2.80 s | 4.28 s | 28 of 28 |
| 1. Stop saving an extra copy of memory | 2.39 s | 3.55 s | 28 of 28 |
| 2. Also drop old screenshots three at a time | 1.53 s | 1.51 s | 27 of 28 |
| 3. Also guess repeated wording | **1.34 s** | **1.27 s** | 27 of 28 |

"Same action" means the same kind of action, the same text, and a position within 2% of the screen. Change 3 without change 2 gave 2.15 s and 26 of 28.

**Why change 2 helps so much:** after 4 old screenshots, the agent drops the oldest one at every step. That changes the start of the request, so the model must look at all the old pictures again. Dropping three together keeps the start the same for the next steps. The model then sees 2 to 4 old screenshots instead of always 4.

**Limits:** one replay per setting, three tasks, and the steps came from saved runs. Whole tasks still need to be rerun before the agent's settings are changed. The average is still above one second, and screenshot, mouse and waiting time come on top.

Scripts: `benchmark/stage_time_test.py`, `benchmark/stage_time_nocache_test.py`, `benchmark/replay_speed_test.py`. Data: `benchmark/results/diagnostic/`.

## 6. A better architecture

Most parts already exist in published work, so the combination and careful testing on 8 GB would be the contribution.

1. **Look only where needed.** Send a small view of the whole screen plus a sharp crop of the part that matters. [GUI-Geass](https://arxiv.org/abs/2612.08556) reports 40% fewer tokens for a 1.1-point loss.
2. **Remember in words.** Keep one sentence per old step and fewer pictures. [BlinkAgent](https://arxiv.org/abs/2612.26032) turns each past step into a few dozen learned tokens; that needs training.
3. **Skip writing positions.** [SkyCUA](https://arxiv.org/abs/2612.48821) and BlinkAgent predict clicks without writing them out word by word. This also needs training.
4. **Use free information.** Windows and browsers can often list buttons and their positions. Use the list when it exists, and vision when it doesn't.
5. **Compress more carefully.** [GUI-Q](https://arxiv.org/abs/2611.30170) reports 8 to 12.6 points better clicking than other 4-bit methods. Its code is not released yet.
6. **Fast and careful modes.** Act quickly on easy steps. Zoom in or explain only when a check fails or the action is risky.

BlinkAgent is the closest to our goal: a fully local agent, but on a phone, at 2.05 s of model time per step.

**Training a new vision model from scratch is not realistic on this laptop.** Improving GUI-Owl is.

## 7. Order of work

1. Apply the free speed-ups that kept the same decisions, then rerun all 28 tasks.
2. Add the small view plus sharp crop, and compare.
3. Add Windows control information.
4. Fine-tune on the mistakes that are left.
5. Write **new** test tasks, kept secret while tuning, because the current 28 were used to write the rules.

## 8. Decisions proposed on 1 January 2027 (not yet agreed)

**Agent:** keep the one-model loop, and add, in this order: the three speed-ups, button lists from Windows and browsers, a small view plus a sharp crop, and a careful mode for hard steps.

**Language:** Python for now. Our own code takes about 0.15 s per step (`benchmark/overhead_test.py`), against 2.83 s for the model. Most of that is picture work that already runs in compiled code. The model itself runs in llama.cpp, written in C and C++. Shrinking the picture with a simpler method (BOX) took 27 ms instead of 71 ms; its effect on accuracy is untested. Rust makes sense later for a small, easy-to-install app.

**Nemotron 3 Nano 4B:** not a replacement. [NVIDIA's page](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16) lists text in and text out only, so it cannot see a screenshot.

**Changing the model itself**

| Option | Effort | Possible gain | Risk |
|---|---|---|---|
| Use GUI-Owl-1.5-2B (28 layers instead of 36, and narrower) | Low: 1.9 GB download | Roughly half the language-part work by our estimate; same-size vision part. Not measured | Official scores are lower: 25.8 against 29.4 on Windows Agent Arena, 43.5 against 48.2 on OSWorld-Verified |
| Fine-tune for short, fixed replies | Medium | Less writing | No explanation gave only 5 of 20 tasks before training |
| Add a part that picks the click directly, as in [GUI-Actor](https://arxiv.org/abs/2506.03143) | High | Skips writing positions | Needs new code in llama.cpp |
| Remove layers, then retrain | High | Not known for our model | Likely accuracy loss; probably a larger GPU |
| New small model, such as [GUI-JEPA](https://arxiv.org/abs/2610.36877) | Very high | 2.8 to 4 times faster than a 7B model on the same GPU | Reached 86 to 92% of that model's accuracy, on phone screens |

**Preparing data for fine-tuning**

- Same picture size, shrinking method, request layout and history rule as the final agent. This is why the agent should be settled first.
- Convert all positions to 0 to 1000 and all actions to GUI-Owl's names.
- Remove duplicates and wrong labels. Keep test pages out of the training data.
- Train only on the reply, not on the screenshot or instructions.
- If the vision part is frozen, its output can be saved once and reused. This should save training time and memory; untested here.

UI-TARS is set aside at the user's request.

## 9. Not confirmed

- The paper results above are the authors' own. I read their abstracts, not every detail.
- The speed test replays saved steps. It does not show whether tasks still finish.
- The real desktop has not been scored; whole-task results come from test web pages.
