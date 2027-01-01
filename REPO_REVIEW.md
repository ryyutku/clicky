# What existing agent projects do, and what they leave open

Checked on 1 January 2027. I read the public pages, relevant code and the most discussed issues. I did not install or run these projects, except GUI-Owl's model, which we already test here.

## 1. The projects you listed

| Project | Status | What it does well | Limitation for a normal 8 GB Windows laptop |
|---|---|---|---|
| [Agent S](https://github.com/simular-ai/Agent-S) | Very active, Apache 2.0 | **Closest competitor:** has a Windows app and local models through Ollama | Its best published scores use large or cloud models. Its local Windows modes still list checks to do, including "measure memory and disk". I found no success rate for local mode on 8 GB |
| Agent S2 (inside Agent S) | Replaced by S3 and S4 | Splits planning from finding buttons | S3 also uses separate models for reviewing and clicking, and keeps up to 8 screenshots |
| [GUI-Owl / Mobile-Agent](https://github.com/X-PLUG/MobileAgent) | Active, MIT | Our model. Official 4B scores: 48.2 on OSWorld-Verified, **29.4 on Windows Agent Arena** | Its computer script always waits 2 s after each step, sends up to 4 old screenshots, has no check for loops, and stops after its step limit |
| [UI-TARS](https://github.com/bytedance/UI-TARS) | **Archived** | Influential 7B model | Users report wrong click positions when compressed; the team [advises against compressed versions](https://github.com/bytedance/UI-TARS/issues/141) |
| UI-TARS Desktop | **The link now gives "not found"** | Was a full desktop app | Could not be reviewed. Only unofficial copies were found. I would not install those |
| [Qwen3-VL](https://github.com/QwenLM/Qwen3-VL) | No code update since January 2026 | The base GUI-Owl is built on | A general model, not an agent |
| [ShowUI](https://github.com/showlab/ShowUI) | Last update April 2026, Apache 2.0 | Small 2B model with training code | One user said it [lost its ability to find buttons after compression](https://github.com/showlab/ShowUI/issues/61) and suspected their own conversion |
| [OmniParser](https://github.com/microsoft/OmniParser) | Active | Turns a screenshot into a list of buttons | An extra step before the agent. One user saw [about 18 GB of GPU memory](https://github.com/microsoft/OmniParser/issues/31) in an early version; this may have improved |
| [OSWorld](https://github.com/xlang-ai/OSWorld) | Active, Apache 2.0 | The standard test | Mostly Ubuntu, in a virtual machine |
| [OSWorld 2.0](https://github.com/xlang-ai/OSWorld-V2) | Active, Apache 2.0 | Long, hard tasks | Too hard for now: Agent S4 reports 21.3% with a **27B** model |
| [Windows Agent Arena](https://github.com/microsoft/WindowsAgentArena) | Active, MIT | Real Windows tasks, checked by code | Its Windows virtual machine uses 8 GB RAM, 8 processor cores and about 30 GB of disk by default. This laptop has 15.3 GB RAM, so it will be tight |
| [BrowserGym](https://github.com/ServiceNow/BrowserGym) and [AgentLab](https://github.com/ServiceNow/AgentLab) | Active | Ready-made web tests. MiniWoB runs from plain local files | Browser only |

## 2. Three shared weaknesses

### A. Waiting can take longer than thinking

| Project | Pause after an action |
|---|---|
| GUI-Owl computer script | 2 s, always |
| Windows Agent Arena | 3 s by default |
| OSWorld scripts | 0 to 10 s, depending on the script |
| Agent S3 | 1 s |

GUI-Owl needs about 0.5 to 0.8 s here, so a 2 s pause would be most of each step. **Just removing the pause is risky:** [one study](https://arxiv.org/abs/2610.39282) found that 17% of planned clicks became wrong in the first second after a page opened.

**This is not a new gap by itself.** [EchoCUA](https://arxiv.org/abs/2612.47105) (29 December 2026) already waits until the screen settles and cuts task time by 39.7% to 53.8%. We should use this idea and credit it.

### B. Remembering screenshots is expensive

Measured here on GUI-Owl 4-bit, RTX 5050 Laptop, 960-wide pictures, 16,384 context, short replies. Middle of six requests, model time only. Script: `benchmark/loop_cost_test.py`; data: `benchmark/results/diagnostic/loop_cost.json`.

| Earlier screenshots kept | Dropping the oldest each step | Keeping the start unchanged |
|---:|---:|---:|
| 0 | **0.54 s** | - |
| 1 | 0.70 s | 0.70 s |
| 3 | 1.19 s | 0.88 s |
| 7 | **2.78 s** | 1.38 s |

- **Corrected later on 1 January 2027:** this table covers speed on simple clicks only. In our whole-task tests, keeping 1 old screenshot finished 12 of 20 tasks, against 15 with 4, so remembering less is probably not the answer. Reusing the start of the request is. See [ARCHITECTURE.md](ARCHITECTURE.md).
- Agent S3 keeps up to 8 and GUI-Owl's script up to 4 old ones. Those limits suit larger GPUs.
- Agent S gives local models a 32,768 context. On this laptop that size slowed **GUI-Owl** badly (5.74 s against 0.93 s). Agent S uses other models by default, so this may not apply to them.
- Simple click requests only. Accuracy with each amount of history was **not** tested.

### C. Published scores rarely match what people run at home

Scores usually come from full-size models on server GPUs. People at home run **compressed** models. Users of UI-TARS and ShowUI reported worse clicking after compression. I found no full-task score for the 4-bit GUI-Owl-4B that fits this laptop.

## 3. The better gap

Agent S already offers a local agent app, EchoCUA already shortens waiting, [AgOS](https://arxiv.org/abs/2612.02758) already tested an 8 GB PC, and [one preprint](https://arxiv.org/abs/2607.28573) studied history length on an 80 GB GPU. So "a fast local agent" is not enough.

**What I did not find:** a study of how a compressed agent should divide a fixed 8 GB and a fixed time per step between **remembering, waiting, checking and training**.

> **Research question:** On an 8 GB Windows laptop, what is the best way for a compressed 4B agent to spend its limited memory and time: remembering more screenshots, checking its actions, or being fine-tuned?

Why this is better:

- It is useful to ordinary people, not only labs.
- Every possible answer is useful, including "fine-tuning did not help".
- We already have first measurements showing the trade-off is real.
- It keeps the earlier four-version plan (basic, control code, fine-tuned, both) and adds history length.

**Suggested tests**

1. Basic agent with 0, 1, 3 and 7 old screenshots: success, time and memory.
2. Take the best, then add: waiting until the screen settles, checking each action, loop detection.
3. Fine-tune, and repeat with and without the control code.
4. About 30 tasks, several repeats, with Windows Agent Arena tasks if they run here, plus MiniWoB and our own theatre site.
5. Count a step as **everything**: screenshot, model, mouse, waiting and checking. Our "under one second" has so far meant model time only.

**Ideas to reuse, with credit:** EchoCUA's settling check, GUI-Owl's action format, AgentLab's experiment records, and Windows' own control information as used by [UFO2](https://arxiv.org/abs/2504.14603).

## 4. Not confirmed

- That nobody has done this. New papers appear weekly; the EchoCUA paper is three days old.
- How well Agent S works locally on this laptop. **Testing it as a comparison would make the research much stronger.**
- Whether Windows Agent Arena runs here beside the model.
- How much fewer screenshots hurt success. One run with 1 old screenshot finished 12 of 20 tasks, against 15 with 4 (`prototype/RESULTS.md`).
