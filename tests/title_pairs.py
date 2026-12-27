"""札の名前と、かな1字だけ違う名前の総当たり。作った札だけを使う。

python tests/title_pairs.py [--site 比べる版] [--seeds 21 22] [--report]
辞書の名前の1字を、濁点・半濁点・小書きの違う字に替えた札を描き、辞書の名前だと決めた数を数える。
「ノラモン」と「能力」は0でなければ失敗。「大会」は実画面の見本との一致も使う読み方で、
この検査の書体では実力を測れないので、数だけを出す。
"""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KANA = ['カガ', 'キギ', 'クグ', 'ケゲ', 'コゴ', 'サザ', 'シジ', 'スズ', 'セゼ', 'ソゾ', 'タダ', 'チヂ', 'ツヅッ', 'テデ', 'トド',
        'ハバパ', 'ヒビピ', 'フブプ', 'ヘベペ', 'ホボポ', 'ヤャ', 'ユュ', 'ヨョ', 'ウゥヴ', 'アァ', 'イィ', 'エェ', 'オォ']


def parts():
    """title_ocr.py の札の描き方と読み方をそのまま使う。"""
    text = (HERE / 'title_ocr.py').read_text()
    space = {'__file__': str(HERE / 'title_ocr.py'), '__name__': 'titles'}
    exec(compile(text[:text.index('with tempfile.TemporaryDirectory()')], 'title_ocr.py', 'exec'), space)
    return space


def names(words):
    out = []
    for w in (w for w in words if len(w) <= 8 and '・' not in w):
        out.append(w)
        for i, c in enumerate(w):
            for d in next((g for g in KANA if c in g), ''):
                v = w[:i] + d + w[i + 1:]
                if d != c and v not in words:
                    out.append(v)
    return list(dict.fromkeys(out))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--site', type=Path, default=HERE.parent)
    p.add_argument('--seeds', type=int, nargs='+', default=[21, 22])
    p.add_argument('--report', action='store_true')
    args = p.parse_args()
    root, sys.argv = args.site.resolve(), ['title_ocr.py']
    lib = parts()
    with tempfile.TemporaryDirectory() as tmp, lib['sync_playwright']() as pw:
        tmp = Path(tmp)
        for folder in ('assets', 'ocr', 'guide'):
            shutil.copytree(root / folder, tmp / folder)
        html, marker = (root / 'index.html').read_text(), 'window.__SHOT={readShot,assemble,ready:loadTemplates};'
        assert html.count(marker) == 1
        (tmp / 'index.html').write_text(html.replace(marker, lib['INJECT'] + 'window.__words=detailWords;' + marker))
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        with lib['site'](browser, tmp) as page:
            page.set_default_timeout(600000)
            words = page.evaluate('()=>window.__words')
            group = {k: names(words[k]) for k in ('ノラモン', '能力', 'gray')}
            total = {k: dict(known=0, read=0, near=0, wrong=[]) for k in group}
            for seed in args.seeds:
                for style in list(lib['variations'](seed))[::4]:
                    for kind, labels in group.items():
                        for row in page.evaluate(lib['RENDER'], [{kind: labels}, lib['COLORS'], style]):
                            got, t = page.evaluate('row=>testTitles([row])', row), total[kind]
                            t['known' if got['known'] else 'near'] += 1
                            t['read'] += got['accepted'] - len(got['errors'])
                            t['wrong'] += got['errors']
        browser.close()
    for kind, t in total.items():
        print(f"{'大会' if kind == 'gray' else kind}: 辞書の名前 {t['known']}枚中 {t['read']}枚を読めた　1字違い {t['near']}枚中 {len(t['wrong'])}枚を辞書の名前と決めた", sorted({tuple(e) for e in t['wrong']})[:12] or '', flush=True)
    bad = [e for k in ('ノラモン', '能力') for e in total[k]['wrong']]
    assert args.report or not bad, bad


if __name__ == '__main__':
    main()
