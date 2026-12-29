"""Offline checks for the four lineage columns on the quick reference tab.

Run with python3 tests/lineage_rank.py [--width 390] [--engine webkit].
The browser supplies only public UI values and the saved selections. Expected
scores come from the pinned input tables and the Python arithmetic below.
"""
import argparse
import math
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page, source_data

SIZES = {320: 568, 390: 844, 430: 932, 960: 1080}
COLUMNS = ('g1', 'g2', 'p1', 'p2')
FAMILY = ('c', 'p1', 'g1', 'g2', 'p2', 'g3', 'g4')
RARE = 'レア等'
CHILD = 'button[data-kin-child]'
BASE = dict(c='ドラゴン', p1='ユグドラシル', g1='ガリ', g2='ガリ',
            p2='キジン', g3='ジョーカー', g4='ジョーカー')
BONUS = dict(a3=5, a2=4, an0=3, an1=2, b3=4, b2=2, bn0=1)
MIXED = dict(sub=dict(c='ザン', p1='ドラゴン', g1='ハム', g2='アーク',
                      p2='ピクシー', g3='ハム', g4='アーク'))
CORRECTIONS = dict(x1=3.46, x2=-1.5, xt=-3.5)
AUTO = dict(countMode={'a': 'auto', 'b': 'input'}, a3=9, a2=8, b2=2,
            hd={'a': {'ウィナーズ杯': [1, 1, 1], 'グレイテスト4': [1, 0, 1]},
                'b': {'ウィナーズ杯': [1, 1, 1]}})


def pick_face(page, selector, name):
    button = page.locator(selector)
    button.tap()
    expect(page.locator('#speciesDialog')).to_be_visible()
    page.locator(f'#speciesGrid [data-kind="{name}"]').tap()
    expect(page.locator('#speciesDialog')).not_to_be_visible()
    expect(button).to_have_attribute('value', name)
    expect(button.locator('.kinFace')).to_have_text(name)


class Scores:
    """No page functions or stored derived totals are used as an oracle."""
    def __init__(self, data, options):
        names, values, stars = data
        self.table = {name: dict(zip(names, row)) for name, row in zip(names, values)}
        self.noble = [0] + stars
        self.cfg = options
        self.counts = {}
        self.stars = {}
        for key in ('a', 'b'):
            if options.get('countMode', {}).get(key) == 'auto':
                counts = [sum(row) for row in options['hd'][key].values()]
                self.counts[key] = 12.5 * counts.count(3) + 5 * counts.count(2)
            else:
                self.counts[key] = 12.5 * options.get(key + '3', 0) + 5 * options.get(key + '2', 0)
            self.stars[key] = sum(options.get(f'{key}n{i}', 0) for i in range(3))

    def direct(self, a, b):
        if RARE in (a, b):
            return 32
        return self.cfg.get('ov', {}).get(a + '>' + b, self.table[a][b])

    def family(self, main):
        def sub(k):
            default = RARE if k == 'c' else self.cfg.get('subMode', RARE)
            value = self.cfg.get('sub', {}).get(k, default)
            return main[k] if value == 'same' else value

        # Pick the lower incoming edge independently in each pedigree. Choosing
        # the minimum after adding the sub-species would overstate some scores.
        def subtotal(group, parent, father, mother):
            child, p = group['c'], group[parent]
            return self.direct(child, p) + sum(
                min(self.direct(child, group[g]), self.direct(p, group[g])) for g in (father, mother))

        parts = (main, {k: sub(k) for k in FAMILY})
        pair = sum(self.direct(t['p1'], t['p2']) for t in parts)
        a = sum(subtotal(t, 'p1', 'g1', 'g2') for t in parts) + self.counts['a'] + self.cfg.get('x1', 0)
        b = sum(subtotal(t, 'p2', 'g3', 'g4') for t in parts) + self.counts['b'] + self.cfg.get('x2', 0)
        left = a + self.noble[self.stars['a']]
        right = b + self.noble[self.stars['b']]
        total = a + b + pair + self.noble[sum(self.stars.values())] + self.cfg.get('xt', 0)
        return left, right, pair, total

    def column(self, family, slot):
        if slot in ('g1', 'g2'):
            return {n: self.direct(family['c'], n) for n in self.table}
        index = 0 if slot == 'p1' else 3
        return {n: self.family({**family, slot: n})[index] for n in self.table}


