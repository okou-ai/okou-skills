#!/usr/bin/env python3
"""Attach the no-UI motion layer to a copy of an HTML slide deck, driven by a slides-motion plan.
usage: python html_apply.py --input DECK_DIR --output NEW_DIR --plan motion-plan.json [--replace-nav-attr data-deck-navigation]"""
import argparse
import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

MOTIONS = {'fade', 'rise', 'grow'}
DURATION = {'fade': 420, 'rise': 520, 'grow': 720}


class ScriptRanges(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.offsets = [0]
        for line in source.splitlines(keepends=True):
            self.offsets.append(self.offsets[-1] + len(line))
        self.active = None
        self.scripts = []
        self.closing_tags = {}
        self.feed(source)

    def position(self):
        line, column = self.getpos()
        return self.offsets[line - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            self.active = (self.position(), dict(attrs))

    def handle_endtag(self, tag):
        if tag in ('head', 'body'):
            self.closing_tags.setdefault(tag, self.position())
        if tag == 'script' and self.active:
            start, attrs = self.active
            match = re.match(r'</script\s*>', self.source[self.position():], re.I)
            if match:
                self.scripts.append((start, self.position() + len(match[0]), attrs))
            self.active = None


def target(value, where):
    """A target is a CSS selector string (all matches appear together) or {"selector": ..., "count": N}."""
    if isinstance(value, str) and value.strip():
        return {'selector': value}
    if isinstance(value, dict) and isinstance(value.get('selector'), str) and value['selector'].strip():
        if 'count' in value and (type(value['count']) is not int or value['count'] < 1):
            raise ValueError(f'{where}: count must be a positive integer')
        if 'motion' in value and value['motion'] not in MOTIONS:
            raise ValueError(f'{where}: motion must be fade, rise or grow')
        return {k: value[k] for k in ('selector', 'count', 'color', 'motion') if k in value}
    raise ValueError(f'{where}: expected a CSS selector or an object with "selector"')


def to_runtime(plan):
    """Translate the shared plan (slides -> beats) into the runtime config (groups + accents, beat = step)."""
    if not isinstance(plan, dict):
        raise ValueError('Plan must be an object')
    html = plan.get('html', {})
    config = {'deck': html.get('deck', '.deck'), 'slides': html.get('slide', '.deck > .slide'),
              'stage': html.get('stage', '.stage'), 'pageSize': html.get('pageSize', [1600, 900]),
              'transition': plan.get('transition', 'fade'), 'groups': [], 'accents': []}
    for key in ('deck', 'slides', 'stage'):
        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError(f'html.{key} must be a nonempty selector')
    size = config['pageSize']
    if not isinstance(size, list) or len(size) != 2 or any(type(x) is not int or not 200 <= x <= 10000 for x in size):
        raise ValueError('html.pageSize must contain two integer dimensions between 200 and 10000')
    if config['transition'] not in ('fade', 'none'):
        raise ValueError('transition must be fade or none')
    for slide in plan.get('slides', []):
        page = slide.get('slide')
        if type(page) is not int or page < 1:
            raise ValueError('Every slide needs a positive 1-based "slide" number')
        for k, beat in enumerate(slide.get('beats', []), 1):
            where = f'slide {page} beat {k}'
            motion = beat.get('motion', 'fade')
            if motion not in MOTIONS:
                raise ValueError(f'{where}: motion must be fade, rise or grow')
            if not beat.get('show') and not beat.get('highlight') and not beat.get('pulse'):
                continue   # narration only: nothing new appears, so no click
            k = step = sum(1 for b in slide['beats'][:k] if b.get('show') or b.get('highlight') or b.get('pulse'))
            for item in beat.get('show', []):
                spec = target(item, where)
                config['groups'].append({'page': page, 'step': step, 'effect': spec.pop('motion', motion), **spec})
            if beat.get('highlight'):
                config['accents'].append({'page': page, 'step': k, 'kind': 'highlight', 'delay': 300, **target(beat['highlight'], where)})
            if beat.get('pulse'):
                config['accents'].append({'page': page, 'step': k, 'kind': 'pulse',
                                          'delay': (DURATION[motion] if beat.get('show') else 0) + 150, **target(beat['pulse'], where)})
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path, help='Isolated input directory containing index.html and its local assets')
    parser.add_argument('--output', required=True, type=Path, help='Separate new or empty output directory')
    parser.add_argument('--plan', type=Path, help='slides-motion plan (JSON); without one, only page turns fade')
    parser.add_argument('--replace-nav-attr', action='append', default=[], help='Remove exactly one inspected navigation script with this data-* attribute')
    args = parser.parse_args()
    source_dir = args.input.resolve()
    output = args.output.resolve()
    if not source_dir.is_dir() or not (source_dir / 'index.html').is_file():
        parser.error('Input must be a directory containing index.html')
    if source_dir == output or source_dir in output.parents or output in source_dir.parents:
        parser.error('Input and output directories must be separate and non-nested')
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        parser.error('Output must be new or empty; do not overwrite the original deck')
    if any(path.is_symlink() for path in source_dir.rglob('*')):
        parser.error('Input must not contain symlinks; create a self-contained asset directory')
    try:
        plan = to_runtime(json.loads(args.plan.read_text(encoding='utf-8')) if args.plan else {})
        width, height = plan['pageSize']
    except (ValueError, OSError) as error:
        parser.error(str(error))
    source = (source_dir / 'index.html').read_text(encoding='utf-8')
    if 'data-hsm-runtime' in source or 'data-deck-motion' in source:
        parser.error('Existing motion runtime found; use the original deck or deliberately replace its owning layer first')
    inspected = ScriptRanges(source)
    spans = []
    for attribute in args.replace_nav_attr:
        if not re.fullmatch(r'data-[a-z0-9-]+', attribute):
            parser.error('Navigation marker must be a data-* attribute')
        matches = [(start, end) for start, end, attrs in inspected.scripts if attribute in attrs]
        if len(matches) != 1:
            parser.error(f'Expected exactly one inspected script with {attribute}, found {len(matches)}')
        if matches[0] in spans:
            parser.error('Two navigation markers select the same script')
        spans.extend(matches)
    if any('data-deck-navigation' in attrs for _, _, attrs in inspected.scripts) and 'data-deck-navigation' not in args.replace_nav_attr:
        parser.error('Existing keyboard owner found: inspect it, then pass --replace-nav-attr data-deck-navigation')
    result = source
    for start, end in sorted(spans, reverse=True):
        result = result[:start] + result[end:]
    resources = Path(__file__).resolve().parents[1] / 'templates'
    css = (resources / 'motion.css').read_text(encoding='utf-8').replace('__PRINT_WIDTH__', str(width)).replace('__PRINT_HEIGHT__', str(height))
    js = (resources / 'motion.js').read_text(encoding='utf-8')
    document = ScriptRanges(result)
    if 'head' not in document.closing_tags or 'body' not in document.closing_tags:
        parser.error('Expected a complete HTML document with head/body closing tags')
    encoded = json.dumps(plan, ensure_ascii=False, allow_nan=False).replace('<', '\\u003c').replace('&', '\\u0026')
    extra = f'<script type="application/json" data-hsm-config>{encoded}</script>\n<script data-hsm-runtime>\n{js}</script>\n'
    insertions = [(document.closing_tags['head'], f'<style data-hsm-style>\n{css}</style>\n'), (document.closing_tags['body'], extra)]
    for position, content in sorted(insertions, reverse=True):
        result = result[:position] + content + result[position:]
    if '<!-- BEGIN SLIDES -->' in source and '<!-- END SLIDES -->' in source:
        body = lambda text: text.split('<!-- BEGIN SLIDES -->', 1)[1].split('<!-- END SLIDES -->', 1)[0]
        if body(source) != body(result):
            parser.error('Refusing to change original slide HTML; the selected script may be inside slide content')
    shutil.copytree(source_dir, output, dirs_exist_ok=True)
    (output / 'index.html').write_text(result, encoding='utf-8')
    print(json.dumps({'output': str(output), 'pageSize': [width, height], 'reveals': len(plan['groups']), 'accents': len(plan['accents']),
                      'removedNavigationScripts': len(spans), 'visibleUIAdded': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
