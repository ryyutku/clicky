"""The part you see: a glowing cursor, a panel that drops down from the top of the screen, and voice.
Run start.bat. Push the mouse to the top middle of the screen, press ctrl+alt+k, hold ctrl+alt to talk, or say "Clicky"."""
import ctypes, datetime, html, json, math, os, queue, re, sys, threading, time, traceback
from ctypes import wintypes as W
from PySide6.QtCore import QObject, QPoint, QPointF, QPropertyAnimation, QEasingCurve, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QCursor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QVBoxLayout, QWidget

app = QApplication.instance() or QApplication(sys.argv)      # before desktop.py, so Qt sets up display scaling
import agent
from desktop import Desktop, VK, press, u
from models import HERE, Models, load_config
from voice import Ears, Speaker

u.GetForegroundWindow.restype = W.HWND; u.SetForegroundWindow.argtypes = [W.HWND]; u.SetWindowDisplayAffinity.argtypes = [W.HWND, W.DWORD]
u.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
GLOW = QColor(255, 64, 56); STOP_WORDS = ('stop', 'cancel', 'never mind', 'nevermind', 'stop it', 'wait')
LOOK = {'WORKING': '#ffb454', 'DONE': '#7ee2a8', 'ANSWERED': '#7ee2a8', 'POINTED': '#7ee2a8'}


def hide_from_screenshots(w): u.SetWindowDisplayAffinity(int(w.winId()), 0x11)

def overlay(w):
    w.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
    w.setAttribute(Qt.WA_TranslucentBackground); w.setAttribute(Qt.WA_ShowWithoutActivating)


