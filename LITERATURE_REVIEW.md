# Small literature review: fast local computer-use agents

Checked on 31 December 2026. This is a focused review, not a systematic one. For most papers I read the abstract and searched the full text for specific facts, so read any paper fully before citing it. Scores come from the papers' own authors unless stated, and different tests cannot be compared directly.

## 1. Clicky's public prototype

Source: [farzaa/clicky](https://github.com/farzaa/clicky), MIT licence, commit `e71105c` (28 October 2026). The code was read, not run (it needs a Mac). Newer HeyClicky features are private, so **these points are about the prototype, not today's product**.

**How it works:** hold a shortcut and speak -> screenshots of every monitor go to Claude in the cloud -> it speaks a reply and a blue pointer flies to one place on the screen.

| Limitation | Evidence in the code | Our opportunity |
|---|---|---|
| It only points; it never clicks or types | No code sends mouse or keyboard events. The reply format is one `[POINT:x,y:label]` tag | Real actions |
| One reply per question; it does not check the result | One screenshot, one model call, one point | Act, look again, correct |
| Needs the internet and three paid services | Claude, AssemblyAI and ElevenLabs (Apple's speech input is a fallback) | Local model |
| Conversation text leaves the computer | `ClickyAnalytics.swift` sends the full transcript and reply to PostHog; [a fix](https://github.com/farzaa/clicky/pull/81) is still open | No tracking by default |
| The supplied server has no login or usage limit | `worker/src/index.ts`; also [reported by users](https://github.com/farzaa/clicky/issues/34) | No server needed |
| Mac only | SwiftUI; [Windows](https://github.com/farzaa/clicky/issues/26) is among the most discussed requests | Windows first |
| Short memory, lost on closing | Last 10 exchanges, text only, kept in memory | Task notes saved on disk |
| Small targets may be lost | Each screen is shrunk to 1,280 pixels on its longest side | Zoom in when unsure |
| No accuracy tests | The three unit tests only cover permissions | Published benchmark |

**Others have already filled some gaps, so "Clicky, but local and on Windows" is not new:**

- [clicky-windows](https://github.com/Bitshank-2338/clicky-windows): offline with Ollama. Mainly a tutor that points.
- [ClickyX](https://github.com/unn-Known1/clickyX): Rust, Windows/Mac/Linux. Its README lists clicking, typing and scrolling.

I read their README pages and issues but did not test them. I found no published accuracy or speed benchmark in what I read.

## 2. What 8 GB of graphics memory allows

### Measured here

GUI-Owl-1.5-4B, 4-bit, llama.cpp b13848, RTX 5050 Laptop (8,151 MiB). One load per row, one request per cell, up to 20 output tokens; the first request may include warm-up. Script: `benchmark/vram_test.py`; data: `benchmark/results/diagnostic/vram.json`.

| Context size (working memory) | GPU memory | One picture, 960 wide | One picture, 1920 wide | Four pictures, about 960 wide |
|---:|---:|---:|---:|---:|
| 4,096 | 4.5 GB | 0.91 s | 2.03 s | 1.72 s |
| 16,384 | 6.2 GB | 0.93 s | 1.87 s | 1.64 s |
| 32,768 | 7.4 GB | **5.74 s** | **31.65 s** | **16.56 s** |
| 65,536 | 7.4 GB | **10.57 s** | **45.95 s** | **28.16 s** |

- **The model fits; too much context does not.** At 32,768 and above the card was nearly full and replies became about 6 to 25 times slower. The likely cause is spilling into ordinary memory; this was not checked directly.
- **4,096 saves about 1.7 GB over 16,384 at the same speed.** It holds about seven 960-wide pictures, with nothing left for text, so an agent should keep only one to three.
- Another user saw the same kind of problem on an 8 GB RTX 4060: 65,536 context pushed 35% of the work to the processor; 8,192 fixed it ([report](https://github.com/Bitshank-2338/clicky-windows/pull/18)).
- [A telemetry study](https://arxiv.org/abs/2612.02758) agrees: working memory can exceed the model itself, and repeated screenshots fill it quickly.

### Other limits

| Limit | Evidence | What to do |
|---|---|---|
| Bigger models | A 4-bit 8B or 9B model is roughly 5 to 6 GB before pictures and context (estimate) | Stay at 4B; try 2B for speed |
| Compression can hurt clicking | [GUI-Q](https://arxiv.org/abs/2611.30170) finds small position errors cause missed clicks. It did not test our file format | Compare 4-bit with 8-bit |
| Speech at the same time | Would share the GPU | Run speech on the processor |
| **Training a 4B model** | [Unsloth](https://unsloth.ai/docs/models/qwen3.5/fine-tune) lists 10 GB for Qwen3.5-4B LoRA. [One study](https://arxiv.org/abs/2605.09679) used about 21 GB for Qwen3-VL-4B, even with small pictures | **Unlikely to fit normally.** Try 4-bit training with small pictures; otherwise train on a rented GPU and run locally |

[Layer-streamed QLoRA](https://arxiv.org/abs/2612.03585) trains with less memory by moving layers in and out. It was tested on text only, and is slower.

## 3. Papers that matter most

| Work | Finding | Use for us |
|---|---|---|
| [GUI-Owl-1.5](https://arxiv.org/abs/2602.16855) | Our 4B model scores 48.2 on OSWorld. Zooming in raises its button finding on ScreenSpot-Pro from 66.8 to 75.6 | Finishes under half of long tasks. Zoom only when unsure, as it adds a call |
| [Ferret-UI Lite](https://arxiv.org/abs/2509.26539) | Apple's 3B agent finds buttons well (91.6% on ScreenSpot-V2) but finishes only 19.8% of OSWorld | **Finding buttons is not the same as finishing tasks** |
| [CANDID](https://arxiv.org/abs/2611.24977) | Local agents often repeat an action or stop too early. Control code improved success without changing the model | Loop and "really finished?" checks |
| [Lost in Recovery](https://arxiv.org/abs/2610.27954) | Agents recover poorly from their own mistakes | Test recovery separately |
| [Grounded Policy Learning](https://arxiv.org/abs/2612.04357) | Agents can guess actions without reading the screen. Training on near-identical screens, from only 1,000 demonstrations, raised a 9B model from 37.6% to 48.0% | Supports our "Save" / "Don't save" pairs |
| [AgOS](https://arxiv.org/abs/2612.02758) | On an 8 GB PC, a 2B agent plus task memory and simple routing rose from 57% to 71% and ran 1.8 times faster | Better code around the model matters |
| [NightWatch](https://arxiv.org/abs/2611.28947) | A small 0.8B watcher follows screen changes while the main agent waits | Close to the "wait for a seat" idea |
| [Time to Ground](https://arxiv.org/abs/2611.41659) | Moderately smaller pictures can help speed; very small ones sharply hurt accuracy | Supports testing sizes, as we did |
| [BlinkAgent](https://arxiv.org/abs/2612.26032) | Picture tokens and generated text cause most of the delay. 2.05 s per step on a phone | Short replies, small pictures |
| [Pop-up attacks](https://arxiv.org/abs/2411.02391) | Agents clicked malicious pop-ups 86% of the time | Test misleading pop-ups |
| [Efficient GUI Agents survey](https://arxiv.org/abs/2609.02309) | Asks for speed and cost to be reported, not only success | Good starting point for reading |

### Newer or stronger models

| Model | Why it matters | Fits 8 GB? |
|---|---|---|
| [Youtu-VL-GUI](https://arxiv.org/abs/2612.48633) (30 Dec 2026) | 67.5% on Windows Agent Arena with screen control only | No: 35B in total, though only 3B are active at a time |
| [SpeedCUA](https://arxiv.org/abs/2612.41976) (25 Dec 2026) | Fast 4B agent, helped by a 27B one | The 4B might; the pair will not |
| [Holo4](https://hcompany.ai/newsroom/holo4) | 85.2% reported on OSWorld (27B) | No; no 4B version found |
| [tuk-cua-4B](https://huggingface.co/noahoksuz/tuk-cua-4B) | 59.1% on OSWorld-Verified; beat GUI-Owl on accuracy in our test | Yes, but 3.31 s per action here |

A quick Hugging Face name search found no Youtu-VL-GUI or SpeedCUA files. **Nothing here replaces GUI-Owl for speed on 8 GB.** tuk-cua remains the accuracy comparison.

## 4. Published, peer-reviewed papers

**How I searched (31 December 2026):** 28 keyword searches in OpenAlex, title checks for 20 papers, citation checks from four key papers, and arXiv searches. The first 14 searches gave 446 different titles, about 200 of them on this topic and listed with a conference, journal or repository. DBLP blocked the search. I read abstracts for most papers and longer sections of the closest ones. This is a broad search, not a formal systematic review.

Venues come from OpenAlex, the conference page or the authors' note on arXiv. Check the official version before citing.

| Theme | Paper | Published in | What it shows |
|---|---|---|---|
| Tests | [OSWorld](https://arxiv.org/abs/2404.07972) | NeurIPS 2024 | The standard test: 369 real computer tasks |
| Tests | [Windows Agent Arena](https://arxiv.org/abs/2409.08264) | ICML 2025 | Over 150 Windows tasks. Its agent scored 19.5%; an unassisted person 74.5% |
| Tests | [WinDeskGround](https://arxiv.org/abs/2605.16402) | ICML 2026 | Accuracy falls when windows overlap |
| Tests | [ComponentBench](https://arxiv.org/abs/2608.18307) | COLM 2026 | 2,910 short web tasks. How the agent sees and acts can change success by over 30 points |
| Speed | [OSWorld-Human](https://mlsys.org/virtual/2026/oral/3865) | MLSys 2026 | Even the best agents take 2.7 to 4.3 times more steps than needed, and later steps can be 3 times slower |
| Speed | [ST-Lite](https://arxiv.org/abs/2603.00188) | EMNLP Findings 2026 | Compressing the agent's working memory gave up to 2.35 times faster text generation |
| Speed | [SimpAgent](https://arxiv.org/abs/2507.03730) | ICCV 2025 | Removing irrelevant screen parts and old history cut computation by 27% |
| Fixing mistakes | [VeriGUI](https://arxiv.org/abs/2604.05477) | ACL 2026 | Checking the effect of every action reduces failure loops (Android) |
| Fixing mistakes | [BacktrackAgent](https://arxiv.org/abs/2505.20660) | EMNLP 2025 | Detecting errors and going back improves success (mobile) |
| Training | [PC Agent-E](https://arxiv.org/abs/2505.13909) | ICLR 2026 | **Only 312 human recordings**, expanded with a larger model, more than doubled success on Windows tasks |
| Training | [GroundCUA](https://arxiv.org/abs/2511.07332) | ICLR 2026 | Good human data worked with less than a tenth of the usual amount |
| Training | [UI-R1](https://arxiv.org/abs/2503.21620) | AAAI 2026 | 136 well-chosen tasks improved a 3B model |
| Pop-ups | [Pop-up attacks](https://arxiv.org/abs/2411.02391) | ACL 2025 | Agents clicked malicious pop-ups 86% of the time |
| Pop-ups | [GUI-Robust](https://arxiv.org/abs/2506.14477) | KDD 2026 | Agents get much worse when something unexpected appears |
| Pop-ups | [D-GARA](https://arxiv.org/abs/2511.16590) | AAAI 2026 | The same problem, tested live on Android |
| Safety | [Blind goal-directedness](https://arxiv.org/abs/2510.01670) | ICLR 2026 | Agents pushed on with unclear or unsuitable tasks 80.8% of the time |
| Windows systems | [UFO2](https://arxiv.org/abs/2504.14603) | TMLR 2026 | Reading Windows' own control information as well as the screen improved reliability |
| Data | [WebChain](https://arxiv.org/abs/2603.05295) | CVPR 2026 | The paper behind one of our candidate datasets |

**Not confirmed as peer-reviewed** (preprints, as far as I could find): GUI-Owl-1.5, Ferret-UI Lite, Lost in Recovery, Grounded Policy Learning, NightWatch, Time to Ground, BlinkAgent, GUI-Q, SpeedCUA and Youtu-VL-GUI. CANDID has a recorded conference talk, but I could not confirm where. AgOS was a **workshop** poster at [NeurIPS 2026](https://neurips.cc/virtual/2026/171317), which is usually reviewed less strictly than the main conference.

## 5. How new is our idea?

**Correction:** the first version of this review understated how close AgOS is. It also ran on an **8 GB consumer PC**.

| Closest work | Overlap | What it leaves open |
|---|---|---|
| [AgOS](https://arxiv.org/abs/2612.02758) (NeurIPS 2026 workshop) | RTX 4060 8 GB; 2B agent; 30 tasks, 300 runs per version; control code raised success from 57% to 71% | **No fine-tuning.** Average run took 33 s before the changes. The authors say they cannot separate the effect of memory from other parts |
| [Local agent study](https://arxiv.org/abs/2607.28573) (preprint) | Studies why "local" agents fail | Ran on an **80 GB** A100, on OSWorld; no training |
| [CANDID](https://arxiv.org/abs/2611.24977) | Control code for local agents | Also an **80 GB** A100; no training |
| [Harness Tax](https://arxiv.org/abs/2611.36377) (preprint) | Tests 126 kinds of control code, plus some fine-tuning | Focuses on changing control code, not an 8 GB laptop |
| [Component routing](https://arxiv.org/abs/2610.01787) (preprint) | Compares putting experience in the model or in its notes | Costs are based on an H100 server GPU |
| [cua-speedrun](https://arxiv.org/abs/2609.40284) (preprint) | Standard way to measure agent speed | Virtual machines, not laptop limits |

**Already covered by others:** control code helps small agents; small, good datasets can work; local agents loop or stop early; agents are slow.

**Still open, as far as I found:** measuring control code and fine-tuning **separately and together** for one agent, on real 8 GB hardware, with success, time and memory all reported.

**Updated on 1 January 2027:** after reading the main agent projects, a better question is proposed in [REPO_REVIEW.md](REPO_REVIEW.md). The one below is kept as a record.

> **Sharper question:** On an 8 GB Windows laptop, do control code and a small targeted fine-tune fix *different* mistakes in a 4B agent, and do their gains add up without pushing actions past one second?

| Version | Control code | Fine-tuned |
|---|:---:|:---:|
| A | No | No |
| B | Yes | No |
| C | No | Yes |
| D | Yes | Yes |

**What the published work says we should do**

1. Use about 30 tasks and repeat each several times, as AgOS did. Compare results task by task, because repeats of one task are not independent.
2. Add some Windows Agent Arena tasks, so we are not judged only on tests we made. Whether it runs well on this laptop is not checked.
3. Count steps against a person doing the same task, as OSWorld-Human does.
4. Check the real result with code. Do not trust the agent saying "finished" ([ICSE 2027 paper](https://arxiv.org/abs/2610.29609)).
5. Sort mistakes into types: wrong click, loop, stopped early, pop-up, failed recovery.
6. Choose the main measures and write them down before running anything.

**What could go wrong:** too few tasks; tasks that favour our design; training screens like the test screens; laptop heat; or someone publishing the same idea first, as this area moves weekly.

## 6. Not confirmed

- Whether GUI-Owl-4B can be trained on this laptop.
- GUI-Owl's success on full tasks here. All our tests so far used single screens.
- What the private HeyClicky app can do now.
- How well clicky-windows and ClickyX work.
- Memory use with a browser and other programs open. Only 170 MiB was in use before these tests.
- That nobody has done this study. No search can prove that.
