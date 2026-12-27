"""Additional paired tests for the parent power on illustrated detail screens.

Use --root CHECKOUT. --baseline OLD_CHECKOUT reruns both sources in the same
browser. --against OLD_REPORT compares saved results after verifying all frames.
Every image in these tests is synthetic. Numbers and OCR output stay in memory.
"""
import argparse
import collections
import importlib.util
import json
from pathlib import Path
import random
import shutil
import zlib

from playwright.sync_api import sync_playwright

GROUPS = ('fresh', 'partial', 'missing', 'location', 'light')
MODES = {
    'fresh': (),
    'partial': ('left', 'right', 'top', 'bottom', 'split', 'stripe'),
    'location': ('x-left', 'x-right', 'y-up', 'y-down', 'screen-up', 'screen-down'),
    'light': ('dim', 'bright', 'local-dim')
}
HERE = Path(__file__).resolve().parent


def load_harness(root):
    """Reuse the public suite's parser, instrumentation and local-only routes."""
    spec = importlib.util.spec_from_file_location('reference', root / 'tests/detail_numbers.py')
    suite = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(suite)
    start = suite.HARNESS.index('  async function make(')
    end = suite.HARNESS.index('  async function parse(', start)
    suite.HARNESS = suite.HARNESS[:start] + (HERE / 'render_holdout.js').read_text() + suite.HARNESS[end:]
    return suite


