"""Holo GUI tool schemas and their mapping to pyautogui code on the OSWorld VM.

Source of the tool vocabulary (cua22, verified 2026-12-01):
  * hub.hcompany.ai "Your desktop" docs list the visual-mode actions
    (click_desktop, double_click_desktop, write_at_desktop, write_desktop,
    hotkey_desktop, key_down/key_up_desktop, hold_and_tap_key_desktop,
    move_to_desktop, drag_and_drop, scroll_desktop, zoom_desktop, wait_desktop).
  * The function-calling docs give the exact `click` / `answer` schema style
    (`element` + integer `x`/`y` in [0, 1000], `answer.content`).
  * H's published Holo4-27B OSWorld trajectories (HF dataset Hcompany/trajectories)
    show the argument names the model actually emits, e.g.
    click_desktop{element,x,y,button}, write_at_desktop{content,element,x,y,
    overwrite,press_enter}, hotkey_desktop{keys,repeat_count},
    scroll_desktop{element,x,y,direction,scroll_size}, zoom_desktop{x,y,zoom_factor},
    drag_and_drop{description,x1,y1,x2,y2,hold_keys}, update_plan{goals:[{title,status}]},
    and a harness error message listing the full tool set.
H does not publish the JSON schemas themselves, so descriptions/types below are
reconstructed from those sources (see GUESSES in the cua22 report).

Shell/code tools (shell, read_file, view_image, ...) are deliberately absent:
the cua22 baselines are GUI-only.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

COORD_MAX = 1000

# --------------------------------------------------------------------------- schemas


def _fn(name: str, description: str, properties: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


_ELEMENT = {"type": "string", "description": "Detailed description of the target UI element"}
_X = {"type": "integer", "description": "X coordinate as integer in [0, 1000]"}
_Y = {"type": "integer", "description": "Y coordinate as integer in [0, 1000]"}
_BUTTON = {"type": "string", "enum": ["left", "right", "middle"], "description": "Mouse button. Defaults to left."}
_KEY_LIST = {"type": "array", "items": {"type": "string"}}


def build_tools(enable_zoom: bool = True, enable_plan: bool = True) -> List[Dict[str, Any]]:
    """OpenAI-style tool list, in the order H's harness lists them (minus shell tools)."""
    tools: List[Dict[str, Any]] = []
    if enable_plan:
        tools.append(_fn(
            "update_plan",
            "Replace your working plan. Each goal has a title and a status (todo, running or done).",
            {"goals": {"type": "array", "description": "The full plan, in order.", "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Goal with a target state you can verify"},
                    "status": {"type": "string", "description": "One of todo, running, done"},
                },
                "required": ["title", "status"],
            }}},
            ["goals"],
        ))
    tools += [
        _fn("write_desktop", "Type text into the currently focused element without clicking first",
            {"content": {"type": "string", "description": "Content to write"},
             "overwrite": {"type": "boolean", "description": "Select all existing text and delete it before typing. Defaults to false."},
             "press_enter": {"type": "boolean", "description": "Whether to press Enter after typing. Defaults to false."}},
            ["content"]),
        _fn("click_desktop", "Click at (x, y) coordinates",
            {"element": _ELEMENT, "x": _X, "y": _Y, "button": _BUTTON},
            ["element", "x", "y"]),
        _fn("double_click_desktop", "Double-click at (x, y) coordinates",
            {"element": _ELEMENT, "x": _X, "y": _Y},
            ["element", "x", "y"]),
        _fn("write_at_desktop", "Click a field at (x, y), then type text into it",
            {"element": _ELEMENT, "x": _X, "y": _Y,
             "content": {"type": "string", "description": "Content to write"},
             "overwrite": {"type": "boolean", "description": "Select all existing text and delete it before typing. Defaults to false."},
             "press_enter": {"type": "boolean", "description": "Whether to press Enter after typing. Defaults to false."}},
            ["element", "x", "y", "content"]),
        _fn("scroll_desktop", "Scroll at (x, y) coordinates",
            {"element": _ELEMENT, "x": _X, "y": _Y,
             "direction": {"type": "string", "enum": ["up", "down", "left", "right"], "description": "Scroll direction"},
             "scroll_size": {"type": "integer", "description": "Number of mouse-wheel clicks to scroll"}},
            ["element", "x", "y", "direction", "scroll_size"]),
        _fn("move_to_desktop", "Move the mouse to (x, y) coordinates, to reveal hovers or menus",
            {"element": _ELEMENT, "x": _X, "y": _Y},
            ["element", "x", "y"]),
        _fn("drag_to_desktop", "Press the left mouse button at the current pointer position and drag to (x, y)",
            {"element": _ELEMENT, "x": _X, "y": _Y},
            ["element", "x", "y"]),
        _fn("drag_and_drop", "Drag from (x1, y1) to (x2, y2), optionally holding keys",
            {"description": {"type": "string", "description": "What is dragged, from where to where"},
             "x1": _X, "y1": _Y, "x2": _X, "y2": _Y,
             "hold_keys": {"type": ["array", "null"], "items": {"type": "string"}, "description": "Keys to hold during the drag, or null"}},
            ["description", "x1", "y1", "x2", "y2"]),
        _fn("key_down_desktop", "Press a key down and hold it", {"key": {"type": "string", "description": "Key name"}}, ["key"]),
        _fn("key_up_desktop", "Release a held key", {"key": {"type": "string", "description": "Key name"}}, ["key"]),
        _fn("hotkey_desktop", "Press up to five keys at once, like a shortcut",
            {"keys": dict(_KEY_LIST, description="Keys pressed together, e.g. [\"ctrl\", \"s\"]"),
             "repeat_count": {"type": "integer", "description": "How many times to press the combination. Defaults to 1."}},
            ["keys"]),
        _fn("hold_and_tap_key_desktop", "Hold keys while tapping others in sequence",
            {"hold_keys": dict(_KEY_LIST, description="Keys held down for the whole sequence"),
             "tap_keys": dict(_KEY_LIST, description="Keys tapped one after another while holding")},
            ["hold_keys", "tap_keys"]),
        _fn("mouse_down_desktop", "Press a mouse button down at the current pointer position", {"button": _BUTTON}, []),
        _fn("mouse_up_desktop", "Release a mouse button at the current pointer position", {"button": _BUTTON}, []),
        _fn("wait_desktop", "Pause for the screen to settle",
            {"seconds": {"type": "number", "description": "Seconds to wait, up to 60"}}, ["seconds"]),
    ]
    if enable_zoom:
        tools.append(_fn(
            "zoom_desktop",
            "Zoom into a region of the latest screenshot around (x, y). The zoomed image is read-only; "
            "pointer coordinates always refer to the full screen",
            {"x": _X, "y": _Y, "zoom_factor": {"type": "number", "description": "Magnification, e.g. 2 to 5"}},
            ["x", "y", "zoom_factor"]))
    tools.append(_fn("answer", "Provide a final answer",
                     {"content": {"type": "string", "description": "The answer content"}}, ["content"]))
    return tools


