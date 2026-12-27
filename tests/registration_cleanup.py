"""Offline Chromium checks for screenshot registration and temporary image cleanup.

Keep the companion .js file beside this script, with the same base name.
Run with --root PATH for any checkout, or from tests/ with no arguments.
--measure samples the main V8 heap, excluding worker and native browser memory.
Every test uses a clean browser profile and generates its own synthetic data.
"""
import argparse
import json
from pathlib import Path
import shutil
from statistics import median
import time
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(__file__).with_suffix('.js')
URL = 'http://localhost/index.html'
CASES = (
    'branches', 'stop', 'failure', 'append', 'unsupported', 'manual', 'auto',
    'cancel', 'skipbad', 'stale', 'stale_cancel', 'quota', 'saved', 'partial',
    'corrupt', 'fresh', 'abandoned', 'broken', 'retained', 'face',
    'whole', 'full_images', 'full_auto', 'pending_edit', 'rename', 'slot_link',
)


def routes(root):
    html = (root / 'index.html').read_text(encoding='utf-8')
    at = html.rindex('\n}\n</script>')
    html = html[:at] + '\n' + SCRIPT.read_text(encoding='utf-8') + '\n' + html[at:]

    def serve(route):
        url = urlsplit(route.request.url)
        if url.scheme in ('blob', 'data'):
            return route.continue_()
        if url.hostname != 'localhost':
            return route.abort()
        if url.path == '/index.html':
            return route.fulfill(content_type='text/html', body=html)
        path = (root / url.path.lstrip('/')).resolve()
        if path.is_relative_to(root) and path.is_file():
            return route.fulfill(path=path)
        return route.abort()

    return serve


def open_registration(context):
    page = context.new_page()
    page.goto(URL + '#reg')
    page.evaluate('probe.prepare()')
    return page


def measure(page, runs):
    cdp = page.context.new_cdp_session(page)
    cdp.send('HeapProfiler.enable')

    def usage():
        values = cdp.send('Runtime.getHeapUsage')
        return {key: round(values[key] / 1048576, 2)
                for key in ('usedSize', 'backingStorageSize') if key in values}

    # Only the script's own synthetic 1170 x 2532 files are passed to the app.
    for mode, count in [('reject', 1), ('read', 1), ('reject', 8), ('read', 3)]:
        samples = []
        for _ in range(runs):
            page.evaluate('([mode,n])=>probe.timed(mode,n)', [mode, count])
            deadline = time.monotonic() + 120
            peak = usage()
            while not page.evaluate('probe.done'):
                if time.monotonic() > deadline:
                    raise TimeoutError('Synthetic screenshot batch timed out')
                for key, value in usage().items():
                    peak[key] = max(peak.get(key, 0), value)
                page.wait_for_timeout(35)
            result = page.evaluate('probe.timing')
            assert 'err' not in result and not result['urls'], result
            assert result['items' if mode == 'read' else 'bad'] == count, result
            page.evaluate('probe.cancel()')
            cdp.send('HeapProfiler.collectGarbage')
            samples.append({'ms': round(result['ms'], 1), 'peakMiB': peak, 'afterGcMiB': usage()})
        print(json.dumps({'mode': mode, 'count': count, 'medianMs': median(s['ms'] for s in samples),
                          'samples': samples}), flush=True)


def exercise(context, name, runs):
    page = open_registration(context)
    if name == 'measure':
        measure(page, runs)
        return
    if name != 'fresh':
        page.evaluate('probe.seed()')
        page.reload()
        page.evaluate('probe.prepare()')
    if name in ('stale', 'stale_cancel'):
        page.evaluate('probe.two()')
        other = open_registration(context)
        other.evaluate('probe.edit()')
        before = other.evaluate('localStorage.lmf_hiden_draft')
        page.evaluate('probe.skip()' if name == 'stale' else 'probe.cancel()')
        page.evaluate('probe.barrier()')
        result = other.evaluate('probe.inspect()')
        assert other.evaluate('localStorage.lmf_hiden_draft') == before
        assert result['temp'] == 2, result
    elif name in ('abandoned', 'fresh', 'broken', 'retained'):
        page.evaluate('name=>probe.old(name)', name)
        page.reload()
        page.evaluate('probe.prepare()')
        result = page.evaluate('probe.inspect()')
        assert result['temp'] == int(name in ('broken', 'retained')), result
    else:
        result = page.evaluate('name=>probe.check(name)', name)
    assert result['safe'] and result['seeded'] == (name != 'fresh'), result
    for field in ['orphan', 'missing', 'urls', 'busy', 'leakedCache']:
        assert not result[field], (field, result)
    assert result.get('expected', True), result
    if name == 'branches':
        print('Component checks', json.dumps(result['summary'], ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path, nargs='?', help=argparse.SUPPRESS)
    parser.add_argument('--root', type=Path, help='Directory containing index.html and ocr/')
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    parser.add_argument('--measure', action='store_true')
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--only', help='Comma-separated cases (' + ', '.join(CASES) + ')')
    args = parser.parse_args()
    root = (args.root or args.checkout or ROOT).resolve()
    if not (root / 'index.html').is_file():
        parser.error('Set --root to the checkout containing index.html.')
    if args.runs < 1:
        parser.error('--runs must be positive')
    cases = args.only.split(',') if args.only else CASES
    if set(cases) - set(CASES):
        parser.error('Unknown case in --only')
    serve = routes(root)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium,
                                     args=['--disable-background-networking',
                                           '--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE localhost'])
        try:
            for name in (['measure'] if args.measure else cases):
                ctx = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True,
                                          locale='ja-JP', service_workers='block')
                ctx.route('**/*', serve)
                errors = []
                ctx.on('page', lambda p: p.on('pageerror', lambda e: errors.append(str(e))))
                try:
                    exercise(ctx, name, args.runs)
                    assert not errors, (name, errors)
                    print('PASS', name, flush=True)
                except Exception:
                    print('FAIL', name, errors, flush=True)
                    raise
                finally:
                    ctx.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