def generate(suite, seed, size, groups, check_all=False):
    # Generate every group in a fixed order, so subsets remain the same even
    # when only one family of tests is requested. Exclude the original suite.
    used = {'12345', *(r['value'] for r in suite.cases(20261227))}
    check = set()
    rows = []
    for group in GROUPS:
        rng = random.Random(f'holdout-v1:{seed}:{group}')
        for i in range(size):
            length = 4 + i % 3
            while True:
                value = str(rng.randint(10**(length-1), 10**length-1))
                if value not in used:
                    used.add(value)
                    break
            if group not in groups:
                continue
            # Counterparts share an identical label, font and placement except
            # for exactly the dimension under test.
            variants = [('control', 0)]
            if group == 'missing':
                variants.extend(('missing', p) for p in range(length))
                variants.append(('two-missing', (i//3) % (length-1)))
                if i == 0:
                    variants.append(('blank', 0))
            else:
                variants.extend((op, (i//3+j) % length) for j, op in enumerate(MODES[group]))
            for op, pos in variants:
                label = f'{group}-{i:03d}'
                uid = f'{label}/{op}-{pos}'
                key = (group, op)
                rows.append(dict(index=i, value=value, group=group, mode=group, operation=op,
                                 pos=pos, uid=uid, pair=label, check=check_all or key not in check))
                check.add(key)
    return rows


def sanitize(row):
    number, value, holes = row['number'], row['value'], row['holes']
    option, hint = row['options'], row['part'].replace('？', '?')
    if row['kind'] != 'detail':
        outcome = 'rejected'
    elif not number:
        outcome = 'held'
    elif holes:
        outcome = 'guessed'
    elif number != value:
        outcome = 'wrong'
    else:
        outcome = 'correct'
    hint_ok = (len(hint) == len(value) and hint.count('?') == 1 and
               all(c in (truth, '?') for c, truth in zip(hint, value)) and
               all(hint[i] == '?' for i in holes))
    if row['group'] == 'partial' and row['operation'] != 'control' and hint:
        hint_ok = hint_ok and hint.index('?') == row['pos']
    record = {k: row[k] for k in ('group', 'pair', 'uid', 'operation', 'pixels', 'font', 'check')}
    return dict(record, length=len(value), outcome=outcome, absent=bool(holes),
                wrong_auto=bool(number and number != value),
                incorrect_hint=bool(hint and not hint_ok), hint=bool(hint),
                options=bool(option), includes=bool(value in option),
                guess_match=bool(holes and number == value), uncertain=row['uncertain'])


def read(suite, browser, root, samples, guide):
    # Do not publish raw worker traces, even on mismatches.
    try:
        raw = suite.run(browser, root, samples, guide)
    except AssertionError:
        raise RuntimeError('Power-only and ordinary detail paths disagree') from None
    return [sanitize(r) for r in raw]


def summary(rows):
    states = collections.Counter(s['outcome'] for s in rows)
    return dict(total=len(rows), **{k: states[k] for k in ('correct', 'held', 'wrong', 'guessed', 'rejected')},
                wrong_auto=sum(s['wrong_auto'] for s in rows),
                hints=sum(s['hint'] for s in rows),
                bad_hints=sum(s['incorrect_hint'] for s in rows),
                held_offer=sum(s['outcome']=='held' and s['options'] for s in rows),
                held_hit=sum(s['outcome']=='held' and s['includes'] for s in rows))


def display(rows, verbose=False):
    controls = {s['pair']: s for s in rows if s['operation']=='control'}
    print('set              total exact held wrong guess reject bad-hints   paired-loss')
    def show(label, part):
        c = summary(part)
        clean = [s for s in part if s['operation'] != 'control' and not s['absent']
                 and controls[s['pair']]['outcome'] == 'correct']
        lost = sum(s['outcome'] != 'correct' for s in clean)
        fields = ' '.join(f'{c[k]:5}' for k in ('total','correct','held','wrong','guessed','rejected','bad_hints'))
        print(f'{label:16} {fields}     {lost}/{len(clean)}')
    show('all controls', list(controls.values()))
    for group in GROUPS:
        part = [s for s in rows if s['group']==group and (group=='fresh' or s['operation']!='control')]
        if not part:
            continue
        show(group, part)
        if verbose and group!='fresh':
            for op in dict.fromkeys(s['operation'] for s in part):
                show('  '+op, [s for s in part if s['operation']==op])
    show('all cases', rows)
    intact = [s for s in rows if s['operation'] == 'control' or s['group'] in ('location','light')]
    masked = [s for s in rows if s['absent']]
    partial = [s for s in rows if s['group'] == 'partial' and s['operation'] != 'control']
    for label, part, key in [('Fully visible, exact', intact, 'correct'),
                             ('Partially visible, exact', partial, 'correct'),
                             ('Missing digit, unsafe guesses', masked, 'guessed')]:
        if part:
            hits = sum(s['outcome'] == key for s in part)
            print(f'{label}: {hits}/{len(part)} ({100*hits/len(part):.1f}%)')
    result = summary(rows)
    print('Wrong automatic values (including absent digits):', result['wrong_auto'])
    print('Incorrect hints / all hints:', result['bad_hints'], '/', result['hints'])
    offered = summary([s for s in rows if not s['absent']])
    print('Held with an exact candidate / held with any candidates:',
          offered['held_hit'], '/', offered['held_offer'])
    print('Cross-checked with full detail path:', sum(s['check'] for s in rows))


def compare(old, new):
    groups = new['corpus']['groups']
    if not set(groups).issubset(old['corpus']['groups']) or dict(old['corpus'], groups=groups) != new['corpus']:
        raise ValueError('Inputs, guide, browser version or rendering script differ. Rerun both versions together.')
    a = [s for s in old['rows'] if s['group'] in groups]
    b = new['rows']
    if [(s['uid'],s['pixels']) for s in a] != [(s['uid'],s['pixels']) for s in b]:
        raise ValueError('Rendered inputs differ. Rerun both versions together.')
    changes = collections.Counter()
    bad, lost, fixed = [], [], []
    for before, after in zip(a,b):
        x, y = before['outcome'], after['outcome']
        if x != y:
            changes[(x,y)] += 1
        new_risk = (y in ('guessed','wrong','rejected') and x!=y or
                    after['wrong_auto'] and not before['wrong_auto'] or
                    after['incorrect_hint'] and not before['incorrect_hint'])
        if new_risk:
            bad.append(after['uid'])
        if x=='correct' and y!='correct':
            lost.append(after['uid'])
        if x!='correct' and y=='correct':
            fixed.append(after['uid'])
    print('Transitions', dict(changes))
    print('New unsafe or rejected:',len(bad),'lost exact:',len(lost),'gained exact:',len(fixed))
    return dict(risk=bad, lost=lost, restored=fixed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    ref = parser.add_mutually_exclusive_group()
    ref.add_argument('--baseline', type=Path)
    ref.add_argument('--against', type=Path)
    parser.add_argument('--group', choices=GROUPS, action='append')
    parser.add_argument('--seed', type=int, default=470291)
    parser.add_argument('--size', type=int, default=24, help='Unique labels per group, multiple of 3')
    parser.add_argument('--json', type=Path)
    parser.add_argument('--full', action='store_true')
    parser.add_argument('--verbose', action='store_true')
    parser.add_argument('--fail-on-regression', action='store_true')
    parser.add_argument('--strict', action='store_true', help='Reject any automatic guess, error or wrong hint')
    args = parser.parse_args()
    if args.size < 3 or args.size % 3 or args.size>300:
        parser.error('--size must be a multiple of 3 between 3 and 300')
    if args.fail_on_regression and not (args.baseline or args.against):
        parser.error('Select --baseline or --against')
    root = args.root.resolve()
    suite = load_harness(root)
    guide = root / suite.GUIDE.lstrip('/')
    groups = sorted(set(args.group or GROUPS))
    specs = generate(suite, args.seed, args.size, groups, args.full)
    old = json.loads(args.against.read_text()) if args.against else None
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                args=['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE localhost'])
        try:
            corpus = dict(version=1, groups=groups, size=args.size, seed=args.seed,
                          browser=browser.version, guide=zlib.crc32(guide.read_bytes()),
                          renderer=zlib.crc32((HERE/'render_holdout.js').read_bytes()))
            print(f"Header cases: {len(specs)}, paired values: {args.size*len(groups)}, Chromium {browser.version}", flush=True)
            if args.baseline:
                print('Baseline', flush=True)
                old = dict(corpus=corpus, rows=read(suite,browser,args.baseline.resolve(),specs,guide))
                display(old['rows'],args.verbose)
            print('Current', flush=True)
            current = dict(corpus=corpus, rows=read(suite,browser,root,specs,guide))
            display(current['rows'],args.verbose)
        finally:
            browser.close()
    current['summary'] = summary(current['rows'])
    if old:
        current['diff'] = compare(old,current)
    if args.json:
        args.json.write_text(json.dumps(current,indent=2))
    if args.fail_on_regression and (current['diff']['risk'] or current['diff']['lost']):
        raise SystemExit(1)
    if args.strict and any(s['outcome'] in ('wrong','guessed') or s['incorrect_hint'] for s in current['rows']):
        raise SystemExit(1)


if __name__=='__main__':
    main()
