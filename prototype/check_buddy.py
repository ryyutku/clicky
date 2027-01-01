"""Checks the app without clicking, typing, taking focus or using the microphone."""
import time, types
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage
import buddy, desktop, agent
from buddy import app, u
from models import Action, OwlAdapter, QwenAdapter
from voice import after_wake_word
from PIL import ImageGrab

b = buddy.Buddy(quiet=True); out = {}; b.set.update(speak=False); b.file = types.SimpleNamespace(write_text=lambda *_: 0)
opened = []; b.ears.open = lambda: opened.append(1); b.ears.close = lambda: None
def spin(s):
    end = time.time() + s
    while time.time() < end: app.processEvents(); time.sleep(.005)
def red():
    d = app.primaryScreen().devicePixelRatio(); x, y = b.at; im = ImageGrab.grab(tuple(int(v * d) for v in (x - 9, y - 9, x + 9, y + 9))).convert('RGB'); px = [im.getpixel((i, j)) for i in range(im.width) for j in range(im.height)]
    return sum(r > 200 and g < 130 and c < 130 for r, g, c in px) / len(px)
spin(.6); b.t1.stop(); hidden = red(); u.SetWindowDisplayAffinity(int(b.cursor.winId()), 0); spin(.3); seen = red(); buddy.hide_from_screenshots(b.cursor); b.t1.start(16)
out[f'glowing cursor is visible to you, not to the model ({seen:.2f}, {hidden:.2f})'] = seen > .2 and hidden < .05

b.items = [dict(kind='user', text='Send the video to Sam with the caption "this is what I got"'), dict(kind='task', title='Send the video to…', state='STOPPED', at='10:32 AM', steps=['Click on the "Add a caption" field', 'Type "this is what I got"', 'Click the green send button'], parts=[], part=0, open=False, role='act', task='x'),
           dict(kind='bot', text='You stopped it.'), dict(kind='user', text="Never mind, I'll do it later."), dict(kind='bot', text='No problem.')]
b.panel.draw(); b.panel.layout().activate(); front = u.GetForegroundWindow(); b.panel.move(-3000, 0); b.panel.moved = QPoint(-3000, 0); b.panel.drop(); spin(.4); b.panel.grab().save('runs/look_panel.png'); b.cursor.grab().save('runs/look_cursor.png')
out['dropping the panel does not take focus'] = u.GetForegroundWindow() == front
b.items[1].update(open=True, state='WORKING', parts=['Message Mum "Home soon"', 'message Priya "Running late"', 'message Sam "See you there"'], part=1); b.items = b.items[:3]; b.panel.resize_big(); b.panel.move(-3000, 0); spin(.3); b.panel.grab().save('runs/look_big.png'); b.panel.resize_big(); b.panel.moved = None; b.panel.hide()

began = []; b.start = lambda role, text: began.append((role, text)); b.heard('wake', 'open Notepad'); b.heard('wake', 'show me the save button'); b.heard('wake', ''); out['voice starts tasks, and "Clicky" alone listens for more'] = began == [('act', 'open Notepad'), ('show', 'show me the save button')] and opened
b.busy = True; b.heard('wake', 'stop'); out['"Clicky, stop" stops it'] = b.halt.is_set(); began.clear(); b.heard('wake', 'open mail'); out['no second task while one is running'] = not began; b.busy = False
import queue; b.answer = q = queue.Queue(); b.heard('said', 'yes please'); out['a spoken reply answers its question'] = q.get(timeout=1) == 'yes please' and b.answer is None
W = lambda t: after_wake_word(t); out['wake word'] = [W('Clicky, open mail'), W('Hey Clicky.'), W('Klicky stop'), W('Click the button'), W('I said clicky'), W('Quickly now')] == ['open mail', '', 'stop', None, None, None]
b.busy = True; b.t2.stop(); u_get = buddy.QCursor.pos; b.busy = False; b.t2.start(50)
d = desktop.Desktop(); d.left_at = (desktop.cursor()[0] - 200, 0); out['moving the mouse by hand counts as stop'] = d.taken_over(); im = d.shot(); out[f'screenshot covers the whole screen {im.size}'] = im.size == d.size
U = lambda t, n, k='click', keys=(): agent.unrequested(t, Action(k, note=n, keys=list(keys)))
out['unrequested pay and delete are caught, requested ones are not'] = [U('Open my photos', 'Click the Delete button'), U('Delete the photo', 'Click the Delete button'), U('Find a lamp', 'Click "Buy now"'), U('Buy a lamp', 'Click "Buy now"'), U('Edit note', 'Press Backspace to delete the character', 'key', ['backspace'])] == ['delete', None, 'pay', None, None]
S = agent.split_parts; out['sequences split, quotes and ordinary sentences do not'] = len(S('Open Notepad, then type "a then b"; save it')) == 3 and len(S('Tell Sam I will go home then the shop')) == 1
H = lambda t: bool(__import__('re').search(agent.HUMAN_CHECK, t, 2)); out['human checks are left to you'] = H('Click "I\'m not a robot"') and H('Submit the CAPTCHA') and not H('Click the Verify email button')
call = '{"name":"computer_use","arguments":%s}'; p = lambda ad, a: ad.parse({'content': f'Action: x\n<tool_call>\n{call % a}\n</tool_call>'})[1]; o = OwlAdapter({})
out['adapters read replies'] = p(o, '{"action":"left_click","coordinate":[500,250]}').x == .5 and o.parse({'content': 'hello'})[1] is None and QwenAdapter({}).parse({'content': '', 'tool_calls': [{'function': {'arguments': '{"action":"answer","text":"NEED YOU: a code"}'}}]})[1].kind == 'ask'
for k, v in out.items(): print('PASS' if v else 'FAIL', k)
