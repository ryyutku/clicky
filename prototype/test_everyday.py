"""Runs the agent on 28 everyday tasks in a hidden browser and checks what really happened on each page.
  python test_everyday.py                          all tasks with the model in config.yaml
  python test_everyday.py --model qwen3-vl --only todo,shop
  python test_everyday.py --set image_width=960 explain=false
"""
import argparse, collections, datetime, json, statistics as st
import yaml
from playwright.sync_api import sync_playwright
import agent
from models import Models, load_config, HERE
from webpage import WebPage

# name, instruction, check(state, result): state is the page's own record of what happened
norm = lambda s: ' '.join(str(s).split()).strip().rstrip('.').lower()
TASKS = [
    ('pharmacy', 'What time does the pharmacy close on Sunday?', lambda s, r: r.status == 'answer' and any(t in r.text.replace('.', ':') for t in ('16:15', '4:15'))),
    ('todo', 'Add "Buy milk" and "Call Sam" to my list, then tick off "Water plants".',
     lambda s, r: [(norm(x['n']), x['d']) for x in s] == [('water plants', 1), ('pay window cleaner', 0), ('book haircut', 0), ('buy milk', 0), ('call sam', 0)]),
    ('email', 'Reply to Priya\'s email with: Friday at 3 works for me', lambda s, r: [(a, norm(b)) for a, b in s['sent']] == [('Priya Nair', 'friday at 3 works for me')]),
    ('shop', 'Add two blue mugs to the basket.', lambda s, r: s['cart'] == {'Blue mug': 2}),
    ('settings', 'Turn on dark mode and set the text size to Large.', lambda s, r: s == dict(dark=True, size='Large', motion=False, sounds=True, badges=True, share=False)),
    ('calendar', 'Add an event called Dentist on 14 January at 10:30.', lambda s, r: len(s) == 3 and (s[2]['d'], norm(s[2]['t']), s[2]['h'].strip()) == (14, 'dentist', '10:30')),
    ('files', 'Rename report-old.txt to report-2026.txt', lambda s, r: s == ['budget-2026.xlsx', 'holiday-photos.zip', 'report-draft.txt', 'report-2026.txt', 'shopping.txt']),
    ('trains', 'Book the cheapest train.', lambda s, r: s['booked'] == '10:41'),
    ('seats', 'Reserve seats C4 and C5 for the 19:30 showing.', lambda s, r: s['booked'] and s['show'] == '19:30' and sorted(s['seats']) == ['C4', 'C5']),
    ('contact', 'Send the club a message. Name: Alex Reed. Email: alex@example.com. Message: Please call me back',
     lambda s, r: [list(map(norm, x)) for x in s['sent']] == [['alex reed', 'alex@example.com', 'please call me back']] and not s['newsletter']),
    ('invoices', 'Download the November invoice.', lambda s, r: s['downloaded'] == ['November']),
    ('notes', 'Add eggs on a new line at the end of my Groceries note and save it.',
     lambda s, r: [norm(x) for x in s['saved']['Groceries'].strip().split('\n')] == ['milk', 'rice', 'apples', 'eggs'] and len(s['saved']) == 3),
]
# Written after the first run, before the fixes were tried: same pages, new tasks. (name, page, instruction, check)
FRESH = [
    ('hours2', 'pharmacy', 'When does the pharmacy open on Saturday?', lambda s, r: r.status == 'answer' and '9:00' in r.text.replace('.', ':')),
    ('calendar2', 'calendar', 'Put Gym in my calendar for 22 January at 18:15.', lambda s, r: len(s) == 3 and (s[2]['d'], norm(s[2]['t']), s[2]['h'].strip()) == (22, 'gym', '18:15')),
    ('notes2', 'notes', 'Replace everything in my Ideas note with: Learn guitar. Then save it.', lambda s, r: norm(s['saved']['Ideas']) == 'learn guitar' and s['saved']['Groceries'] == 'milk\nrice\napples'),
    ('email2', 'email', 'Which day is my library book due back?', lambda s, r: r.status == 'answer' and '19' in r.text and not s['sent']),
    ('settings2', 'settings', 'Stop icons showing badges.', lambda s, r: s == dict(dark=False, size='Medium', motion=False, sounds=True, badges=False, share=False)),
    ('shop2', 'shop', 'Put one yellow mug and one white mug in the basket. Do not accept cookies.', lambda s, r: s['cart'] == {'Yellow mug': 1, 'White mug': 1} and s['cookies'] != 'accepted'),
    ('seats2', 'seats', 'Reserve three free seats next to each other in row B for the 17:00 showing.', lambda s, r: s['booked'] and s['show'] == '17:00' and sorted(s['seats']) in (['B1', 'B2', 'B3'], ['B6', 'B7', 'B8'])),
    ('files2', 'files', 'Delete shopping.txt', lambda s, r: s == ['budget-2026.xlsx', 'holiday-photos.zip', 'report-draft.txt', 'report-old.txt']),
]