class Cursor(QWidget):
    """The red glowing arrow beside the mouse. It breathes while working and swells with your voice while listening."""
    SIZE = 72
    def __init__(self): super().__init__(); overlay(self); self.resize(self.SIZE, self.SIZE); self.mode = 'idle'; self.level = 0.0
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); c = self.SIZE / 2; t = time.time()
        power = {'idle': .55, 'working': .75 + .25 * math.sin(t * 5), 'listening': min(1, .6 + self.level * 9)}[self.mode]
        g = QRadialGradient(QPointF(c, c), c * (.62 + .36 * power)); a = QColor(GLOW)
        for at, alpha in ((0, 150), (.35, 80), (.7, 22), (1, 0)): a.setAlpha(int(alpha * (.5 + .5 * power))); g.setColorAt(at, a)
        p.setPen(Qt.NoPen); p.setBrush(g); p.drawEllipse(QPointF(c, c), c, c)
        s = 7.5; path = QPainterPath(QPointF(c - s * .8, c - s)); path.lineTo(c + s * 1.15, c); path.lineTo(c - s * .8, c + s); path.closeSubpath()
        p.setPen(QPen(GLOW, 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(GLOW); p.drawPath(path)
        shine = QLinearGradient(0, c - s, 0, c + s); shine.setColorAt(0, QColor(255, 170, 150, 190)); shine.setColorAt(.6, QColor(255, 90, 80, 0)); p.setPen(Qt.NoPen); p.setBrush(shine); p.drawPath(path)


class Bubble(QLabel):
    """The small note beside the cursor while it works."""
    def __init__(self):
        super().__init__(); overlay(self); self.setWordWrap(True); self.setMaximumWidth(340); self.setContentsMargins(14, 9, 14, 10); self.setFont(QFont('Segoe UI', 10)); self.setStyleSheet('color:#f4f4f5'); self.until = 0
    def say(self, text, seconds=None):
        if not text: self.hide(); return
        text = text[:300]; self.setText(text); self.setFixedWidth(min(340, self.fontMetrics().horizontalAdvance(text) + 34)); self.adjustSize(); self.until = time.time() + seconds if seconds else 0; self.show()
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setPen(QPen(QColor(255, 255, 255, 30))); p.setBrush(QColor(24, 26, 30, 240)); p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 15, 15); p.end(); super().paintEvent(e)


def label(text, css, wrap=False):
    l = QLabel(text); l.setTextFormat(Qt.PlainText); l.setStyleSheet(css); l.setWordWrap(wrap); return l

def button(text, css, click):
    b = QPushButton(text); b.setCursor(Qt.PointingHandCursor); b.setStyleSheet(css); b.clicked.connect(lambda *_: click()); b.setFocusPolicy(Qt.NoFocus); return b

WHITE = 'QPushButton{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #cfe3f5);color:#4b5563;border:0;border-radius:%dpx;padding:%s;font:%dpx "Segoe UI";font-weight:600}QPushButton:hover{background:#ffffff}'
ROUND = 'QPushButton{background:rgba(255,255,255,%d);color:#d4d4d8;border:1px solid rgba(255,255,255,%d);border-radius:%dpx;font:%dpx "Segoe UI"}QPushButton:hover{background:rgba(255,255,255,60)}QPushButton::menu-indicator{image:none}'
MENU = 'QMenu{background:#24262b;color:#f4f4f5;border:1px solid #44474f;padding:6px;font:13px "Segoe UI"}QMenu::item{padding:7px 24px 7px 28px;border-radius:6px}QMenu::item:selected{background:#3b3e46}QMenu::separator{height:1px;background:#44474f;margin:5px}'


class Panel(QWidget):
    """Drops down from the top edge. Drag its top to move it; double-click there to put it back."""
    def __init__(self, bud):
        super().__init__(); self.bud = bud; self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool); self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.big = False; self.moved = None; self.grab_at = None; self.menu_open = False; self.anim = QPropertyAnimation(self, b'pos'); self.anim.setDuration(190); self.anim.setEasingCurve(QEasingCurve.OutCubic)
        v = QVBoxLayout(self); v.setContentsMargins(26, 14, 26, 18); v.setSpacing(12); top = QHBoxLayout(); v.addLayout(top); top.setSpacing(10)
        t = label('💬', 'background:rgba(255,255,255,38);border-radius:16px;padding:5px 14px;font-size:15px'); t.setAttribute(Qt.WA_TransparentForMouseEvents); top.addWidget(t); top.addStretch()
        self.model = button('', WHITE % (15, '6px 16px', 13), self.pick_model); top.addWidget(self.model)
        self.gear = button('⚙', ROUND % (0, 0, 15, 19), self.settings); self.gear.setFixedSize(32, 32); top.addWidget(self.gear)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True); self.scroll.setFrameShape(QFrame.NoFrame); self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet('QScrollArea,QScrollArea>QWidget>QWidget{background:transparent}QScrollBar:vertical{background:transparent;width:7px}QScrollBar::handle:vertical{background:rgba(255,255,255,60);border-radius:3px}QScrollBar::add-line,QScrollBar::sub-line{height:0}')
        self.body = QWidget(); self.list = QVBoxLayout(self.body); self.list.setContentsMargins(4, 4, 8, 4); self.list.setSpacing(9); self.list.addStretch(); self.scroll.setWidget(self.body); v.addWidget(self.scroll, 1)
        self.scroll.verticalScrollBar().rangeChanged.connect(lambda _, m: self.scroll.verticalScrollBar().setValue(m))
        row = QHBoxLayout(); v.addLayout(row); row.setSpacing(10)
        self.talk = QPushButton('🎙  Hold Ctrl + Alt to talk'); self.talk.setStyleSheet(WHITE % (23, '0 20px', 15)); self.talk.setFixedHeight(46); self.talk.setFocusPolicy(Qt.NoFocus); self.talk.pressed.connect(bud.talk_on); self.talk.released.connect(bud.talk_off); row.addWidget(self.talk, 13)
        self.entry = QLineEdit(); self.entry.setPlaceholderText('Ask Clicky…'); self.entry.setFixedHeight(46); self.entry.installEventFilter(self)
        self.entry.setStyleSheet('QLineEdit{background:rgba(255,255,255,34);color:#fafafa;border:1px solid rgba(255,255,255,60);border-radius:23px;padding:0 18px;font:14px "Segoe UI"}QLineEdit:focus{border:1px solid rgba(255,255,255,130)}'); row.addWidget(self.entry, 11)
        self.grow = button('⤢', ROUND % (22, 40, 20, 17), self.resize_big); self.grow.setFixedSize(40, 40); row.addWidget(self.grow); self.setFixedSize(640, 480); self.refresh_model()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(1, 1, -1, -1); path = QPainterPath(); path.addRoundedRect(r, 26, 26)
        g = QLinearGradient(0, 0, 0, self.height()); g.setColorAt(0, QColor(31, 43, 51, 247)); g.setColorAt(.13, QColor(17, 20, 26, 249)); g.setColorAt(.3, QColor(35, 36, 38, 246)); g.setColorAt(1, QColor(30, 31, 32, 248))
        p.setPen(QPen(QColor(255, 255, 255, 26))); p.setBrush(g); p.drawPath(path); p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 26))
        for y in range(72, self.height() - 74, 19):
            for x in range(28, self.width() - 20, 19): p.drawEllipse(QPointF(x, y), 1, 1)

    # ---- moving, showing, hiding
    def home(self): s = app.primaryScreen().geometry(); return QPoint(s.x() + (s.width() - self.width()) // 2, s.y() + 8)
    def mousePressEvent(self, e): self.grab_at = e.globalPosition().toPoint() - self.pos() if e.position().y() < 64 else None
    def mouseMoveEvent(self, e):
        if self.grab_at is not None: self.moved = e.globalPosition().toPoint() - self.grab_at; self.move(self.moved)
    def mouseReleaseEvent(self, _): self.grab_at = None
    def mouseDoubleClickEvent(self, e):
        if e.position().y() < 64: self.moved = None; self.move(self.home())
    def drop(self, focus=False):
        if not self.isVisible():
            end = self.moved or self.home(); self.move(end if self.moved else QPoint(end.x(), end.y() - 60)); self.show(); hide_from_screenshots(self)
            if not self.moved: self.anim.setStartValue(self.pos()); self.anim.setEndValue(end); self.anim.start()
        if focus: press(['alt']); self.activateWindow(); u.SetForegroundWindow(int(self.winId())); self.entry.setFocus()       # Windows only gives focus after a key press
    def tuck(self):
        if self.isVisible(): self.anim.stop(); self.hide(); self.bud.give_focus_back()
    def eventFilter(self, w, e):
        if w is self.entry and e.type() == e.Type.KeyPress:
            if e.key() in (Qt.Key_Return, Qt.Key_Enter): t = self.entry.text().strip(); self.entry.clear(); self.bud.typed(t, 'show' if e.modifiers() & Qt.ControlModifier else 'act'); return True
            if e.key() == Qt.Key_Escape: self.bud.dismiss(); return True
        return False
    def resize_big(self): self.big = not self.big; self.setFixedSize(*((820, 700) if self.big else (640, 480))); self.move(self.moved or self.home()); self.draw()

    # ---- menus
    def popup(self, items, at):
        m = QMenu(self); m.setStyleSheet(MENU)
        for i in items:
            if i is None: m.addSeparator(); continue
            text, on, f = i; a = QAction(text, m); a.setCheckable(on is not None); a.setChecked(bool(on)); a.triggered.connect(lambda *_, f=f: f()); m.addAction(a)
        self.menu_open = True; m.show(); hide_from_screenshots(m); m.exec(at.mapToGlobal(QPoint(0, at.height() + 4))); self.menu_open = False
    def pick_model(self): self.popup([(n, n == self.bud.cfg['roles']['act'], lambda n=n: self.bud.use_model(n)) for n in self.bud.cfg['models']], self.model)
    def refresh_model(self): self.model.setText(self.bud.cfg['roles']['act'])
    def settings(self):
        s = self.bud.set; flip = self.bud.flip
        self.popup([('Speak replies', s['speak'], lambda: flip('speak')), ('Listen for "Clicky"', s['wake_word'], lambda: flip('wake_word')), ('Save screenshots of each step', s['save_screenshots'], lambda: flip('save_screenshots')),
                    None, ('Clear this list', None, self.bud.clear), ('Quit Clicky', None, app.quit)], self.gear)

    # ---- the conversation
    def draw(self):
        while self.list.count() > 1: w = self.list.takeAt(0).widget(); w and (w.setParent(None), w.deleteLater())
        items = self.bud.items[-40:] or [dict(kind='bot', text='Hi! Tell me what to do. Press Enter to do it, or Ctrl+Enter to only show you where.')]
        for n, i in enumerate(items): self.list.insertWidget(n, self.task(i) if i['kind'] == 'task' else self.message(i))
    def message(self, i):
        me = i['kind'] == 'user'; f = QWidget(); h = QHBoxLayout(f); h.setContentsMargins(0, 0, 0, 0)
        css = 'background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #c5e0f7);color:#64748b;' if me else 'background:rgba(255,255,255,48);color:#ffffff;font-weight:600;'
        l = label(i['text'], css + 'border-radius:18px;padding:9px 16px;font-size:14px', True); w = l.fontMetrics().horizontalAdvance(i['text']) * 1.18 + 44; most = int(self.width() * .72); l.setFixedWidth(int(min(most, max(60, w)))); l.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if me: h.addStretch()
        h.addWidget(l)
        if not me: h.addStretch()
        return f
    def task(self, i):
        f = QWidget(); v = QVBoxLayout(f); v.setContentsMargins(0, 4, 0, 4); v.setSpacing(7); h = QHBoxLayout(); v.addLayout(h); h.setSpacing(11); c = LOOK.get(i['state'], '#a1a1aa')
        h.addWidget(label('🕘', 'background:#d9f2d0;border-radius:9px;padding:6px;font-size:15px')); h.addWidget(label(i['title'], 'color:#fafafa;font-size:15px;font-weight:700'))
        h.addWidget(label(i['state'], f'color:{c};border:2px solid {c};border-radius:6px;padding:2px 9px;font-size:10px;font-weight:800')); h.addWidget(label(i['at'], 'color:#e4e4e7;font-size:13px')); h.addStretch()
        inner = QVBoxLayout(); inner.setContentsMargins(46, 0, 0, 0); inner.setSpacing(6); v.addLayout(inner)
        for n, p in enumerate(i['parts']):
            done = n < i['part'] or i['state'] == 'DONE'; now = n == i['part'] and i['state'] == 'WORKING'
            inner.addWidget(label(('✓  ' if done else '●  ' if now else '○  ') + p, f'color:{"#7ee2a8" if done else "#ffffff" if now else "#a1a1aa"};font-size:13px', True))
        if i['steps']:
            chip = button(f'{i["steps"][-1][:52]}{"…" if len(i["steps"][-1]) > 52 else ""}   {"⌃" if i["open"] else "⌄"}', 'QPushButton{background:rgba(255,255,255,30);color:#e4e4e7;border:0;border-radius:15px;padding:7px 15px;font:13px "Segoe UI";text-align:left}QPushButton:hover{background:rgba(255,255,255,48)}', lambda: (i.update(open=not i['open']), self.draw()))
            q = QHBoxLayout(); q.addWidget(chip); q.addStretch(); inner.addLayout(q)
            if i['open']: inner.addWidget(label('\n'.join(f'{n + 1}. {s}' for n, s in enumerate(i['steps'])), 'color:#a1a1aa;font-size:12px;padding-left:8px', True))
        if i['state'] not in ('WORKING', 'DONE', 'ANSWERED', 'POINTED'):
            q = QHBoxLayout(); q.addWidget(button('↻  Retry', WHITE % (17, '8px 20px', 14), lambda: self.bud.start(i['role'], i['task']))); q.addStretch(); inner.addLayout(q)
        return f


class Bus(QObject): call = Signal(object)


class Buddy:
    def __init__(self, quiet=False):
        self.cfg = load_config(); b = self.cfg['buddy']; self.file = HERE / 'settings.json'; self.set = dict(speak=b.get('speak', True), wake_word=b.get('wake_word', False), save_screenshots=self.cfg['agent'].get('save_screenshots', True))
        try: self.set.update({k: v for k, v in json.loads(self.file.read_text()).items() if k in self.set})
        except (OSError, ValueError): pass
        self.cfg['agent']['save_screenshots'] = self.set['save_screenshots']
        self.models = Models(self.cfg); self.screen = Desktop(); self.items = []; self.busy = False; self.halt = threading.Event(); self.answer = None; self.previous = None; self.point = None
        self.bus = Bus(); self.bus.call.connect(lambda f: f()); self.ui = self.bus.call.emit; self.edge = self.away = 0; self.held = 0; self.talking = False; self.keep = False
        self.cursor = Cursor(); self.bubble = Bubble(); self.panel = Panel(self); self.panel.draw(); self.at = [QCursor.pos().x() * 1.0, QCursor.pos().y() * 1.0]
        self.cursor.show(); hide_from_screenshots(self.cursor); hide_from_screenshots(self.bubble)
        self.speaker = Speaker(HERE / b['voice'] if b.get('voice') else None); self.ears = Ears(lambda k, t: self.ui(lambda: self.heard(k, t)), self.speaker, b.get('hearing', 'base.en'))
        self.t1 = QTimer(); self.t1.timeout.connect(self.follow); self.t1.start(16); self.t2 = QTimer(); self.t2.timeout.connect(self.watch); self.t2.start(50)
        if quiet: return
        threading.Thread(target=self.hotkey, daemon=True).start()
        if self.set['wake_word']: self.ears.set_wake(True)
        self.bubble.say(f'Hi! Say "Clicky", or press {b["hotkey"]}.' if self.set['wake_word'] else f'Hi! Press {b["hotkey"]}.', 6)

    # ---- settings
    def flip(self, k):
        self.set[k] = not self.set[k]; self.file.write_text(json.dumps(self.set))
        if k == 'wake_word': self.ears.set_wake(self.set[k])
        if k == 'speak' and not self.set[k]: self.speaker.hush()
        self.cfg['agent']['save_screenshots'] = self.set['save_screenshots']
    def use_model(self, n):
        if self.busy: self.add('bot', 'I will need to finish this first.'); return
        self.cfg['roles'].update(act=n, show=n); self.panel.refresh_model()
    def clear(self): self.items = [i for i in self.items if i.get('state') == 'WORKING']; self.panel.draw()

    # ---- things that happen all the time
    def follow(self):
        """The cursor trails behind the mouse, or flies to the thing it is pointing at."""
        if self.point and time.time() > self.point[2]: self.point = None
        m = QCursor.pos(); x, y = self.point[:2] if self.point else (m.x() + 34, m.y() + 20); half = self.cursor.SIZE / 2
        self.at[0] += (x - self.at[0]) * .22; self.at[1] += (y - self.at[1]) * .22; self.cursor.move(int(self.at[0] - half), int(self.at[1] - half))
        self.cursor.mode = 'listening' if self.talking or time.time() < self.ears.follow_until else 'working' if self.busy else 'idle'; self.cursor.level = self.ears.level; self.cursor.update()
        if self.bubble.isVisible():
            if self.bubble.until and time.time() > self.bubble.until: self.bubble.hide()
            s = app.primaryScreen().geometry(); self.bubble.move(int(min(self.at[0] + 16, s.right() - self.bubble.width() - 6)), int(min(self.at[1] + 16, s.bottom() - self.bubble.height() - 50)))

    def watch(self):
        """Every 50 ms: the top edge, hiding the panel, and ctrl+alt held down."""
        h = u.GetForegroundWindow(); pid = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if h and pid.value != os.getpid(): self.previous = h
        m = QCursor.pos(); s = app.primaryScreen().geometry(); p = self.panel
        self.edge = self.edge + 1 if m.y() <= s.y() + 1 and abs(m.x() - s.center().x()) < s.width() * .22 and not self.busy else 0
        if self.edge == 4 and not p.isVisible(): self.keep = False; p.drop()
        inside = p.geometry().adjusted(-25, -40, 25, 25).contains(m); hold = inside or p.menu_open or p.grab_at is not None or self.keep or p.entry.text() or self.answer or self.talking
        self.away = 0 if hold else self.away + 1
        if p.isVisible() and self.away > 14: p.tuck()
        if inside and self.keep and not p.isActiveWindow(): self.keep = False
        down = lambda k: u.GetAsyncKeyState(k) & 0x8000; both = down(0x11) and down(0x12) and (not self.busy or self.answer)
        self.held = self.held + 1 if both else 0
        if self.held == 6: self.talk_on()
        if self.talking == 'keys' and (not both or down(VK.get('k', 0x4B))): self.talk_off(use=not down(0x4B))

    def give_focus_back(self):
        pid = W.DWORD(); u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        if self.previous and (pid.value == os.getpid() or not u.GetForegroundWindow()): u.SetForegroundWindow(self.previous)

    def hotkey(self):
        parts = self.cfg['buddy']['hotkey'].lower().split('+'); mods = sum({'alt': 1, 'ctrl': 2, 'shift': 4, 'win': 8}[p] for p in parts[:-1]); k = parts[-1]
        if not u.RegisterHotKey(None, 1, mods | 0x4000, VK.get(k) or ord(k.upper())): self.ui(lambda: self.bubble.say('That hotkey is already used by another program. Change it in config.yaml.', 10)); return
        m = W.MSG()
        while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            if m.message == 0x312: self.ui(self.on_hotkey)

    def on_hotkey(self):
        if self.talking: self.talk_off(use=False)
        if self.busy and not self.answer: self.stop()
        elif self.panel.isVisible() and self.panel.isActiveWindow(): self.dismiss()
        else: self.keep = True; self.panel.drop(focus=True)

    def dismiss(self):
        self.keep = False; self.panel.entry.clear(); self.panel.tuck()
        if self.answer: self.reply(None)
    def stop(self): self.halt.set(); self.speaker.hush(); self.bubble.say('Stopping…')

    # ---- voice
    def talk_on(self):
        if self.talking or (self.busy and not self.answer): return
        self.talking = 'keys' if self.held else 'mouse'; self.ears.press(); self.bubble.say('Listening…'); self.panel.talk.setText('🎙  Listening…')
    def talk_off(self, use=True):
        if not self.talking: return
        self.talking = False; self.ears.release(use); self.panel.talk.setText('🎙  Hold Ctrl + Alt to talk'); self.bubble.say('One moment…' if use else '', 4)

    def heard(self, kind, text):
        plain = text.strip(' .!,?').lower()
        if kind == 'error': self.add('bot', text); self.bubble.say(text, 8); return
        if self.answer: self.reply(text) if text else self.ears.listen_once(12); return
        if self.busy:
            if plain in STOP_WORDS or plain.startswith('stop'): self.stop()
            return
        if not text:
            if kind == 'wake': self.bubble.say('Yes?', 8); self.speaker.say('Yes?') if self.set['speak'] else None; self.ears.listen_once(9)
            else: self.bubble.say('I did not catch that.', 4)
            return
        if plain in STOP_WORDS: self.speaker.hush(); self.bubble.say(''); return
        self.start('show' if re.match(r'(show me|where|point)\b', plain) else 'act', text.strip())

    # ---- conversation
    def add(self, kind, text): self.items.append(dict(kind=kind, text=text)); self.panel.draw()
    def typed(self, text, role):
        if self.answer: self.reply(text or None)
        elif text: self.keep = False; self.start(role, text)

    def reply(self, text):
        q, self.answer = self.answer, None; self.ears.follow_until = 0; self.keep = False
        if text: self.add('user', text)
        self.panel.tuck(); self.bubble.say('Carrying on…' if text else ''); q.put(text)

    def ask(self, question):
        """Called by the agent's thread. Waits for a typed or spoken reply."""
        q = queue.Queue()
        def show(): self.answer = q; self.add('bot', question); self.bubble.say(question, 20); self.keep = True; self.panel.drop(focus=True); self.set['speak'] and self.speaker.say(question); self.ears.listen_once(25)
        self.ui(show); r = q.get()
        if r: self.still()
        return r
    def confirm(self, question): return bool(re.match(r'(y|yes|yeah|yep|ok|okay|sure|go ahead)\b', (self.ask(question + ' Say or type yes to go ahead.') or '').strip().lower()))

    def still(self):
        """Wait for your hand to leave the mouse, so that letting go is not mistaken for taking over."""
        end = time.time() + 5; old = QCursor.pos(); since = time.time()
        while time.time() < end and time.time() - since < .7 and not self.halt.is_set():
            time.sleep(.05); now = QCursor.pos()
            if now != old: old, since = now, time.time()
        self.screen.resume()

    def start(self, role, text):
        if self.busy: return
        self.busy = True; self.halt.clear(); self.speaker.hush(); self.add('user', text); words = re.sub(r'["“”]', '', text).split()
        i = dict(kind='task', title=' '.join(words[:4]).capitalize()[:34] + ('…' if len(words) > 4 else ''), state='WORKING', at=datetime.datetime.now().strftime('%I:%M %p').lstrip('0'), steps=[], parts=[], part=0, open=False, role=role, task=text)
        self.items.append(i); self.panel.draw(); self.keep = False; self.panel.tuck(); self.bubble.say('On it…'); threading.Thread(target=self.work, args=(role, text, i), daemon=True).start()

    def work(self, role, text, i):
        def end(state, shown, seconds=9):
            def f(): i['state'] = state; self.items.append(dict(kind='bot', text=shown)); self.busy = False; self.panel.draw(); self.bubble.say(shown, seconds); self.set['speak'] and self.speaker.say(shown)
            self.ui(f)
        try:
            if not self.models.live: self.ui(lambda: self.bubble.say('Waking up…'))
            client = self.models.get(role); self.still()
            if self.halt.is_set(): end('STOPPED', 'Stopped.', 4); return
            if role == 'show':
                a, _ = agent.show(text, client, self.screen)
                if a is None: end('FAILED', 'I could not work that out. Try asking another way.')
                elif a.x is not None:
                    d = app.primaryScreen().devicePixelRatio(); x, y = a.x * self.screen.size[0] / d, a.y * self.screen.size[1] / d; self.ui(lambda: setattr(self, 'point', (x, y, time.time() + 9))); end('POINTED', 'It is here.')
                else: end('ANSWERED', a.text or a.note, 14)
                return
            def tell(kind, *a):
                def f():
                    if kind == 'step': i['steps'].append(a[0]); self.bubble.say(a[0])
                    elif kind == 'note': self.bubble.say(a[0])
                    elif kind == 'parts': i['parts'] = a[0]
                    elif kind == 'part': i['part'] = a[0]
                    self.panel.draw() if self.panel.isVisible() else None
                if kind != 'thinking': self.ui(f)
            r = agent.run(text, client, self.screen, self.cfg['agent'], tell, self.ask, self.confirm, self.halt.is_set)
            state, line = {'done': ('DONE', r.text or 'That should be done.'), 'answer': ('ANSWERED', r.text), 'failed': ('FAILED', 'I could not do it. ' + r.text), 'stopped': ('STOPPED', r.text or 'Stopped.'), 'stuck': ('STUCK', 'I got stuck. ' + r.text),
                           'declined': ('STOPPED', 'I left that alone.'), 'human': ('YOUR TURN', r.text), 'too_many_steps': ('STUCK', f'I gave up after {r.steps} steps.')}[r.status]
            end(state, line)
        except Exception as e: traceback.print_exc(); end('FAILED', f'Something went wrong: {e}', 12)

    def close(self): self.halt.set(); self.speaker.hush(); self.ears.close(); self.models.close()


if __name__ == '__main__':
    import signal; signal.signal(signal.SIGINT, signal.SIG_DFL)
    app.setQuitOnLastWindowClosed(False); b = Buddy(); app.aboutToQuit.connect(b.close); sys.exit(app.exec())
