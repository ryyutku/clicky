"""The loop: look, decide, act, repeat. It knows nothing about which model or which screen it is using.

GUI-Owl is good at choosing the next click but poor at knowing when to stop, so ordinary code helps with that:
  parts      "do A, then B" runs as separate small tasks, each with a fresh memory
  matching   for "all the vegetables" it writes down which items match before clicking anything
  sent once  text that was already typed and sent is not typed and sent again
  repeats    it is told when it does the same thing again
  filled box a box that already shows something is cleared before typing
  last check when it says "finished", it must compare the screen with the task once
"""
import datetime, json, pathlib, re, time
from dataclasses import dataclass, field
from PIL import ImageChops
from models import Action

HERE = pathlib.Path(__file__).parent
RISKY = {'pay': r'\b(pay|payment|purchase|buy|place (the |your )?order|check ?out|transfer|subscribe)\b',
         'delete': r'\b(delet\w*|erase|wipe|uninstall|empty (the )?(recycle )?bin|remove)\b'}
WANTED = {'pay': r'\b(pay\w*|purchas\w*|buy|order|book|check ?out|transfer|subscribe|send .*(£|\$|€))\b',
          'delete': r'\b(delet\w*|eras\w*|wipe|uninstall|empty|remov\w*|clear|clean)\b'}
SENDS = r'\b(send|sends|sending|submit|submits|post|posts|publish|reply button)\b'
HUMAN_CHECK = r"captcha|not a robot|(verify|prove|confirm)\w* (that )?(you are|you're|i am|i'm) (a )?human|human verification"
MANY = r'\b(both|each|every|everyone|everybody|all|twice|again|times|copies)\b'
FILLED = r'\b(box|field|input)\b.*\bcurrently (displays|displaying|shows|showing|contains|containing|says|set to|has)\b|\b(replace|overwrite)\b'
CHOOSE = r'\b(all|every|each|only|any)\b'


class Stopped(Exception): pass


@dataclass
class Result:
    status: str                    # done, answer, failed, stopped, stuck, declined, human, too_many_steps
    text: str = ''
    steps: int = 0
    seconds: float = 0
    thinking: list = field(default_factory=list)   # model seconds for each step


def norm(s): return ' '.join(str(s).split()).strip(' .').lower()

def is_question(task): return bool(re.search(r'\?\s*$', task) or re.match(r'\s*(what|when|which|who|where|how|is|are|does|do|find out|tell me)\b', task, re.I))


def split_parts(task):
    """Cut a sequence into parts at 'then', 'after that', ';' and new lines, but never inside quotation marks."""
    kept = []; hide = lambda m: kept.append(m[0]) or f'\0{len(kept) - 1}\0'
    t = re.sub(r'"[^"]*"|“[^”]*”', hide, task)
    bits = re.split(r'\s*(?:[,.;]?\s*\b(?:and\s+)?(?:then|after that|afterwards|next)\b,?|;|\n)\s*', t, flags=re.I)
    back = lambda b: re.sub(r'\0(\d+)\0', lambda m: kept[int(m[1])], b).strip(' ,.')
    parts = [p for p in map(back, bits) if len(p) > 2]
    # "Message Sam: home then shop" has no quotation marks, so only split when every part starts like an instruction
    verb = r'(?i)(please |also |finally |first,? )*(add|answer|book|change|choose|click|close|copy|create|delete|download|drag|enter|fill|find|go|log|look|make|message|mark|minimi[sz]e|move|open|paste|pause|play|press|put|read|remove|rename|reply|reserve|save|scroll|search|select|send|set|show|start|stop|submit|switch|tell|tick|turn|type|untick|upload|visit|wait|watch|write)\b'
    return parts if len(parts) > 1 and all(re.match(verb, p) for p in parts) else [task.strip()]


def unrequested(task, a):
    """Is this step a payment or deletion that the task never mentioned? Relies on the model's own sentence, so it is a safety net, not a guarantee."""
    enter = a.kind == 'key' and any(str(k).lower() in ('enter', 'return', 'delete', 'del') for k in a.keys)
    said = a.note if a.kind in ('click', 'double') or enter else ''
    if re.search(r'\b(character|text|letter|word)s?\b', said, re.I): return None        # ordinary typing corrections
    return next((n for n, p in RISKY.items() if re.search(p, said, re.I) and not re.search(WANTED[n], task, re.I)), None)


def settle(screen, limit=1.5):
    """Wait until the screen stops changing, so the next picture is not half-loaded. Small animations are ignored."""
    small = lambda: screen.peek().convert('L').resize((160, 90)); time.sleep(.25); old = small(); end = time.time() + limit
    while time.time() < end:
        time.sleep(.15); new = small()
        moving = sum(ImageChops.difference(old, new).histogram()[12:])          # how many of the 14,400 dots changed
        if moving < 100: return
        old = new


