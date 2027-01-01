# Clicky prototype

A small HeyClicky-style helper for Windows. It runs on this laptop with GUI-Owl-1.5-4B; screenshots are not sent anywhere.

## Use it

1. Double-click `start.bat`. A glowing red arrow appears beside the mouse.
2. Give it a task in any of these ways:
   - Push the mouse to the **top middle of the screen** and the panel drops down.
   - Press **Ctrl+Alt+K** to open the panel ready for typing.
   - **Hold Ctrl+Alt** and talk, then let go.
   - Say **"Clicky, open Notepad"**, or say "Clicky" and wait for "Yes?".
3. In the panel, **Enter** does the task and **Ctrl+Enter** only shows you where. When speaking, start with "show me" or "where" to be shown.
4. **To stop it:** move the mouse, press Ctrl+Alt+K, or say "Clicky, stop".

Drag the top of the panel to move it, and double-click there to put it back. The gear turns off spoken replies, the wake word and saved screenshots.

For a sequence, use "then": *open Notepad, then type "hello", then save it*. Put exact text in quotation marks. Each part runs separately and is ticked off in the panel.

## Voice and privacy

- Speech is turned into text on this laptop by Whisper (`base.en`). Sound is not saved or sent anywhere. The words of a task are kept in `runs/`.
- With the wake word on, the microphone stays open. Turn it off in the gear and the microphone opens only while you hold Ctrl+Alt, or when it asks you something.
- Anyone, or any video, that says "Clicky, ..." can start a task.
- HeyClicky also uses Ctrl+Alt to talk. Close it first, or both will listen.

## Swap models

In `config.yaml`, change the name under `roles`. `act` and `show` can use different models.

| New model | What to do |
|---|---|
| Same reply format as GUI-Owl or Qwen3-VL | Add it under `models` in `config.yaml` |
| Different reply format | Also write a small adapter in `models.py` that turns its reply into an `Action`, and list it in `ADAPTERS` |

Models can be GGUF files that we start with llama.cpp (`server: llama_cpp`) or anything on an OpenAI-style server such as Ollama (`server: openai`). With `server: openai`, screenshots go to whatever address is in `url`.

## Files

| File | Job |
|---|---|
| `buddy.py` | Panel, glowing cursor and hotkeys |
| `voice.py` | Wake word, speech to text and spoken replies |
| `agent.py` | The loop, and the rules for knowing when to stop |
| `models.py` | Model adapters and servers |
| `desktop.py` | Real mouse, keyboard and screenshots |
| `webpage.py` | Hidden browser used instead of the desktop in tests |
| `test_everyday.py`, `everyday/` | 28 everyday tasks with automatic checks |
| `check_pages.py`, `check_again.py`, `check_buddy.py` | Checks of the test pages and the app itself |

Results are in [RESULTS.md](RESULTS.md).

## Be careful

- It can click the wrong thing and say it finished when it did not. Watch it, and don't use it for payments or anything you can't undo.
- If it is about to pay or delete something you did not mention, it asks first. This check reads the model's own description of its step, so it can miss things. It does not work with `explain: false`.
- It leaves "are you human" checks to you, and asks for passwords you did not give it.
- The check that asks before paying or deleting, and the one for CAPTCHAs, both read the model's own words. They can miss.
- `runs/` keeps a screenshot of every step, including anything private on screen. Delete the folder whenever you like, or set `save_screenshots: false`.
- It sees the main monitor only, and cannot control programs running as administrator.