def examples(data):
    # These examples distinguish one-sided scores from globally optimized totals,
    # distinguish the parent-to-parent direction, and catch double-counted stars.
    plain = Scores(data, {})
    golem = {**BASE, 'p1': 'ナーガ', 'p2': 'アーク', **dict.fromkeys(('g1', 'g2', 'g3', 'g4'), 'ゴーレム')}
    assert plain.family(golem) == (206, 198.5, 67, 471.5)
    assert plain.column(golem, 'p2')['ドラゴン'] == 468
    assert plain.family(BASE) == (207.5, 202, 83, 492.5)
    assert Scores(data, BONUS).family(BASE) == (319.5, 268.5, 83, 670)
    assert Scores(data, MIXED).family(BASE) == (212.5, 201, 66, 479.5)
    assert Scores(data, AUTO).family(BASE) == (225, 212, 83, 520)
    assert Scores(data, {'subMode': 'same'}).family(BASE)[3] == 511.5
    near = Scores(data, CORRECTIONS).family(BASE)
    assert math.isclose(near[0], 210.96) and math.isclose(near[3], 490.96)
    assert Scores(data, {'ov': {'ユグドラシル>キジン': 31}}).family(BASE)[3] == 472.5
    assert plain.family(dict.fromkeys(FAMILY, 'ザン')) == (156, 156, 52, 364)
    print('PASS independent examples from original directed scores and noble table')


def grade(value, thresholds):
    return sum(value >= edge for edge in thresholds)


SIDE = (111, 161, 211, 261, 311)
PAIR = (38, 55, 71, 87)
TOTAL = (258, 375, 491, 612, 660.5)