# These texts are also used to build the training set (../training), so the model is trained on exactly what it will be asked.
SENT = 'That sent it. If it was the last thing the task asked for, use action=terminate now. Do not write it again.'
STILL = 'Nothing on the screen changed after your last action. Either it missed, or what you wanted was already open or selected, so go on to the next thing.'

def same_again(n): return f'You have now done exactly this {n} times. Look at whether it already worked before doing it again.'

def only_these(names): return f'\n(On this screen, only these match: {", ".join(names)}. Do each one once. Nothing else visible matches.)'

def match_prompt(task):
    return (f'Task: {task}\n\nDo not do the task yet. Look at the screenshot and go through every item on the page that the task could be about, one per line, like this:\n'
            'item name - yes or no - very short reason\nSay yes only if the item really fits what the task asks for.')

def check_prompt(task, notes):
    return ('You check whether a computer task has been completed. Be strict and use only what the screenshot and the list of steps show.\n\n'
            f'Task: {task}\n\nSteps already taken:\n' + '\n'.join(f'{i + 1}. {n}' for i, n in enumerate(notes)) +
            '\n\nThe screenshot shows the screen now, after those steps. Go through each part of the task and say briefly whether it has been done, and whether the values on screen are exactly right. '
            'Then finish with one last line: "DONE" if every part is complete, or "NOT DONE: " and what is left.')


def matching(task, client, image):
    """For 'all the vegetables': judge every visible item first. Returns the matching names, or None."""
    r = client.say(match_prompt(task), image, 500)
    rows = [re.match(r'\W*(?:\d+[.)]\s*)?(.+?)\s*[-–—:|]\s*\**(yes|no)\b', l, re.I) for l in r.splitlines()]; rows = [m for m in rows if m]
    yes = list(dict.fromkeys(m[1].strip(' *') for m in rows if m[2].lower() == 'yes'))
    return yes if len(rows) >= 2 and 0 < len(yes) <= 30 else None


def last_check(task, notes, client, image):
    """Returns what still looks wrong, or None if the task looks finished."""
    r = client.say(check_prompt(task, notes), image, 220)
    m = re.search(r'NOT DONE\W*(.*)', r, re.S); return m[1].strip()[:250] if m else None


def run(task, client, screen, cfg, tell=lambda kind, *a: None, ask=None, confirm=None, stop=lambda: False):
    """tell(kind, text): progress. ask(question) -> reply or None. confirm(question) -> bool. stop() -> True to stop now."""
    t0 = time.time(); r = Result('failed'); parts = split_parts(task)
    folder = HERE / 'runs' / datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:-3]; folder.mkdir(parents=True)
    log = open(folder / 'steps.jsonl', 'w', encoding='utf8')
    def write(**k): log.write(json.dumps(k, ensure_ascii=False) + '\n'); log.flush()
    write(task=task, parts=parts, model=client.name, settings={k: client.cfg.get(k) for k in ('image_width', 'explain', 'past_screenshots')})
    if len(parts) > 1: tell('parts', parts)
    ctx = dict(client=client, screen=screen, cfg=cfg, tell=tell, ask=ask, confirm=confirm, stop=stop, r=r, write=write, folder=folder)
    try:
        for i, p in enumerate(parts):
            if len(parts) > 1: tell('part', i)
            before = f'\n(This is part {i + 1} of {len(parts)}. Already finished: {"; ".join(parts[:i]) or "nothing"}. Do only this part, then use action=terminate.)' if len(parts) > 1 else ''
            r.status, r.text = one_part(p, before, **ctx)
            if r.status not in ('done', 'answer'): break
    except Stopped: r.status, r.text = 'stopped', 'You stopped it.'
    finally: r.seconds = round(time.time() - t0, 1); write(result=r.status, text=r.text, steps=r.steps, seconds=r.seconds); log.close()
    return r