# --------------------------------------------------------------------------- keys

# pyautogui KEY_NAMES (Linux-relevant subset); mirrors H's hai_drivers Key literal.
PYAUTOGUI_KEYS = set(
    ["\t", "\n", "\r", " ", "!", '"', "#", "$", "%", "&", "'", "(", ")", "*", "+", ",", "-", ".", "/",
     "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":", ";", "<", "=", ">", "?", "@", "[", "\\", "]",
     "^", "_", "`", "{", "|", "}", "~"]
    + [chr(c) for c in range(ord("a"), ord("z") + 1)]
    + ["accept", "add", "alt", "altleft", "altright", "apps", "backspace", "browserback", "browserfavorites",
       "browserforward", "browserhome", "browserrefresh", "browsersearch", "browserstop", "capslock", "clear",
       "convert", "ctrl", "ctrlleft", "ctrlright", "decimal", "del", "delete", "divide", "down", "end", "enter",
       "esc", "escape", "execute", "final", "fn", "help", "home", "insert", "left", "modechange", "multiply",
       "nexttrack", "nonconvert", "num0", "num1", "num2", "num3", "num4", "num5", "num6", "num7", "num8", "num9",
       "numlock", "pagedown", "pageup", "pause", "pgdn", "pgup", "playpause", "prevtrack", "print", "printscreen",
       "prntscrn", "prtsc", "prtscr", "return", "right", "scrolllock", "select", "separator", "shift", "shiftleft",
       "shiftright", "sleep", "space", "stop", "subtract", "tab", "up", "volumedown", "volumemute", "volumeup",
       "win", "winleft", "winright"]
    + [f"f{i}" for i in range(1, 25)]
)

