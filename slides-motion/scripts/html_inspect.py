"""List the blocks of every slide in an HTML deck with ready-to-use selectors.
usage: python html_inspect.py DECK_DIR/index.html OUT.md [--deck-class deck] [--slide-class slide]
Selectors start with ':scope >' so they only match inside their own slide; pick units from this list."""
import sys, argparse, re
from html.parser import HTMLParser
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
INLINE = {'span', 'b', 'i', 'em', 'strong', 'small', 'sup', 'sub', 'a', 'br', 'code', 'mark', 'u', 's', 'abbr', 'tspan', 'path', 'rect',
          'circle', 'line', 'polyline', 'polygon', 'g', 'defs', 'stop', 'lineargradient', 'text', 'use'}
class Node:
    def __init__(s, tag, attrs, parent):
        s.tag, s.attrs, s.parent, s.kids, s.text, s.own = tag, dict(attrs), parent, [], '', ''
    @property
    def classes(s): return (s.attrs.get('class') or '').split()
class Tree(HTMLParser):
    def __init__(s):
        super().__init__(); s.root = Node('#root', [], None); s.cur = s.root
    def handle_starttag(s, tag, attrs):
        n = Node(tag, attrs, s.cur); s.cur.kids.append(n)
        if tag not in VOID: s.cur = n
    def handle_endtag(s, tag):
        n = s.cur
        while n is not s.root and n.tag != tag: n = n.parent
        if n is not s.root: s.cur = n.parent
    def handle_data(s, d):
        n = s.cur
        if n.tag in INLINE: n.own += d   # inline elements also keep their own text (value labels)
        while n is not s.root:   # attribute text to the nearest block ancestor
            n.text += ' ' + d if n.tag not in INLINE else ''
            if n.tag not in INLINE: break
            n = n.parent
def step(n):
    sib = [k for k in n.parent.kids]
    for c in n.classes:
        if sum(1 for k in sib if c in k.classes) == 1: return f'{n.tag}.{c}'
    return f'{n.tag}:nth-child({sib.index(n) + 1})'
def text_of(n):
    t = n.text + ' '.join(text_of(k) for k in n.kids if k.tag in INLINE)
    return re.sub(r'\s+', ' ', t).strip()
def all_text(n):
    t = text_of(n) + ' ' + ' '.join(all_text(k) for k in n.kids if k.tag not in INLINE and k.tag not in ('script', 'style'))
    return re.sub(r'\s+', ' ', t).strip()
ap = argparse.ArgumentParser(); ap.add_argument('html'); ap.add_argument('out')
ap.add_argument('--deck-class', default='deck'); ap.add_argument('--slide-class', default='slide')
a = ap.parse_args()
t = Tree(); t.feed(open(a.html, encoding='utf-8').read())
slides = []
def find(n):
    for k in n.kids:
        if a.slide_class in k.classes and a.deck_class in n.classes: slides.append(k)
        else: find(k)
find(t.root)
lines = []
for i, sl in enumerate(slides, 1):
    lines.append(f'## Slide {i}')
    def walk(n, path, depth):
        for k in n.kids:
            if k.tag in INLINE or k.tag in ('script', 'style'): continue
            sel = f'{path} > {step(k)}'
            txt = all_text(k)
            blocks = sum(1 for c in k.kids if c.tag not in INLINE and c.tag not in ('script', 'style'))
            style = (k.attrs.get('style') or '').replace(' ', '')
            bar = not txt and 'background' in style and re.search(r'(^|;)(width|height):[\d.]+%', style)
            own = k.tag in ('img', 'svg', 'table', 'canvas', 'video', 'figure', 'tr', 'li') or txt or bar
            note = f' [{blocks} blocks]' if blocks > 1 else ''
            if bar: txt = ''; note = f" [bar {re.search(r'(?:width|height):([\d.]+%)', style).group(1)}]"
            if own: lines.append(f"{'  ' * depth}- `{sel}`{note}  {('“' + txt[:70] + '”') if txt else '[' + k.tag + ']'}")
            if bar:   # value labels next to a bar are usually inline elements; list them so they can fade with the bar
                for lab in k.parent.kids:
                    label = re.sub(r'\s+', ' ', lab.own + ' '.join(c.own for c in lab.kids)).strip()
                    if lab is not k and lab.tag in INLINE and label:
                        lines.append(f"{'  ' * depth}- `{path} > {step(lab)}` [label]  “{label[:40]}”")
            if depth < 7 and k.tag not in ('svg', 'p', 'h1', 'h2', 'h3', 'h4'): walk(k, sel, depth + 1)
    walk(sl, ':scope', 0)
    lines.append('')
open(a.out, 'w', encoding='utf-8').write('\n'.join(lines))
print(f'{len(slides)} slides -> {a.out}')
