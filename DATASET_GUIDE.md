# Choosing training data for GUI-Owl-1.5-4B

Checked on 31 December 2026.

## Must have (reject a dataset that fails one)

1. **Picture + instruction + correct action.** A picture with a caption is not enough.
2. **Exact position.** Ideally the button's box, not only a click point. Coordinates must convert to GUI-Owl's 0-1000 scale.
3. **Desktop or browser screens.** No phone-only data. Windows is the priority.
4. **A licence that allows training**, and sharing the model if it will be published. "None listed" does not mean free to use.
5. **No overlap with the tests.** Never train on PopupBench or our 40 benchmark screens.
6. **Correct answers.** Check 100 random examples by eye. Reject or clean the set if more than about 5 are wrong. (These numbers are a working rule, not a published standard.)

## Should have

7. **The skills GUI-Owl lacks:** choosing the right button in pop-ups, clicking a box before typing, small buttons.
8. **More than clicks:** typing, scrolling, keys and "finished".
9. **Variety:** many apps and sites, light and dark, different screen sizes.
10. **Look-alikes:** "Save" beside "Don't save", with instructions that need each one.
11. **No private information** in the screenshots.
12. **A manageable size.** A few thousand good examples suit this laptop better than hundreds of gigabytes.

## Candidates

| Dataset | Good for | Problem | Licence | Verdict |
|---|---|---|---|---|
| [FlashCUA-GUI-RIL](https://huggingface.co/datasets/fengye404/FlashCUA-GUI-RIL-Dataset) (16,879) | Boxes on click examples, short action-only answers, all action types, 1280 x 736, Windows, web, Mac and Linux | 73% single clicks. 6,845 examples come from sources including WaveUI and ShowUI, which list no licence | Apache 2.0 stated | **Main set**, after a quality check |
| [GroundCUA](https://huggingface.co/datasets/ServiceNow/GroundCUA) | Exact boxes across 87 programs; small buttons | Labels elements, not tasks. Some labels are poor: the first row is an element called "cursor" | MIT | **Small sample** |
| [AgentNet](https://huggingface.co/datasets/xlangai/AgentNet) | Real human tasks on Windows, Mac and Ubuntu | About 200 GB; some already in the FlashCUA set | MIT | Later, if needed |
| [GUI-360](https://huggingface.co/datasets/vyokky/GUI-360) | Windows Office, over 1.2 million steps | Only Word, Excel and PowerPoint | MIT | Later, if needed |
| [CUA Fresh Blue](https://huggingface.co/datasets/FlymoonCUAI/cua-fresh-blue) (33,772 steps, 999 tasks, 67.9 GB) | Airline booking including **seat selection**; boxes and click points; one version in Qwen3-VL chat format | Appears to be one booking flow, so it may teach one site. Only 26 downloads; quality unchecked | MIT | **Small sample** for booking |
| [WebChain](https://huggingface.co/datasets/webagentlab/webchain) (31,675 tasks) | Full human tasks on live websites, with boxes and coordinates | 722 GB in total; the SFT copy is about 193 GB in 48 parts, so about 4 GB a part | CC BY 4.0 | **One part** for multi-step web tasks |
| [Multimodal-Mind2Web](https://huggingface.co/datasets/osunlp/Multimodal-Mind2Web) (7,775 training steps, 27 GB) | Well-known multi-step web tasks | Browser only. The card warns some training pictures are badly rendered | OpenRAIL | Backup to WebChain |
| [VideoCUA](https://huggingface.co/datasets/ServiceNow/VideoCUA) (about 10,000 tasks, 26 GB) | Real mouse movement and clicks in 87 desktop programs | Video, so it needs converting | MIT | Later: desktop tasks and human-like mouse movement |
| [PSAI computer use](https://huggingface.co/datasets/anaisleila/computer-use-data-psai) (3,167 tasks) | Human browser and computer tasks | Only 1,349 tasks have screenshots; card says 49 GB, repository holds 182 GB | MIT | Later |
| [OS-Atlas](https://huggingface.co/datasets/OS-Copilot/OS-Atlas-data) (816 GB in total) | Boxes for elements on desktop, web and mobile | Finds elements only, no tasks; take the desktop folder only | Apache 2.0 | Alternative to GroundCUA |
| [ScaleCUA](https://huggingface.co/datasets/OpenGVLab/ScaleCUA-Data) (1.48 TB) | Six systems including Windows and web | Far too large; no licence tag on the page | None listed | Skip for now |
| [computer-use-large](https://huggingface.co/datasets/markov-ai/computer-use-large) (854 GB) | 48,478 screen recordings | Card lists no click labels | CC BY 4.0 | Skip |
| [cookie-banners](https://huggingface.co/datasets/convexworks/cookie-banners) (33,906 rows) | Real cookie notices with button names | The row seen had no button positions, so not ready to use | CC BY 4.0 | Ideas for our own screens |
| [MolmoWeb-HumanTrajs](https://huggingface.co/datasets/allenai/MolmoWeb-HumanTrajs) | Real browsing | 183 GB, browser only | None listed | Skip |
| [PopupBench](https://huggingface.co/datasets/Chanhur/Popupbench) | Pop-ups | It is our test | None listed | **Never train on it** |

No public set was found that covers pop-up choices with exact answers on both Windows and web, apart from PopupBench. We need to build that part.

## How to find more

These sites are called **dataset repositories** (or dataset hubs). Labelled examples for this job are usually called **GUI agent**, **computer-use** or **GUI grounding** datasets.

- **Where:** [Hugging Face](https://huggingface.co/datasets) first, then [Kaggle](https://www.kaggle.com/datasets), [Zenodo](https://zenodo.org), [Roboflow Universe](https://universe.roboflow.com), [Google Dataset Search](https://datasetsearch.research.google.com), GitHub and arXiv papers.
- **Full tasks:** `computer use`, `GUI agent trajectories`, `web agent`, `web navigation`, `human demonstrations`
- **Finding buttons:** `GUI grounding`, `UI grounding`, `screenshot bounding box`
- **By platform:** add `Windows`, `desktop` or `browser`; avoid `Android` and `mobile`
- **Reading names:** `trajectory` = a whole task; `grounding` = where something is; `SFT` = ready for fine-tuning; `benchmark`/`eval` = a test, so do not train on it
- **Trick:** open a good model's page or paper and see which datasets trained it.

On each page check, in order: licence, one example row, click positions, total size, whether part can be downloaded, who made it.

## Suggested first mix (about 5,000)

| Part | Examples |
|---|---:|
| FlashCUA set: Windows and web, all action types, using rows with a clear licence first | 3,000 |
| Our own pop-ups, including look-alike pairs | 1,000 |
| Our own text boxes: click first, then type | 500 |
| GroundCUA small buttons, cleaned | 500 |

Keep 10% aside for checking progress, split by app or website, not by picture. These amounts are a starting guess; the short trial should decide the final mix.

## Not confirmed

- Quality of the FlashCUA set. The online viewer blocked a proper sample (2 of 124 requested rows loaded), so nothing above vouches for its answers. It needs the 1.6 GB download and the 100-example check.
- Whether a 4B model of this kind trains on 8 GB. No source found gives a figure. A short trial must settle it. Training needs the full-size GUI-Owl files (MIT licence), not the compressed ones here.
