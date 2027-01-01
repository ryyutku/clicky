"""Everything that depends on which model is used.

Adapter: turns (task, history, screenshot) into a request, and the reply into an Action.
Client:  starts or connects to the server and sends the request.
To add a model: add it to config.yaml. Only write a new Adapter if its output format is new.
"""
import atexit, base64, ctypes, io, json, pathlib, re, subprocess, time, urllib.error, urllib.request
from dataclasses import dataclass, field, asdict
from typing import Optional
import yaml
from PIL import Image

HERE = pathlib.Path(__file__).parent


@dataclass
class Action:
    """The one format the rest of the program understands. x and y run from 0 to 1."""
    kind: str                      # click double triple right middle move drag scroll hscroll type key wait done answer ask
    x: Optional[float] = None
    y: Optional[float] = None
    text: str = ''
    keys: list = field(default_factory=list)
    amount: float = 0              # scroll notches (positive is up) or seconds to wait
    ok: bool = True                # for done: did the model say it succeeded?
    note: str = ''                 # the model's one-sentence description
    def dict(self): return asdict(self)


@dataclass
class Step:
    """One finished step, kept so the model can see what it already did."""
    picture: str                   # data URL
    reply: str
    note: str
    remark: str = ''               # something we told the model along with this picture


def picture(image, width):
    """Shrink a screenshot to the model's width, with sides that are multiples of 32, as a data URL."""
    w = min(width, image.width) // 32 * 32
    h = max(32, round(image.height * w / image.width / 32) * 32)
    b = io.BytesIO(); image.convert('RGB').resize((w, h), Image.LANCZOS).save(b, 'JPEG', quality=92)
    return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()


# ------------------------------------------------------------------ adapters

class OwlAdapter:
    """GUI-Owl-1.5: a sentence, then <tool_call>JSON</tool_call>, coordinates 0-1000."""
    PREFILL = '<tool_call>\n{"name": "computer_use", "arguments": {"action": "'
    KINDS = {'left_click': 'click', 'click': 'click', 'double_click': 'double', 'triple_click': 'triple', 'right_click': 'right',
             'middle_click': 'middle', 'mouse_move': 'move', 'left_click_drag': 'drag', 'drag': 'drag'}
    ASK = 'use action=interact and say what you need in `text`'

    def __init__(self, cfg): self.cfg = cfg

    def system(self): return (HERE / 'owl_system.txt').read_text(encoding='utf8')

    def notes(self, hints):
        return '\n\nNotes:\n' + '\n'.join('- ' + h for h in hints + [
            'Typing adds to whatever is already in a box. To replace it, click the box, press ctrl+a, then type.',
            'If the task asks a question, finish with action=answer and put the answer in `text`.',
            f'If the screen needs a CAPTCHA, or a password or code you were not given, {self.ASK}.'])

    def body(self, task, history, pic, hints, remark=''):
        n = self.cfg.get('past_screenshots', 4); seen = history[-n:] if n else []; older = history[:len(history) - len(seen)]
        before = '\n'.join(f'Step {i + 1}: {s.note}' for i, s in enumerate(older)) or 'None'
        intro = {'type': 'text', 'text': 'Please generate the next move according to the UI screenshot, instruction and previous actions.'
                                         f'\n\nInstruction: {task}\n\nPrevious actions:\n{before}'}
        img = lambda p, say: ([{'type': 'text', 'text': say}] if say else []) + [{'type': 'image_url', 'image_url': {'url': p}}]
        msgs = [{'role': 'system', 'content': self.system() + self.notes(hints)}]
        for i, s in enumerate(seen):
            msgs += [{'role': 'user', 'content': ([intro] if i == 0 else []) + img(s.picture, s.remark)}, {'role': 'assistant', 'content': s.reply}]
        msgs.append({'role': 'user', 'content': ([] if seen else [intro]) + img(pic, remark)})
        return self.finish(msgs)

    def finish(self, msgs):
        if self.cfg.get('explain', True): return {'messages': msgs}
        return {'messages': msgs + [{'role': 'assistant', 'content': self.PREFILL}], 'stop': ['</tool_call>']}

    def text(self, msg):
        t = msg.get('content') or ''
        if self.cfg.get('explain', True): return t
        return (t if t.lstrip().startswith('<tool_call>') else self.PREFILL + t) + '</tool_call>'

    def parse(self, msg):
        """Returns (reply text to remember, Action or None if it could not be read)."""
        t = self.text(msg)
        m = re.search(r'<tool_call>\s*(\{.*?\})\s*(?:</tool_call>|$)', t, re.S)
        if not m: return t, None
        try: a = json.loads(m[1])['arguments']
        except (ValueError, KeyError, TypeError): return t, None
        note = re.sub(r'^\s*Action:\s*', '', t.split('<tool_call>')[0]).strip()
        return t, self.action(a, note)

    def action(self, a, note):
        try:
            k = str(a.get('action')); c = a.get('coordinate'); text = str(a.get('text') or ''); xy = {}
            if isinstance(c, list) and len(c) >= 2: xy = dict(x=min(max(float(c[0]) / 1000, 0), 1), y=min(max(float(c[1]) / 1000, 0), 1))
            if k in self.KINDS: r = Action(self.KINDS[k], **xy) if xy else None
            elif k == 'type': r = Action('type', text=text, **xy)
            elif k in ('key', 'hotkey'): ks = a.get('keys') or text; r = Action('key', keys=ks if isinstance(ks, list) else [ks])
            elif k in ('scroll', 'hscroll'):
                p = float(a.get('pixels', 0)); n = p / 120 if abs(p) >= 60 else p     # some replies count pixels, some count notches
                r = Action(k, amount=max(-10, min(10, n or -3)), **xy)
            elif k == 'wait': r = Action('wait', amount=min(float(a.get('time') or 2), 10))
            elif k == 'answer': r = Action('answer', text=text)
            elif k in ('interact', 'call_user'): r = Action('ask', text=text or 'I need your help with this screen.')
            elif k in ('terminate', 'stop', 'done'): r = Action('done', ok=a.get('status', 'success') == 'success', text=text)
            else: r = None
        except (TypeError, ValueError): return None
        if r: r.note = note or describe(r)
        return r


