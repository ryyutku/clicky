"""Before trusting any score: does every page work, does a correct solution pass, and does doing nothing fail?"""
from playwright.sync_api import sync_playwright
import agent
from test_everyday import TASKS, HERE
c = lambda s: lambda p: p.click(s)
def fill(s, t): return lambda p: p.fill(s, t)
btn = lambda t: c(f'button:text-is("{t}")')
S = {
 'pharmacy': [], 'todo': [fill('#t', 'Buy milk'), btn('Add'), fill('#t', 'Call Sam'), lambda p: p.press('#t', 'Enter'), c('input[type=checkbox] >> nth=0')],
 'email': [c('text=Priya Nair'), btn('Reply'), fill('#b', 'Friday at 3 works for me'), btn('Send')],
 'shop': [btn('Reject all'), c('button:text-is("+") >> nth=4'), c('button:text-is("Add to basket") >> nth=4')],
 'settings': [c('text=Appearance'), c('.sw >> nth=0'), btn('Large')], 'calendar': [c('td:text-is("14")'), fill('#ti', 'Dentist'), fill('#ho', '10:30'), btn('Save')],
 'files': [lambda p: p.click('text=report-old.txt', button='right'), c('text=Rename'), fill('#e', 'report-2026.txt'), lambda p: p.press('#e', 'Enter')],
 'trains': [c('button:text-is("Select") >> nth=3'), btn('Confirm booking')], 'seats': [btn('19:30'), btn('C4'), btn('C5'), btn('Reserve seats')],
 'contact': [c('.x'), fill('#n', 'Alex Reed'), fill('#em', 'alex@example.com'), fill('#ms', 'Please call me back'), btn('Send message')],
 'invoices': [c('text=Billing'), c('button:text-is("Download") >> nth=2')], 'notes': [c('text=Groceries'), fill('#b', 'milk\nrice\napples\neggs'), btn('Save')]}
with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome', headless=True)
    for n, _, check in TASKS:
        pg = b.new_page(viewport={'width': 1536, 'height': 864}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto((HERE / f'everyday/{n}.html').as_uri())
        get = lambda: pg.evaluate('typeof state=="undefined"?null:state')
        assert not check(get(), agent.Result('done')), f'{n}: doing nothing passes'
        for f in S[n]: f(pg)
        assert check(get(), agent.Result('answer', 'It closes at 16:15.')), f'{n}: a correct solution fails: {get()}'
        assert not errs, (n, errs); pg.screenshot(path=str(HERE / f'runs/page_{n}.png')); pg.close()
    b.close()
print('all 12 pages work: correct solutions pass, doing nothing fails')