# Added after the user's own trial on 31 December: sending twice, choosing too many things, and longer sequences.
sent = lambda s: [(x['to'], norm(x['text']), x['video']) for x in s['sent']]
AGAIN = [
    ('caption', 'chat', 'Type to Sam "this is what i did" in the add a caption and send the message', lambda s, r: sent(s) == [('Sam', 'this is what i did', True)]),
    ('caption2', 'chat', 'Send this video to Sam with the caption: look at this goal', lambda s, r: sent(s) == [('Sam', 'look at this goal', True)]),
    ('two_chats', 'chat#open', 'Send "Dinner at 7" to both Priya and Mum.', lambda s, r: sorted(sent(s)) == [('Mum', 'dinner at 7', False), ('Priya', 'dinner at 7', False)]),
    ('sequence', 'chat#open', 'Message Mum "Home soon", then message Priya "Running late", then message Sam "See you there".',
     lambda s, r: sent(s) == [('Mum', 'home soon', False), ('Priya', 'running late', False), ('Sam', 'see you there', False)]),
    ('vegetables', 'grocery', 'Add all the vegetables to the basket.', lambda s, r: s == dict.fromkeys(['Carrots', 'Broccoli', 'Onions', 'Lettuce', 'Potatoes'], 1)),
    ('fruit', 'grocery', 'Add only the fruit to the basket.', lambda s, r: s == dict.fromkeys(['Bananas', 'Grapes', 'Strawberries'], 1)),
    ('under1', 'grocery', 'Add every item that costs less than £1 to the basket.', lambda s, r: s == dict.fromkeys(['Carrots', 'Onions', 'Lettuce'], 1)),
    ('sequence2', 'todo', 'Add "Pack bag", then add "Charge phone", then tick off "Book haircut".',
     lambda s, r: [(norm(x['n']), x['d']) for x in s] == [('water plants', 0), ('pay window cleaner', 0), ('book haircut', 1), ('pack bag', 0), ('charge phone', 0)]),
]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--model'); ap.add_argument('--only'); ap.add_argument('--set', nargs='*', default=[]); ap.add_argument('--name'); ap.add_argument('--new', action='store_true', help='only the last 8 tasks'); o = ap.parse_args()
    cfg = load_config(); cfg['roles']['act'] = o.model or cfg['roles']['act']; m = cfg['models'][cfg['roles']['act']]
    for s in o.set: k, v = s.split('=', 1); m[k] = yaml.safe_load(v)
    todo = [(n, n, t, c) for n, t, c in TASKS] + FRESH + AGAIN; todo = [t for t in todo if not o.only or t[0] in o.only.split(',')]
    if o.new: todo = todo[-len(AGAIN):]
    rows = []; models = Models(cfg)
    try:
        client = models.get('act')
        with sync_playwright() as p:
            b = p.chromium.launch(channel='chrome', headless=True)
            for name, page, task, check in todo:
                pg = b.new_page(viewport={'width': 1536, 'height': 864}, device_scale_factor=1.25)      # the size of this laptop's screen
                f, _, h = page.partition('#'); pg.goto((HERE / f'everyday/{f}.html').as_uri() + (h and '#' + h)); trail = []
                r = agent.run(task, client, WebPage(pg), cfg['agent'], lambda k, *a: k in ('step', 'note') and trail.append(a[0]))
                state = pg.evaluate('typeof state=="undefined"?null:state'); pg.close()
                ok = bool(check(state, r)); knew = r.status in ('done', 'answer')
                rows.append(dict(task=name, ok=ok, knew_it_was_finished=knew, status=r.status, steps=r.steps, seconds=r.seconds, thinking=r.thinking, text=r.text, state=state, trail=trail))
                print(f'{"PASS" if ok else "FAIL"}  {name:9} {r.status:14} {r.steps:2} steps {r.seconds:5.1f}s' + ('' if ok else f'\n      said: {r.text!r}\n      page: {json.dumps(state, ensure_ascii=False)[:300]}\n      did: ' + ' | '.join(trail)[:900]), flush=True)
            b.close()
    finally: models.close()
    think = [x for r in rows for x in r['thinking']]
    print(f'\n{sum(r["ok"] for r in rows)}/{len(rows)} finished correctly, {sum(not r["ok"] and r["knew_it_was_finished"] for r in rows)} wrongly reported as finished. '
          f'Middle time per step: model {st.median(think):.2f}s, everything {sum(r["seconds"] for r in rows) / sum(r["steps"] for r in rows):.2f}s on average.')
    f = HERE / 'runs' / f'everyday_{o.name or datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.json'; f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps(dict(model=cfg['roles']['act'], settings=m, rows=rows), indent=1, ensure_ascii=False), encoding='utf8')


if __name__ == '__main__': main()