KEY_ALIASES = {
    "control": "ctrl", "ctl": "ctrl", "lctrl": "ctrlleft", "rctrl": "ctrlright",
    "cmd": "winleft", "command": "winleft", "super": "winleft", "meta": "winleft", "win": "winleft",
    "windows": "winleft", "os": "winleft", "super_l": "winleft", "super_r": "winright",
    "option": "alt", "alt_l": "altleft", "alt_r": "altright", "shift_l": "shiftleft", "shift_r": "shiftright",
    "control_l": "ctrlleft", "control_r": "ctrlright",
    "escape": "esc", "return": "enter", "ret": "enter", "kp_enter": "enter",
    "arrowup": "up", "arrowdown": "down", "arrowleft": "left", "arrowright": "right",
    "arrow_up": "up", "arrow_down": "down", "arrow_left": "left", "arrow_right": "right",
    "up_arrow": "up", "down_arrow": "down", "left_arrow": "left", "right_arrow": "right",
    "page_up": "pageup", "page_down": "pagedown", "prior": "pageup", "next": "pagedown",
    "del": "delete", "ins": "insert", "back_space": "backspace", "bksp": "backspace",
    "spacebar": "space", "caps_lock": "capslock", "num_lock": "numlock", "scroll_lock": "scrolllock",
    "print_screen": "printscreen", "menu": "apps",
    "minus": "-", "hyphen": "-", "plus": "+", "equal": "=", "equals": "=", "comma": ",", "period": ".",
    "dot": ".", "slash": "/", "backslash": "\\", "semicolon": ";", "colon": ":", "apostrophe": "'",
    "quote": "'", "quotedbl": '"', "grave": "`", "backtick": "`", "backquote": "`", "tilde": "~",
    "bracketleft": "[", "leftbracket": "[", "bracketright": "]", "rightbracket": "]",
    "braceleft": "{", "braceright": "}", "parenleft": "(", "parenright": ")", "less": "<", "greater": ">",
    "question": "?", "exclam": "!", "at": "@", "numbersign": "#", "dollar": "$", "percent": "%",
    "asciicircum": "^", "ampersand": "&", "asterisk": "*", "underscore": "_", "bar": "|",
}


class ToolError(Exception):
    """A tool call the harness cannot execute (sent back to the model as an <error> tool result)."""


def normalize_key(raw: Any) -> str:
    if not isinstance(raw, str) or raw == "":
        raise ToolError(f"Invalid key {raw!r}: keys are non-empty strings such as \"ctrl\", \"a\", \"enter\".")
    key = raw if len(raw) == 1 else raw.strip()
    if len(key) == 1:
        # Single characters stay literal, but letters are lowercased so that a
        # hotkey like ["ctrl", "S"] does not silently add Shift.
        key = key.lower() if key.isalpha() else key
    else:
        low = key.lower().replace(" ", "")
        key = KEY_ALIASES.get(low, low)
    if key not in PYAUTOGUI_KEYS:
        raise ToolError(f"Unknown key {raw!r}.")
    return key


