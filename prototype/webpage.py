"""A hidden Chrome page that the agent can use instead of the real desktop. Used for testing."""
import io, time
from PIL import Image
from desktop import split_keys

KEYS = {'ctrl': 'Control', 'control': 'Control', 'shift': 'Shift', 'alt': 'Alt', 'enter': 'Enter', 'return': 'Enter', 'esc': 'Escape', 'escape': 'Escape', 'tab': 'Tab',
        'space': 'Space', 'backspace': 'Backspace', 'delete': 'Delete', 'del': 'Delete', 'home': 'Home', 'end': 'End', 'pageup': 'PageUp', 'page_up': 'PageUp',
        'pagedown': 'PageDown', 'page_down': 'PageDown', 'left': 'ArrowLeft', 'right': 'ArrowRight', 'up': 'ArrowUp', 'down': 'ArrowDown', 'win': 'Meta', 'cmd': 'Control', 'command': 'Control'}


class WebPage:
    hints = []
    def __init__(self, page): self.p = page; self.w, self.h = page.viewport_size['width'], page.viewport_size['height']; self.at = (0, 0)
    def shot(self): return Image.open(io.BytesIO(self.p.screenshot(caret='initial')))
    def peek(self): return Image.open(io.BytesIO(self.p.screenshot(type='jpeg', quality=50, scale='css')))
    def resume(self): pass
    def taken_over(self): return False

    def do(self, a, check=lambda: None):
        m, k = self.p.mouse, self.p.keyboard; old = self.at
        if a.x is not None: self.at = (min(a.x * self.w, self.w - 1), min(a.y * self.h, self.h - 1))
        if a.kind in ('click', 'double', 'triple'): m.click(*self.at, click_count={'click': 1, 'double': 2, 'triple': 3}[a.kind])
        elif a.kind in ('right', 'middle'): m.click(*self.at, button=a.kind)
        elif a.kind == 'move': m.move(*self.at)
        elif a.kind == 'drag': m.move(*old); m.down(); m.move(*self.at, steps=10); m.up()
        elif a.kind in ('scroll', 'hscroll'):
            m.move(*(self.at if a.x is not None or self.at != (0, 0) else (self.w / 2, self.h / 2))); d = -100 * a.amount
            m.wheel(*((0, d) if a.kind == 'scroll' else (d, 0)))
        elif a.kind == 'type':
            if a.x is not None: m.click(*self.at)
            k.type(a.text)
        elif a.kind == 'key':
            ks = [KEYS.get(str(x).lower(), x if len(str(x)) == 1 else str(x).capitalize()) for x in split_keys(a.keys)]
            try: k.press('+'.join(ks))
            except Exception: pass
        elif a.kind == 'wait': time.sleep(a.amount)
