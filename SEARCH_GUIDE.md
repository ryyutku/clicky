# How I found the models and datasets

Checked 31 December 2026. Follow these steps to repeat the search or find something I missed. Results change daily, so note the date.

## 1. Search by tag, not only by name

Names are unreliable. Tags catch models whose names say nothing about computer use.

- Models, newest first: [computer-use](https://huggingface.co/models?other=computer-use&sort=created), [gui-agent](https://huggingface.co/models?other=gui-agent&sort=created), [gui-grounding](https://huggingface.co/models?other=gui-grounding&sort=created), [cua](https://huggingface.co/models?other=cua&sort=created), [osworld](https://huggingface.co/models?other=osworld&sort=created)
- Datasets: [computer-use](https://huggingface.co/datasets?search=computer-use&sort=downloads), [gui-agent](https://huggingface.co/datasets?search=gui-agent&sort=downloads), [popup](https://huggingface.co/datasets?search=popup&sort=downloads), [screenshot](https://huggingface.co/datasets?search=screenshot&sort=downloads)

Sort by **created** and then by **downloads**. Newest finds fresh work; downloads finds established work.

## 2. Follow the family tree

This finds existing Qwen fine-tunes, and fine-tunes of those fine-tunes.

- [Fine-tunes of Qwen3.5-4B](https://huggingface.co/models?other=base_model:finetune:Qwen/Qwen3.5-4B&sort=downloads)
- [Fine-tunes of Qwen3.5-2B](https://huggingface.co/models?other=base_model:finetune:Qwen/Qwen3.5-2B&sort=downloads)
- [Fine-tunes of Holo-3.1-4B](https://huggingface.co/models?other=base_model:finetune:Hcompany/Holo-3.1-4B&sort=downloads)

Change the model name at the end of the address to follow any other model.

## 3. Work backwards from a dataset

Find a good dataset, then list the models trained on it.

- [Trained on AgentNet](https://huggingface.co/models?dataset=dataset:xlangai/AgentNet)
- [Trained on GroundCUA](https://huggingface.co/models?dataset=dataset:ServiceNow/GroundCUA)

This is how I found Swooplet-Omni-2B, which my name searches had missed.

## 4. Search from PowerShell

Change `popup` to any word. Change `datasets` to `models` to search models.

```powershell
Invoke-RestMethod "https://huggingface.co/api/datasets?search=popup&sort=downloads&limit=20" | ForEach-Object { $_ } | Select-Object id, downloads, createdAt
```

Dataset words I used: computer-use, computer use, gui-agent, gui agent, GUI grounding, cua, web-agent, browser agent, desktop agent, screenshot, trajectories gui, AgentNet, ScaleCUA, aguvis, osworld, cursor, mouse trajectory, popup, captcha, ask_user, human-in-the-loop, handoff, login page, cookie, WaveUI, ShowUI, VideoCUA, ProCUA, GroundCUA, Click-100k, ui-grounding, windows ui, safety computer use, phishing screenshot, MolmoWeb, Fara.

## 5. Check papers and community lists

- [arXiv search: "GUI agent"](https://arxiv.org/search/?query=%22GUI+agent%22&searchtype=all&order=-announced_date_first). Also try "computer use agent", "GUI grounding", and "pop-up" with "agent".
- [Awesome-CUA dataset list](https://github.com/reacher-z/Awesome-CUA/blob/main/docs/datasets.md) listed 278 resources when I checked.
- [OSWorld-Verified results](https://os-world.github.io/). Many small models are missing from leaderboards.

## 6. Filter hard

Open the model or dataset page and answer these questions:

| Question | Reject or be careful if |
|---|---|
| Browser **and** desktop? | The page says Android only, or browser only |
| Fits 8 GB? | The 4-bit model plus its `mmproj` image file is over about 5 GB |
| Does it control the computer, or only find buttons? | Finding buttons ("grounding") is one part of the job |
| Who measured the score? | Only the author, on a tiny private test |
| Same test conditions? | One model used a terminal or more steps |
| Licence? | It is missing, non-commercial or research-only. Check the licences of its training data and teacher too |
| Is it training data or a benchmark? | Never train on data you will use for testing |
| Download size? | Some of these datasets are over 800 GB |

## 7. Confirm at the source

Read the model page, paper and file list yourself. Do not trust a search summary: one told me a dataset had no screenshots when it did.

## What this method can miss

Untagged or private models, pages not in English, and anything published after the date above. I read the leading candidates, not every search result.