def normalize_keys(raw: Any, max_keys: Optional[int] = None) -> List[str]:
    if isinstance(raw, str):
        # Tolerate "ctrl+a" or a single key passed as a string.
        raw = [k for k in raw.split("+")] if "+" in raw and len(raw) > 1 else [raw]
    if not isinstance(raw, list) or not raw:
        raise ToolError("`keys` must be a non-empty list of key names, e.g. [\"ctrl\", \"a\"].")
    keys = [normalize_key(k) for k in raw]
    if max_keys is not None and len(keys) > max_keys:
        raise ToolError(f"At most {max_keys} keys can be pressed at once.")
    return keys


# --------------------------------------------------------------------------- coordinates


def to_pixels(x: Any, y: Any, width: int, height: int) -> Tuple[int, int]:
    """H's documented scaling: abs = int(x / 1000 * screenshot.width), origin top-left.

    Values are clamped to the [0, 1000] grid and to the last pixel so a 1000 never
    lands one pixel off-screen.
    """
    xi, yi = _as_int(x, "x"), _as_int(y, "y")
    xi = min(max(xi, 0), COORD_MAX)
    yi = min(max(yi, 0), COORD_MAX)
    px = min(int((xi / COORD_MAX) * width), width - 1)
    py = min(int((yi / COORD_MAX) * height), height - 1)
    return px, py


def _as_int(v: Any, name: str) -> int:
    if isinstance(v, bool):
        raise ToolError(f"`{name}` must be an integer in [0, 1000].")
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v == v:
        return int(round(v))
    if isinstance(v, str):
        try:
            return int(round(float(v.strip())))
        except ValueError:
            pass
    raise ToolError(f"`{name}` must be an integer in [0, 1000], got {v!r}.")


def _as_bool(v: Any, name: str, default: bool = False) -> bool:
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v.strip().lower() in ("true", "false"):
        return v.strip().lower() == "true"
    if isinstance(v, int) and v in (0, 1):
        return bool(v)
    raise ToolError(f"`{name}` must be a boolean (true/false).")


def _as_number(v: Any, name: str) -> float:
    if isinstance(v, bool):
        raise ToolError(f"`{name}` must be a number.")
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.strip())
        except ValueError:
            pass
    raise ToolError(f"`{name}` must be a number, got {v!r}.")


def _button(v: Any) -> str:
    if v is None:
        return "left"
    if v in ("left", "right", "middle"):
        return v
    raise ToolError("`button` must be one of left, right, middle.")


def _require(args: Dict[str, Any], *names: str) -> None:
    missing = [n for n in names if n not in args]
    if missing:
        raise ToolError("Missing required parameter(s): " + ", ".join(missing) + ".")


# --------------------------------------------------------------------------- typing


def py(s: str) -> str:
    """Python literal for generated code (json-escaped, safe inside python -c)."""
    return json.dumps(s, ensure_ascii=False)