def exercise(browser, root, data, width, exhaustive):
    page, errors = local_page(browser, root, width, SIZES[width])
    loc = page.locator
    page.goto(URL + '#home')
    inspected = 0

    def state():
        return page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')

    def start(label, options=None):
        if options is not None:
            # A prior quick-reference workspace retains its own calculation settings.
            prefs = {'v3': 1, 'view': 'home', 'kin': {'c': 'ピクシー'}, 'gsame1': 1, 'diff2': False, **options}
            page.evaluate('p=>localStorage.setItem("lmf_aisho_v1", JSON.stringify(p))', prefs)
            page.goto(URL + '?lineage=' + label + '#home')
        loc('#nav [data-tab=ref]').tap()
        expect(loc('#kinRank')).to_be_visible()
        expect(loc(CHILD)).to_be_visible()
        assert not errors, (label, errors)
        return Scores(data, options or {}), state()

    def choose(slot, name):
        row = loc(f'#kinRank [data-kin-slot="{slot}"][data-kin-name="{name}"]')
        if row.get_attribute('aria-pressed') != 'true':
            row.tap()
        expect(row).to_have_attribute('aria-pressed', 'true')

    def detail():
        if not loc('[data-kin-sync]').is_visible():
            loc('[data-kin-detail]').tap()
        expect(loc('[data-kin-sync]')).to_be_visible()

    def independent_right(g3, g4):
        detail()
        loc('[data-kin-sync]').tap()
        for slot, name in [('g3', g3), ('g4', g4)]:
            detail()
            pick_face(page, f'[data-kin-alt="{slot}"]', name)

    def inspect(scores, *, right=None, first=False, **expected):
        nonlocal inspected
        assert not errors, errors
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'), width
        rows = loc('#kinRank [data-kin-slot][data-kin-name]').evaluate_all("""rows => rows.map(row =>
            [row.dataset.kinSlot, row.dataset.kinName, row.dataset.kinValue,
             row.getAttribute('aria-pressed') === 'true',
             row.querySelector('[data-emblem]')?.dataset.emblem])""")
        family = {'c': loc(CHILD).get_attribute('value')}
        groups = {}
        for slot in COLUMNS:
            group = groups[slot] = [r for r in rows if r[0] == slot]
            assert len(group) == 34 and {r[1] for r in group} == set(data[0]), (width, slot, group)
            picked = [r[1] for r in group if r[3]]
            assert len(picked) == 1, (width, slot, picked)
            family[slot] = picked[0]
            if first:
                assert picked[0] == group[0][1], (slot, picked, group[:2])
        family['g3'], family['g4'] = right or (family['g1'], family['g2'])
        assert all(family[k] == v for k, v in expected.items()), (expected, family)
        for slot, group in groups.items():
            values = scores.column(family, slot)
            previous = math.inf
            for index, (_, name, actual, _, emblem) in enumerate(group, 1):
                wanted = values[name]
                info = (width, family, slot, index, name, actual, wanted)
                assert actual and math.isclose(float(actual), wanted, rel_tol=0, abs_tol=1e-8), info
                assert wanted <= previous, ('wrong rank', previous, info)
                previous = wanted
                if emblem is not None and slot in ('p1', 'p2'):
                    assert int(emblem) == grade(wanted, SIDE if slot == 'p1' else TOTAL), (emblem, info)
        inspected += len(rows)
        return family

    def apply_and_undo(scores, family, before):
        # The quick reference may save its own UI choices, but cannot edit the
        # active combination or its bonuses while the user is still browsing.
        fields = (*FAMILY, 'lk', 'diff', 'diff2', 'gm2', 'sub', 'subMode', 'ov', 'unit',
                  'x1', 'x2', 'xt', 'a3', 'a2', 'b3', 'b2', 'countMode', 'hd',
                  'an0', 'an1', 'an2', 'bn0', 'bn1', 'bn2')
        def unchanged():
            current = state()
            changes = {key: (before.get(key), current.get(key)) for key in fields
                       if before.get(key) != current.get(key)}
            assert not changes, changes

        unchanged()
        loc('[data-kin-apply]').tap()
        expect(loc('#res .agNowBadge')).to_be_visible()
        saved = state()
        assert {k: saved[k] for k in FAMILY} == family, (family, saved)
        assert saved['view'] == 'plan' and saved['step'] == 3 and not saved['rev']
        expected = scores.family(family)
        # Verify both one-parent judgments, the directed pair and the final meter.
        lines = loc('#rjudge tr .v').evaluate_all("""rows => rows.map(r =>
            [parseFloat(r.textContent), +r.querySelector('[data-emblem]').dataset.emblem])""")
        assert len(lines) == 4, lines
        for (value, rank), target, limits in zip(lines, expected, (SIDE, SIDE, PAIR, TOTAL)):
            assert math.isclose(value, target, abs_tol=0.05) and rank == grade(target, limits), (lines, expected)
            assert grade(value, limits) == rank, ('display rounded across boundary', lines, expected)
        assert math.isclose(float(loc('#res .agNowBadge strong').inner_text()), expected[3], abs_tol=0.05)
        loc('#affResultUndo button').tap()
        expect(loc('#kinRank')).to_be_visible()
        unchanged()
        assert not errors, errors

    scores, original = start('fresh')
    optimum = inspect(scores, c='ピクシー')
    assert scores.family(optimum)[3] == max(
        scores.family(dict(c='ピクシー',p1=a,p2=b,g1=g,g2=g,g3=g,g4=g))[3]
        for a in data[0] for b in data[0] for g in data[0])
    # The top row in each lane can still be selected explicitly.
    for k in ('g1','p1','p2'):
        loc(f'#kin{k} button').first.tap()
    initial = inspect(scores, first=True)
    loc('[data-ref-reset]').tap()
    assert inspect(scores)==optimum
    assert initial['g1'] == initial['g2']
    if exhaustive:
        for child in data[0]:
            pick_face(page, CHILD, child)
            selected = inspect(scores, c=child)
            assert selected['g1'] == selected['g2'], selected
        print('PASS all 34 children × 4 columns × 34 eligible bloodlines')

    pick_face(page, CHILD, 'ドラゴン')
    choose('g1', 'ゴーレム')
    choose('p1', 'ナーガ')
    choose('p2', 'アーク')
    inspect(scores, c='ドラゴン', g1='ゴーレム', g2='ゴーレム', p1='ナーガ', p2='アーク')
    choose('g1', 'ガリ')
    choose('p1', 'ユグドラシル')
    choose('p2', 'キジン')
    inspect(scores, g1='ガリ', g2='ガリ', p1='ユグドラシル', p2='キジン')
    loc('[data-kin-link]').tap()
    choose('g2', 'モノリス')
    inspect(scores, g1='ガリ', g2='モノリス')
    loc('[data-kin-link]').tap()
    choose('g1', 'ジョーカー')
    inspect(scores, g1='ジョーカー', g2='ジョーカー')
    choose('g1', 'ガリ')
    loc('[data-kin-link]').tap()
    inspect(scores, g1='ガリ', g2='モノリス')
    independent_right('キジン', 'ザン')
    inspect(scores, g1='ガリ', g2='モノリス', right=('キジン', 'ザン'))
    detail()
    loc('[data-kin-sync]').tap()
    inspect(scores, g1='ガリ', g2='モノリス')
    loc('[data-kin-sync]').tap()
    inspect(scores, g1='ガリ', g2='モノリス', right=('キジン', 'ザン'))
    loc('[data-kin-sync]').tap()
    independent_right('ジョーカー', 'ハム')
    right = ('ジョーカー', 'ハム')
    choose('g1', 'ザン')
    inspect(scores, g1='ザン', g2='モノリス', right=right)
    choose('g1', 'ガリ')
    choose('p1', 'デュラハン')
    inspect(scores, g1='ガリ', g2='モノリス', p1='デュラハン', right=right)
    choose('p1', 'ユグドラシル')
    choose('p2', 'キジン')
    family = inspect(scores, right=right, **{**BASE, 'g2': 'モノリス', 'g4': 'ハム'})
    assert scores.family(family)[3] == 481
    apply_and_undo(scores, family, original)

    scores, original = start('same', {})
    pick_face(page, CHILD, 'ザン')
    for slot in ('g1', 'p1', 'p2'):
        choose(slot, 'ザン')
    family = inspect(scores, **dict.fromkeys(FAMILY, 'ザン'))
    apply_and_undo(scores, family, original)

    if exhaustive:
        # Include a prior plan with locked slots. A distinct second pair must
        # survive an initial gm2=same, and undo must restore that prior setting.
        previous = dict(c='ハム', lastC='ハム', p1='ピクシー', g1='ガリ', g3='ガリ',
                        lk={'p1': True, 'g1': True, 'g3': True}, gm2='same')
        cases = [('bonuses', BONUS), ('sub', MIXED), ('same-sub', {'subMode': 'same'}),
                 ('correction', CORRECTIONS), ('tournaments', AUTO),
                 ('override', {**previous, 'ov': {'ユグドラシル>キジン': 31, 'キジン>ユグドラシル': 60}})]
        for label, options in cases:
            scores, original = start(label, options)
            pick_face(page, CHILD, BASE['c'])
            choose('g1', BASE['g1'])
            independent_right(BASE['g3'], BASE['g4'])
            choose('p1', BASE['p1'])
            choose('p2', BASE['p2'])
            family = inspect(scores, right=(BASE['g3'], BASE['g4']), **BASE)
            apply_and_undo(scores, family, original)
            print('PASS', label, scores.family(family))
    print(f'PASS {width}×{SIZES[width]}: {inspected} row values, selections, ordering, links, apply, undo')
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--width', type=int, choices=SIZES)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    parser.add_argument('--examples-only', action='store_true')
    args = parser.parse_args()
    data = source_data((args.root / 'index.html').read_text())
    examples(data)
    if not args.examples_only:
        with sync_playwright() as pw:
            browser = (pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine == 'webkit'
                       else pw.chromium.launch(executable_path=args.chromium))
            for width in ([args.width] if args.width else SIZES):
                exercise(browser, args.root.resolve(), data, width, width == (args.width or 390))
            browser.close()
