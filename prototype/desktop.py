"""The real Windows desktop: takes screenshots and moves the real mouse and keyboard. Main monitor only."""
import ctypes, time
from ctypes import wintypes as W
from PIL import ImageGrab

u = ctypes.WinDLL('user32', use_last_error=True)
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)      # work in real pixels, whatever the display scaling is
except OSError: pass

VK = {'ctrl': 0x11, 'control': 0x11, 'shift': 0x10, 'alt': 0x12, 'option': 0x12, 'win': 0x5B, 'winleft': 0x5B, 'windows': 0x5B, 'super': 0x5B, 'meta': 0x5B,   # the model sometimes answers with Mac keys, so cmd means ctrl
      'cmd': 0x11, 'command': 0x11, 'enter': 0x0D, 'return': 0x0D, 'tab': 9, 'esc': 0x1B, 'escape': 0x1B, 'space': 0x20, ' ': 0x20, 'backspace': 8,
      'delete': 0x2E, 'del': 0x2E, 'insert': 0x2D, 'home': 0x24, 'end': 0x23, 'pageup': 0x21, 'page_up': 0x21, 'pagedown': 0x22, 'page_down': 0x22,
      'left': 0x25, 'up': 0x26, 'right': 0x27, 'down': 0x28, 'printscreen': 0x2C, 'capslock': 0x14, **{f'f{i}': 0x6F + i for i in range(1, 13)}}
EXTENDED = {0x5B, 0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28}


class _Mouse(ctypes.Structure): _fields_ = [('dx', W.LONG), ('dy', W.LONG), ('data', W.DWORD), ('flags', W.DWORD), ('time', W.DWORD), ('extra', ctypes.c_size_t)]
class _Key(ctypes.Structure): _fields_ = [('vk', W.WORD), ('scan', W.WORD), ('flags', W.DWORD), ('time', W.DWORD), ('extra', ctypes.c_size_t)]
class _U(ctypes.Union): _fields_ = [('m', _Mouse), ('k', _Key)]
class _Input(ctypes.Structure): _fields_ = [('type', W.DWORD), ('u', _U)]

def _send(i):
    if u.SendInput(1, ctypes.byref(i), ctypes.sizeof(_Input)) != 1: raise RuntimeError('Windows blocked the input (is an administrator window in front?)')

def mouse(flags, data=0): _send(_Input(0, _U(m=_Mouse(0, 0, data & 0xFFFFFFFF, flags, 0, 0))))
def key(vk=0, scan=0, flags=0): _send(_Input(1, _U(k=_Key(vk, scan, flags, 0, 0))))

def split_keys(keys):
    """['ctrl+s'], ['ctrl', 's'] and '+' itself all become a list of single keys."""
    return [p for k in keys for p in ([k] if len(str(k)) <= 1 else [x.strip() for x in str(k).split('+') if x.strip()])]

def press(keys):
    codes = []
    for k in split_keys(keys):
        c = VK.get(str(k).lower())
        if c is None and len(str(k)) == 1:
            s = u.VkKeyScanW(W.WCHAR(k)); c = s & 0xFF if s != -1 else None
        if c is None: raise ValueError(f'unknown key: {k}')
        codes.append(c)
    down = []
    try:
        for c in codes: key(c, flags=int(c in EXTENDED)); down.append(c); time.sleep(.02)
    finally:
        for c in reversed(down): key(c, flags=2 | int(c in EXTENDED))

def cursor():
    p = W.POINT(); u.GetCursorPos(ctypes.byref(p)); return p.x, p.y


class Desktop:
    hints = ['This is Windows 11. To open an app or a file, press the `win` key, type its name, then press `enter`.',
             'Open websites in the browser: type the address or search in the address bar (ctrl+l) and press `enter`.']
    TAKEOVER = 60                                       # pixels the mouse must be moved by hand to count as "stop"

    def __init__(self): self.size = u.GetSystemMetrics(0), u.GetSystemMetrics(1); self.resume()

    def shot(self): return ImageGrab.grab()
    peek = shot                                         # used only to see whether the screen is still changing
    def resume(self): self.left_at = cursor()
    def taken_over(self): x, y = cursor(); return abs(x - self.left_at[0]) + abs(y - self.left_at[1]) > self.TAKEOVER

    def glide(self, x, y):
        """Move along a straight line, slowing at the end, so a person can follow it."""
        x0, y0 = cursor(); d = ((x - x0) ** 2 + (y - y0) ** 2) ** .5; n = max(1, int(min(.35, .08 + d / 5000) / .01))
        for i in range(1, n + 1):
            e = 1 - (1 - i / n) ** 3; u.SetCursorPos(round(x0 + (x - x0) * e), round(y0 + (y - y0) * e)); time.sleep(.01)
        self.resume()

    def do(self, a, check=lambda: None):
        check()
        if a.x is not None and a.kind != 'drag':
            self.glide(min(int(a.x * self.size[0]), self.size[0] - 1), min(int(a.y * self.size[1]), self.size[1] - 1)); time.sleep(.04)
        if a.kind in ('click', 'double', 'triple'):
            for _ in range({'click': 1, 'double': 2, 'triple': 3}[a.kind]): mouse(2); time.sleep(.03); mouse(4); time.sleep(.05)
        elif a.kind == 'right': mouse(8); time.sleep(.03); mouse(16)
        elif a.kind == 'middle': mouse(32); time.sleep(.03); mouse(64)
        elif a.kind == 'drag':                          # from where the pointer already is
            mouse(2); time.sleep(.1)
            try: self.glide(int(a.x * self.size[0]), int(a.y * self.size[1])); time.sleep(.1)
            finally: mouse(4)
        elif a.kind in ('scroll', 'hscroll'):
            for _ in range(max(1, round(abs(a.amount)))): mouse(0x800 if a.kind == 'scroll' else 0x1000, 120 if a.amount > 0 else -120); time.sleep(.03)
        elif a.kind == 'type':
            if a.x is not None: mouse(2); mouse(4); time.sleep(.1)
            for ch in a.text.replace('\r', ''):
                check()
                if ch == '\n': press(['enter'])
                elif ch == '\t': press(['tab'])
                else:
                    b = ch.encode('utf-16-le')
                    for i in range(0, len(b), 2):
                        s = int.from_bytes(b[i:i + 2], 'little'); key(0, s, 4); key(0, s, 4 | 2)
                time.sleep(.008)
        elif a.kind == 'key':
            try: press(a.keys)
            except ValueError: pass                     # an invented key name: do nothing, the model will see no change
        elif a.kind == 'wait':
            end = time.time() + a.amount
            while time.time() < end: check(); time.sleep(.1)