def type_text_code(text: str) -> List[str]:
    """Code lines that type `text` exactly.

    ASCII goes through pyautogui.write; newlines/tabs become key presses; any other
    character goes through `xdotool type` (pyautogui cannot type non-ASCII on X11).
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines: List[str] = []
    buf = ""

    def flush() -> None:
        nonlocal buf
        if buf:
            lines.append(f"pyautogui.write({py(buf)}, interval=0.01)")
            buf = ""

    uni = ""

    def flush_uni() -> None:
        nonlocal uni
        if uni:
            lines.append(
                "import subprocess; subprocess.run(['xdotool', 'type', '--delay', '20', '--', "
                f"{py(uni)}], check=False)")
            uni = ""

    for ch in text:
        if ch == "\n":
            flush(); flush_uni(); lines.append("pyautogui.press('enter')")
        elif ch == "\t":
            flush(); flush_uni(); lines.append("pyautogui.press('tab')")
        elif 32 <= ord(ch) < 127:
            flush_uni(); buf += ch
        else:
            flush(); uni += ch
    flush(); flush_uni()
    return lines


# --------------------------------------------------------------------------- mapping

GUI_TOOLS = {
    "click_desktop", "double_click_desktop", "write_at_desktop", "write_desktop", "scroll_desktop",
    "move_to_desktop", "drag_to_desktop", "drag_and_drop", "key_down_desktop", "key_up_desktop",
    "hotkey_desktop", "hold_and_tap_key_desktop", "mouse_down_desktop", "mouse_up_desktop", "wait_desktop",
}
HARNESS_TOOLS = {"update_plan", "zoom_desktop", "answer"}
MAX_WAIT_S = 60.0
MAX_REPEAT = 50


def action_to_pyautogui(name: str, args: Dict[str, Any], width: int, height: int) -> str:
    """Translate one GUI tool call into a pyautogui script for DesktopEnv.step.

    Raises ToolError for unknown tools or invalid arguments. Harness-side tools
    (answer, update_plan, zoom_desktop) are not handled here.
    """
    if not isinstance(args, dict):
        raise ToolError("Arguments must be a JSON object.")
    a = args
    if name == "click_desktop":
        _require(a, "x", "y")
        x, y = to_pixels(a["x"], a["y"], width, height)
        return f"pyautogui.click({x}, {y}, button={py(_button(a.get('button')))})"
    if name == "double_click_desktop":
        _require(a, "x", "y")
        x, y = to_pixels(a["x"], a["y"], width, height)
        return f"pyautogui.doubleClick({x}, {y})"
    if name in ("write_at_desktop", "write_desktop"):
        _require(a, "content")
        content = a["content"]
        if not isinstance(content, str):
            content = json.dumps(content) if not isinstance(content, (int, float)) else str(content)
        overwrite = _as_bool(a.get("overwrite"), "overwrite")
        press_enter = _as_bool(a.get("press_enter"), "press_enter")
        lines = []
        if name == "write_at_desktop":
            _require(a, "x", "y")
            x, y = to_pixels(a["x"], a["y"], width, height)
            lines += [f"pyautogui.click({x}, {y})", "time.sleep(0.3)"]
        if overwrite:
            lines += ["pyautogui.hotkey('ctrl', 'a')", "pyautogui.press('backspace')"]
        lines += type_text_code(content)
        if press_enter:
            lines.append("pyautogui.press('enter')")
        return "\n".join(lines)
    if name == "scroll_desktop":
        _require(a, "x", "y", "direction", "scroll_size")
        x, y = to_pixels(a["x"], a["y"], width, height)
        n = _as_int(a["scroll_size"], "scroll_size")
        if n < 0:
            raise ToolError("`scroll_size` must be a positive number of wheel clicks.")
        d = a["direction"]
        if d == "up":
            return f"pyautogui.moveTo({x}, {y})\npyautogui.scroll({n})"
        if d == "down":
            return f"pyautogui.moveTo({x}, {y})\npyautogui.scroll({-n})"
        if d == "left":
            return f"pyautogui.moveTo({x}, {y})\npyautogui.hscroll({-n})"
        if d == "right":
            return f"pyautogui.moveTo({x}, {y})\npyautogui.hscroll({n})"
        raise ToolError("`direction` must be one of up, down, left, right.")
    if name == "move_to_desktop":
        _require(a, "x", "y")
        x, y = to_pixels(a["x"], a["y"], width, height)
        return f"pyautogui.moveTo({x}, {y})"
    if name == "drag_to_desktop":
        _require(a, "x", "y")
        x, y = to_pixels(a["x"], a["y"], width, height)
        return f"pyautogui.mouseDown(button='left')\npyautogui.moveTo({x}, {y}, duration=0.5)\npyautogui.mouseUp(button='left')"
    if name == "drag_and_drop":
        _require(a, "x1", "y1", "x2", "y2")
        x1, y1 = to_pixels(a["x1"], a["y1"], width, height)
        x2, y2 = to_pixels(a["x2"], a["y2"], width, height)
        hold = a.get("hold_keys")
        hold_keys = normalize_keys(hold) if hold not in (None, [], "") else []
        lines = [f"pyautogui.keyDown({py(k)})" for k in hold_keys]
        lines += [f"pyautogui.moveTo({x1}, {y1})", "pyautogui.mouseDown(button='left')",
                  f"pyautogui.moveTo({x2}, {y2}, duration=0.5)", "pyautogui.mouseUp(button='left')"]
        lines += [f"pyautogui.keyUp({py(k)})" for k in reversed(hold_keys)]
        return "\n".join(lines)
    if name == "key_down_desktop":
        _require(a, "key")
        return f"pyautogui.keyDown({py(normalize_key(a['key']))})"
    if name == "key_up_desktop":
        _require(a, "key")
        return f"pyautogui.keyUp({py(normalize_key(a['key']))})"
    if name == "hotkey_desktop":
        _require(a, "keys")
        keys = normalize_keys(a["keys"], max_keys=5)
        rep = _as_int(a.get("repeat_count", 1), "repeat_count") if a.get("repeat_count") is not None else 1
        if rep < 1 or rep > MAX_REPEAT:
            raise ToolError(f"`repeat_count` must be between 1 and {MAX_REPEAT}.")
        one = (f"pyautogui.press({py(keys[0])})" if len(keys) == 1
               else "pyautogui.hotkey(" + ", ".join(py(k) for k in keys) + ")")
        return "\n".join([one] * rep)
    if name == "hold_and_tap_key_desktop":
        _require(a, "hold_keys", "tap_keys")
        hold = normalize_keys(a["hold_keys"])
        taps = normalize_keys(a["tap_keys"])
        lines = [f"pyautogui.keyDown({py(k)})" for k in hold]
        lines += [f"pyautogui.press({py(k)})" for k in taps]
        lines += [f"pyautogui.keyUp({py(k)})" for k in reversed(hold)]
        return "\n".join(lines)
    if name == "mouse_down_desktop":
        return f"pyautogui.mouseDown(button={py(_button(a.get('button')))})"
    if name == "mouse_up_desktop":
        return f"pyautogui.mouseUp(button={py(_button(a.get('button')))})"
    if name == "wait_desktop":
        _require(a, "seconds")
        s = _as_number(a["seconds"], "seconds")
        if s < 0:
            raise ToolError("`seconds` must be >= 0.")
        return f"time.sleep({min(s, MAX_WAIT_S)})"
    raise ToolError(f"Tool {name} not found.")


INFEASIBLE_MARKER = "[TASK=INFEASIBLE]"


def answer_to_terminal(content: Any, rule: str = "h_marker") -> str:
    """Map an `answer` call to OSWorld's terminal action ("DONE" or "FAIL").

    rule="h_marker" (default): H's own OSWorld harness rule, seen in its system prompt
      and in the published Holo4 OSWorld trajectories -- an answer whose last
      non-empty line is exactly `[TASK=INFEASIBLE]` declares infeasibility (FAIL);
      anything else is DONE.
    rule="h_marker_anywhere": the marker anywhere in the answer counts.
    rule="never": every answer is DONE (no infeasibility path).
    """
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    if rule == "never":
        return "DONE"
    if rule == "h_marker_anywhere":
        return "FAIL" if INFEASIBLE_MARKER in text else "DONE"
    if rule == "h_marker":
        lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
        return "FAIL" if lines and lines[-1] == INFEASIBLE_MARKER else "DONE"
    raise ValueError(f"unknown infeasible rule {rule!r}")


def render_plan(goals: Any) -> str:
    if not isinstance(goals, list) or not goals:
        raise ToolError("`goals` must be a non-empty list of {title, status} objects.")
    out = []
    for i, g in enumerate(goals, 1):
        if not isinstance(g, dict) or "title" not in g:
            raise ToolError("Each goal needs a `title` and a `status`.")
        out.append(f"{i}. {g.get('title')} [{g.get('status', 'todo')}]")
    return "\n".join(out)