class QwenAdapter(OwlAdapter):
    """Qwen3-VL: same actions and coordinates, but the tool is declared separately and there is no 'interact'."""
    ASK = 'use action=answer with `text` starting "NEED YOU:"'

    def tool(self): return json.loads(re.search(r'<tools>\s*(\{.*\})\s*</tools>', super().system(), re.S)[1])
    def system(self): return ('You are a helpful assistant that operates a computer by calling computer_use once per turn. '
                              'Coordinates run from 0 to 1000. Before each call, write one short sentence saying what you will do.')
    def finish(self, msgs): return {'messages': msgs, 'tools': [self.tool()]}
    def text(self, msg): return msg.get('content') or ''

    def parse(self, msg):
        for c in msg.get('tool_calls') or []:
            try:
                a = c['function']['arguments']; a = json.loads(a) if isinstance(a, str) else a
            except (ValueError, KeyError): break
            note = (msg.get('content') or '').strip().split('\n')[0]; r = self.action(a, note)
            if r and r.kind == 'answer' and r.text.upper().startswith('NEED YOU'): r = Action('ask', text=r.text[9:].strip(), note=r.note)
            return f'{note}\n<tool_call>\n{json.dumps({"name": "computer_use", "arguments": a})}\n</tool_call>', r
        return super().parse(msg)


ADAPTERS = {'owl': OwlAdapter, 'qwen': QwenAdapter}


def describe(a):
    where = f' at ({a.x:.2f}, {a.y:.2f})' if a.x is not None else ''
    return {'type': f'Type "{a.text}"', 'key': 'Press ' + '+'.join(map(str, a.keys)), 'wait': 'Wait', 'done': 'Finish', 'answer': 'Answer',
            'ask': 'Ask the user'}.get(a.kind, a.kind.capitalize() + where)


# ------------------------------------------------------------------ servers

def _get(url, timeout=2): return json.load(urllib.request.urlopen(url, timeout=timeout))

def _post(url, body, timeout=180):
    req = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try: return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e: raise RuntimeError(f'the model server refused the request: {e.read().decode()[:300]}') from None


_job = None
def _tie(proc):
    """Ask Windows to close the model server if we are closed or crash, so it never keeps the graphics memory."""
    global _job
    k = ctypes.WinDLL('kernel32', use_last_error=True); k.CreateJobObjectW.restype = ctypes.c_void_p
    if _job is None:
        _job = k.CreateJobObjectW(None, None); info = (ctypes.c_byte * 144)(); ctypes.c_uint32.from_buffer(info, 16).value = 0x2000    # kill on close
        if not k.SetInformationJobObject(ctypes.c_void_p(_job), 9, info, 144): raise ctypes.WinError(ctypes.get_last_error())
    k.AssignProcessToJobObject(ctypes.c_void_p(_job), ctypes.c_void_p(int(proc._handle)))


