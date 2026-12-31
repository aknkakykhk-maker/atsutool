"""Offline checks for the ten quick bonus selects, on results and in comparison.

python tests/bonus_select.py [--engine webkit] [--baseline /path/to/old/site]

Playwright selects an option without the iOS picker. This checks the page's
side of the interaction, including removal of a focused control and refocus.
"""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright
from compatibility import ROOT, URL, local_page, source_data
from score_rules import Rules

SIZES = {320: 568, 390: 844, 430: 932}
VALUES = {'a3': 1, 'a2': 2, 'an0': 1, 'an1': 2, 'an2': 3,
          'b3': 4, 'b2': 3, 'bn0': 4, 'bn1': 5, 'bn2': 6}

# Capture DOM identity and explicit focus calls, separately from native Tab.
# Changes and storage are checked after two frames, not inside the event handler.
INSTALL = """id => {
  const host = document.getElementById(id);
  const fields = () => [...host.querySelectorAll('select[data-affnum]')];
  const focus = HTMLSelectElement.prototype.focus;
  let calls = [], changes = [], before, pos;
  HTMLSelectElement.prototype.focus = function (...args) {
    if (this.dataset.affnum) calls.push(this.dataset.affnum);
    return focus.apply(this, args);
  };
  host.addEventListener('change', e => changes.push(e.target.dataset.affnum), true);
  const position = e => [e.getBoundingClientRect().top, scrollY, host.scrollTop];
  window.bonusCheck = {
    start(e) {
      before = fields();
      pos = position(e);
      calls = []; changes = [];
      return [document.activeElement === e, before.map(f => f.dataset.affnum)];
    },
    async read(key) {
      await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
      const current = fields(), active = current.find(e => e.dataset.affnum === key);
      const saved = JSON.parse(localStorage.lmf_aisho_v1);
      const scores = host.querySelectorAll(id === 'res' ? '.agNowBadge strong'
          : '.acPreview .acNumbers span:last-child b');
      return {
        changes, calls, focused: document.activeElement === active,
        replaced: before.filter((e, i) => !e.isConnected || current[i] !== e).length,
        values: current.map(e => {
          const k = e.dataset.affnum;
          return [k, +e.value, +document.getElementById(k).value, +saved[k]];
        }),
        scores: [...scores].map(e => parseFloat(e.textContent)),
        shifts: position(active).map((v, i) => Math.round(v - pos[i])),
      };
    }
  };
}"""


def exercise(browser, root, width, compare, baseline, rules):
    page, errors = local_page(browser, root, width, SIZES[width], scale=2)
    host = 'affCompareBody' if compare else 'res'
    label = ('before' if baseline else 'after', width, host)
    base = ([rules.best('ドラゴン', parent)[0][0] for parent in ('ユグドラシル', 'デュラハン')] if compare else
            [rules.best('ドラゴン')[0][0]])

    def tap(css):
        page.locator(css).first.tap()

    page.goto(URL + '#plan')
    tap('#lc [data-c=ドラゴン]')
    if compare:
        tap('#pick [data-aff-mode]')
        tap('#l1 [data-n=ユグドラシル]')
        tap('[data-ac-next]')
        tap('#l1 [data-n=デュラハン]')
        tap('#affCompareBody [data-ac-adjust]')
    else:
        tap('[data-opt]')
        if not baseline:
            tap('[data-combo-pick="0"]')
    page.evaluate(INSTALL, host)
    if page.locator(f'#{host} .aqAll').count():
        # The ten selects are folded under the gauge buttons since v10.
        tap(f'#{host} .aqAll summary')
    fields = page.locator(f'#{host} select[data-affnum]')
    assert fields.count() == 10, label
    fields.first.focus()
    expected = dict.fromkeys(VALUES, 0)
    replaced = calls = 0
    shifts = []
    for index, (key, value) in enumerate(VALUES.items()):
        field = fields.nth(index)
        field.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
        # A keyboard step immediately after each selection must use the same
        # active control, without a second click or a scripted focus.
        step = -1 if value == 6 else 1
        for action, target in [('select', value), ('ArrowDown' if step > 0 else 'ArrowUp', value + step)]:
            start = field.evaluate('e => bonusCheck.start(e)')
            assert start == [True, list(VALUES)], (label, key, action, start)
            if action == 'select':
                field.select_option(str(target))
            else:
                page.keyboard.press(action)
            row = page.evaluate('key => bonusCheck.read(key)', key)
            expected[key] = target
            gain = rules.gain(expected['a3'] + expected['b3'], expected['a2'] + expected['b2'],
                              sum(v for k, v in expected.items() if 'n' in k))
            detail = (label, key, action, row, errors)
            assert not errors and row['changes'] == [key], detail
            assert row['values'] == [[k, v, v, v] for k, v in expected.items()], detail
            assert row['scores'] == [x + gain for x in base], detail
            assert row['focused'], detail
            replaced += bool(row['replaced'])
            calls += len(row['calls'])
            shifts.append(row['shifts'])
            if not baseline:
                assert not row['replaced'] and not row['calls'], detail
        if index + 1 < len(VALUES):
            page.keyboard.press('Tab')
    # The first result edit dismisses the undo strip. The document may scroll
    # to compensate, so measure the visible field as well as the scroll offsets.
    maxima = [max(map(abs, axis)) for axis in zip(*shifts)]
    print(*label, 'changes', len(shifts), 'replacements', replaced,
          'focus()', calls, 'max shift (field, page, sheet)', maxima, flush=True)
    if baseline:
        assert replaced and calls, label
    else:
        assert maxima[0] <= 2 and maxima[2] <= 2, (label, shifts)
    if compare:
        tap('#acDone')
        assert page.locator('.acTotal b').all_text_contents() == [f'{x + gain:g}' for x in base]
    assert not errors, (label, errors)
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    parser.add_argument('--width', type=int, choices=SIZES)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = (pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine == 'webkit'
                   else pw.chromium.launch(executable_path=shutil.which('chromium')))
        for root, baseline in [(args.baseline, True), (args.root, False)]:
            if root is None:
                continue
            source_data((root / 'index.html').read_text())
            rules = Rules.of(root)
            for width in ([args.width] if args.width else SIZES):
                for compare in (False, True):
                    exercise(browser, root.resolve(), width, compare, baseline, rules)
        browser.close()
