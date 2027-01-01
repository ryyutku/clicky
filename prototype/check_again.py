"""Checks the chat and grocery pages: right solutions pass, the mistakes we care about fail."""
from playwright.sync_api import sync_playwright
from test_everyday import AGAIN, HERE
import agent
C = {a[0]: a[3] for a in AGAIN}; r = agent.Result('done')
with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome', headless=True)
    def go(u, *f):
        g = b.new_page(viewport={'width': 1536, 'height': 864}); g.set_default_timeout(4000); g.goto((HERE / 'everyday').as_uri() + '/' + u); [x(g) for x in f]; return g.evaluate('state')
    say = lambda w, t: lambda g: (g.click(f'b:text-is("{w}")'), g.fill('#c', t), g.click('[aria-label=Send]'))
    cap = lambda g: (g.click('b:text-is("Sam")'), g.fill('#c', 'this is what i did'), g.click('[aria-label=Send]')); add = lambda *n: lambda g: [g.click(f'.card:has(b:text-is("{x}")) button') for x in n]
    assert C['caption'](go('chat.html', cap), r); assert not C['caption'](go('chat.html', cap, say('Sam', 'this is what i did')), r); assert not C['caption'](go('chat.html'), r)
    assert C['two_chats'](go('chat.html#open', say('Priya', 'Dinner at 7'), say('Mum', 'Dinner at 7')), r)
    assert C['vegetables'](go('grocery.html', add('Carrots', 'Broccoli', 'Onions', 'Lettuce', 'Potatoes')), r); assert not C['vegetables'](go('grocery.html', add('Carrots', 'Bananas')), r)
    assert C['under1'](go('grocery.html', add('Carrots', 'Onions', 'Lettuce')), r); b.close()
print('chat and grocery pages work')