class Client:
    def __init__(self, name, cfg):
        self.name, self.cfg, self.proc = name, cfg, None
        self.adapter = ADAPTERS[cfg['adapter']](cfg)
        self.url = cfg.get('url') or f'http://127.0.0.1:{cfg["port"]}/v1'

    def start(self):
        if self.cfg['server'] == 'openai':
            try: names = [m['id'] for m in _get(self.url + '/models', 5)['data']]
            except OSError: raise RuntimeError(f'{self.name}: nothing is running at {self.url}') from None
            if self.cfg['model'] not in names: raise RuntimeError(f'{self.name}: {self.cfg["model"]} is not on that server. It has: {", ".join(names)}')
            return self
        root = self.url[:-3]; want = pathlib.Path(self.cfg['gguf']).name
        try: running = pathlib.Path(_get(root + '/props')['model_path']).name
        except (OSError, ValueError, KeyError): running = None
        if running == want: return self
        if running: raise RuntimeError(f'port {self.cfg["port"]} is already used by {running}')
        p = lambda k: str((HERE / self.cfg[k]).resolve())
        for k in ('program', 'gguf', 'mmproj'):
            if not pathlib.Path(p(k)).exists(): raise RuntimeError(f'{self.name}: cannot find {k}: {p(k)}')
        (HERE / 'logs').mkdir(exist_ok=True); log = open(HERE / f'logs/{self.name}.log', 'w', encoding='utf8')
        cmd = [p('program'), '-m', p('gguf'), '--mmproj', p('mmproj'), '-ngl', '99', '-c', str(self.cfg.get('context', 8192)), '-np', str(self.cfg.get('parallel', 1)),
               '--jinja', '--host', '127.0.0.1', '--port', str(self.cfg['port'])]
        self.proc = subprocess.Popen(cmd, stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW); _tie(self.proc); atexit.register(self.stop)
        end = time.time() + 180
        while time.time() < end:
            if self.proc.poll() is not None: break
            try: urllib.request.urlopen(root + '/health', timeout=2); return self
            except OSError: time.sleep(.3)
        self.stop(); raise RuntimeError(f'{self.name} did not start: see prototype/logs/{self.name}.log')

    def stop(self):
        if self.proc and self.proc.poll() is None: self.proc.terminate(); self.proc.wait(20)
        self.proc = None
        if ':11434' in self.url:                       # Ollama keeps models loaded unless told otherwise
            try: _post(self.url[:-3] + '/api/generate', {'model': self.cfg['model'], 'keep_alive': 0}, 10)
            except (OSError, RuntimeError): pass

    def next(self, task, history, image, hints=(), retry=False, remark=''):
        """Returns (Step to remember, Action or None, seconds). A retry adds some randomness, or the same bad reply would come back."""
        pic = picture(image, self.cfg.get('image_width', 1280)); t = time.perf_counter()
        body = {'model': self.cfg.get('model', self.name), 'cache_prompt': True, **self.cfg.get('request', {}), **self.adapter.body(task, history, pic, list(hints), remark)}
        if retry: body['temperature'] = 0.7
        d = _post(self.url + '/chat/completions', body); sec = time.perf_counter() - t
        reply, act = self.adapter.parse(d['choices'][0]['message'])
        return Step(pic, reply, act.note if act else 'Unreadable reply', remark), act, sec


    def say(self, question, image, limit=300):
        """Ask the model an ordinary question about the screenshot and get text back, not an action."""
        body = {'model': self.cfg.get('model', self.name), **self.cfg.get('request', {}), 'temperature': 0, 'max_tokens': max(limit, self.cfg.get('request', {}).get('max_tokens', 0) if self.cfg['server'] == 'openai' else 0),
                'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': question}, {'type': 'image_url', 'image_url': {'url': picture(image, self.cfg.get('image_width', 1280))}}]}]}
        return (_post(self.url + '/chat/completions', body)['choices'][0]['message'].get('content') or '').strip()


class Models:
    """Hands out the model for a role, loading it when first needed."""
    def __init__(self, cfg): self.cfg = cfg; self.live = {}

    def get(self, role):
        name = self.cfg['roles'][role]
        if name not in self.live:
            if name not in self.cfg['models']: raise RuntimeError(f'config.yaml has no model called {name}')
            if self.cfg.get('one_model_at_a_time', True): self.close()
            self.live[name] = Client(name, self.cfg['models'][name]).start()
        return self.live[name]

    def close(self):
        for c in self.live.values(): c.stop()
        self.live = {}


def load_config(path=HERE / 'config.yaml'): return yaml.safe_load(pathlib.Path(path).read_text(encoding='utf8'))