def one_part(task, before, client, screen, cfg, tell, ask, confirm, stop, r, write, folder):
    history = []; recent = []; notes = []; typed = []; sent = set(); extra = ''; remark = ''; unreadable = checks = blocked = 0; asked = False

    def check():
        if stop() or screen.taken_over(): raise Stopped

    def direct_answer(image):
        t = client.say(f'{task}\nAnswer in one short sentence, using only what the screenshot shows.', image, 100); write(direct_answer=t); return 'answer', t

    for _ in range(cfg['max_steps']):
        check(); tell('thinking'); image = screen.shot()
        if not history and re.search(CHOOSE, task, re.I) and not is_question(task):
            yes = matching(task, client, image); check(); write(matching=yes)
            if yes: extra = only_these(yes); tell('note', 'Matches: ' + ', '.join(yes))
        step, a, sec = client.next(task + extra + before, history, image, screen.hints, retry=unreadable > 0, remark=remark); check()
        r.steps += 1; r.thinking.append(round(sec, 2)); history.append(step); said = remark; remark = ''
        write(step=r.steps, seconds=round(sec, 2), action=a and a.dict(), reply=step.reply, told=said)
        if cfg.get('save_screenshots'): image.convert('RGB').save(folder / f'{r.steps:02}.jpg', quality=80)
        if a is None:
            unreadable += 1; history.pop()
            if unreadable == 3: return 'failed', 'The model gave three replies I could not read.'
            continue
        unreadable = 0

        if re.search(HUMAN_CHECK, f'{a.note} {a.text}', re.I):
            if not ask or not ask('This checks that a person is here, so it is yours to do. Reply "ok" when you have finished it.'): return 'human', 'I left the "are you human" check to you.'
            screen.resume(); history.clear(); recent.clear(); extra += '\n(The user has completed the human check. Carry on after it.)'; continue
        tell('step', a.note)
        if a.kind == 'answer': return 'answer', a.text
        if a.kind == 'done':
            if a.ok and not a.text and is_question(task): return direct_answer(image)
            if a.ok and notes and checks < 1:
                checks += 1; tell('note', 'Checking my work'); left = last_check(task, notes, client, image); check(); write(last_check=left or 'finished')
                if left: history[-1].note = 'Thought it was finished'; remark = f'Before finishing, a check of this screen said: "{left}" If that is right, fix only that. If the task is already complete, use action=terminate again.'; continue
            return ('done' if a.ok else 'failed'), a.text
        if a.kind == 'ask':
            reply = ask(a.text) if ask else None
            if not reply: return 'stopped', a.text
            extra += f'\n(The user added: {reply})'; screen.resume(); continue

        if a.kind == 'type' and norm(a.text) in sent and not re.search(MANY, task, re.I):       # the WhatsApp mistake
            blocked += 1; write(blocked=a.text); history.pop()
            if blocked == 2: return 'done', 'I had already sent that once, so I stopped there.'
            remark = f'You already typed and sent "{a.text}". It must not be sent twice. If the task is complete, use action=terminate now.'; continue
        recent = (recent + [(a.kind, a.text, tuple(map(str, a.keys)), a.x and round(a.x, 2), a.y and round(a.y, 2))])[-12:]; same = recent.count(recent[-1])
        if a.kind not in ('scroll', 'wait'):
            if same == 3 and is_question(task): return direct_answer(image)
            if same == 5: return 'stuck', 'I tried the same thing five times.'
        why = unrequested(task, a) if cfg.get('confirm_unrequested') else None
        if why:
            if not (confirm and confirm(f'You did not mention this. Go ahead? "{a.note}"')): return 'declined', a.note
            screen.resume()

        if a.kind == 'type' and notes and re.search(FILLED, notes[-1], re.I) and not re.search(r'\b(end of|after|cursor)\b', notes[-1], re.I) and not re.search(r'\b(append|at the end|new line)\b', task, re.I):
            screen.do(Action('key', keys=['ctrl', 'a'])); write(cleared_first=notes[-1])       # it clicked a box that already had something in it
        screen.do(a, check); notes.append(a.note)
        if a.kind != 'wait': settle(screen)
        # A blinking text cursor also counts as a change, so this can miss some cases but does not raise false alarms
        still = a.kind not in ('wait', 'move') and ImageChops.difference(image.convert('L'), screen.shot().convert('L')).getextrema()[1] < 12
        if a.kind == 'type': typed.append(norm(a.text))
        pressed = a.kind == 'key' and any(str(k).lower() in ('enter', 'return') for k in a.keys)
        if typed and not still and (pressed or a.kind == 'click' and re.search(SENDS, re.sub(r'"[^"]*"', '', a.note), re.I)):
            sent.update(typed); typed = []; remark = SENT
        elif still: remark = STILL
        elif same >= 2 and a.kind not in ('scroll', 'wait'): remark = same_again(same)
    return 'too_many_steps', ''


def show(question, client, screen):
    """'Show me' mode: one look at the screen. Returns (Action, image); nothing is clicked."""
    hints = ['Only one reply is possible. If the user asks where something is or how to do something, click the element they need. '
             'If they ask about what is on the screen, use action=answer.']
    image = screen.shot(); _, a, _ = client.next(question, [], image, hints); return a, image
