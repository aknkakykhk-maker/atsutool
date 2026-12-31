"""相性データの版を、丸ごと切り替える。

  python3 tools/aisho.py                       版の一覧と、本体・ガイドが今の版と同じかの確認
  python3 tools/aisho.py 2026-12-27            その版に切り替える（戻す時も同じ）
  python3 tools/aisho.py --add 届いた値.json 2027-02-01 "名前"
                                               今の版を土台に、届いた値で新しい版のファイルを作る

元の値は data/aisho/版の名前.json。index.html と guide.html の「相性データ」の区切りの中は、
このファイルから作る。相性値・ノーブル★・共通秘伝・境目・注意書きは、必ず同じ版の物がそろって入る。
"""
import argparse
import json
from pathlib import Path
import re
import sys

from replace_files import replace_files

ROOT = Path(__file__).resolve().parents[1]
START = '// ===== 相性データ ここから =====\n'
END = '// ===== 相性データ ここまで ====='
MARKS = {'片親': ['△', '○', '◎', '☆', '王冠'], '両親': ['△', '○', '◎', '☆', '王冠'],
         '親①×親②': ['△', '○', '◎', '☆']}
NOTES = ['早引き表', '判定', '判定の線', '両親の王冠は仮', 'ガイドの判定', 'ザンの見出し', 'ザン']
# ガイドの「相性の仕組み」の図と、「この組み合わせを開く」で共有する例。
EXAMPLE = {
    'main': {'c': 'キュービ', 'p1': 'ライガー', 'g1': 'ハム', 'g2': 'ハム',
             'p2': 'ハム', 'g3': 'ライガー', 'g4': 'ライガー'},
    'sub': {'c': 'シンリュウ', 'p1': 'ディノ', 'g1': 'モノリス', 'g2': 'モノリス',
            'p2': 'モノリス', 'g3': 'ディノ', 'g4': 'ディノ'},
    'common': 4}


def folder(root=ROOT):
    return Path(root) / 'data/aisho'


def versions(root=ROOT):
    return sorted(p.stem for p in folder(root).glob('*.json'))


def check(data):
    """欠け、書き間違い、別の版との混ざりを、入れる前に止める。"""
    names, table = data['血統'], data['相性値_子から親']
    assert len(names) == len(set(names)) == 34, '血統は34種類'
    assert list(table) == names and all(list(row) == names for row in table.values()), '相性値の並びが血統と違う'
    values = [v for row in table.values() for v in row.values()]
    assert all(type(v) in (int, float) and 0 < v < 100 and v * 2 % 1 == 0 for v in values), '相性値は0.5刻み'
    # レアは32で固定。計算の決まりなので、版では変えない。
    assert data['サブレア_ノーブル_ロードの固定値'] == 32, 'レアは32固定'
    three, two = data['共通秘伝']['Ⅲ'], data['共通秘伝']['Ⅱ']
    assert three > two > 0, '共通秘伝の値'
    noble = data['ノーブル☆の合計ごとの加点_0から36']
    assert len(noble) == 37 and noble[0] == 0 and all(a < b for a, b in zip(noble, noble[1:])), 'ノーブル★は0〜36個'
    for name, marks in MARKS.items():
        edges = data['境目_以上'][name]
        assert list(edges) == marks and all(a < b for a, b in zip(edges.values(), list(edges.values())[1:])), name + 'の境目'
    ranges = data['ザンの範囲']
    if ranges:
        assert list(ranges) == names[:-1], 'ザンの範囲の並び'
        for name, row in ranges.items():
            for side, value in (('子がザン', table['ザン'][name]), ('親がザン', table[name]['ザン'])):
                low, high = row[side]
                assert low <= value <= high, f'ザンと{name}の値が範囲の外'
    assert list(data['注意書き']) == NOTES and data['版'] and data['名前'], '注意書き'
    return data


def load(version, root=ROOT):
    data = json.loads((folder(root) / f'{version}.json').read_text(encoding='utf-8'))
    assert data['版'] == version, 'ファイル名と版が違う'
    return check(data)


def dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')


def blocks(data, root=ROOT, *, images=None):
    """本体とガイドに入れる中身。1行ずつ読めるよう、名前と値だけで書く。"""
    names, edges, notes = data['血統'], data['境目_以上'], data['注意書き']
    marks = {'side': list(edges['片親'].values()), 'total': list(edges['両親'].values()),
             'pair': list(edges['親①×親②'].values())}
    base = {'id': data['版'], 'three': data['共通秘伝']['Ⅲ'], 'two': data['共通秘伝']['Ⅱ']}
    ranges = data['ザンの範囲']
    values = {**base, **marks, 'tentative': notes['両親の王冠は仮'],
              'notes': {'table': notes['早引き表'], 'judge': notes['判定'], 'line': notes['判定の線'],
                        'zanTitle': notes['ザンの見出し'], 'zan': notes['ザン']},
              'zanRange': ranges and {name: [row['子がザン'], row['親がザン']] for name, row in ranges.items()}}
    example = {**EXAMPLE, 'three': base['three'], 'two': base['two'], 'rare': 32,
               'marks': [[0, '×']] + [[v, m] for v, m in zip(marks['total'], ['△', '○', '◎', '☆', '👑'])]}
    table = data['相性値_子から親']
    matrix = {'m': names, 't': [[table[c][p] for p in names] for c in names]}
    # 図に必要な顔画像も本体の定義から取る。ガイドを開いた後の再取得は不要。
    html = (Path(root) / 'index.html').read_text(encoding='utf-8')
    icons = json.loads(re.search(r'^const IC=(.*);$', html, re.M)[1])
    if images is None:
        images = json.loads((Path(root) / 'data/guide-images.json').read_text(encoding='utf-8'))
    head = (f'// 手で直さない。元は data/aisho/{data["版"]}.json（{data["名前"]}）。\n'
            f'// 切り替えは python3 tools/aisho.py 版の名前。くわしくは docs/aisho-data.md\n')
    app = (head + 'const AISHO_EXAMPLE=' + dumps(example) + ';\n' + 'const AISHO=' + dumps(values) + ';\n' +
           '// 行が子、列が親。\n' +
           'const D=' + dumps(matrix) + ';\n' +
           'const NB=' + dumps(data['ノーブル☆の合計ごとの加点_0から36'][1:]) + ';\n')
    guide = head + 'const AISHO=' + dumps({**base, 'side': marks['side'], 'total': marks['total'],
                                          'noble': data['ノーブル☆の合計ごとの加点_0から36'],
                                          'note': notes['ガイドの判定']}) + ';\n'
    guide += 'const diagramData=' + dumps({'D': matrix, 'ex': example, 'icons': icons}) + ';\n'
    guide += 'const scoreImages=' + dumps(images.get(data['版'], {})) + ';\n'
    return {'index.html': app, 'guide.html': guide}


def split(text):
    assert text.count(START) == text.count(END) == 1, '相性データの区切りが見つからない'
    head, rest = text.split(START)
    body, tail = rest.split(END)
    return head, body, tail


def active(root=ROOT):
    """本体に入っている版。中身がその版の元の値と1字でも違えば止める。"""
    root = Path(root)
    bodies = {name: split((root / name).read_text(encoding='utf-8'))[1] for name in ('index.html', 'guide.html')}
    version = re.search(r'const AISHO=\{"id":"([^"]+)"', bodies['index.html'])[1]
    for name, body in blocks(load(version, root), root).items():
        assert bodies[name] == body, f'{name} の相性データが {version} と違う。python3 tools/aisho.py {version} で入れ直す'
    return version


def check_images(version, root=ROOT):
    """新しい値で撮る前や、画像が一部しかない状態では版を上げない。"""
    root = Path(root)
    table = json.loads((root / 'data/guide-images.json').read_text(encoding='utf-8'))
    assert version in table, f'{version} のガイドの画像が未登録です'
    keys = set(table['2026-12-31'])
    images = table[version]
    assert len(keys) >= 49 and (version == '2026-12-27' and not images or set(images) == keys), \
        f'{version} のガイドの画像がそろっていません'
    for key in sorted(keys):
        path = root / 'guide' / (images.get(key, key) + '.webp')
        assert path.is_file(), f'ガイドの画像がありません: {path}'


def use(version, root=ROOT):
    root, new = Path(root), {}
    for name, body in blocks(load(version, root), root).items():
        head, _, tail = split((root / name).read_text(encoding='utf-8'))
        new[name] = head + START + body + END + tail
    replace_files(root, new)


def write(data, root=ROOT):
    """差分が読めるよう、相性値は子1体を1行にする。"""
    one = lambda x: json.dumps(x, ensure_ascii=False)
    block = lambda x: '{\n' + ',\n'.join(f'  {one(k)}: {one(v)}' for k, v in x.items()) + '\n }'
    text = '{\n' + ',\n'.join(f' {one(k)}: {block(v) if isinstance(v, dict) else one(v)}' for k, v in data.items()) + '\n}'
    assert json.loads(text) == data
    (folder(root) / f'{data["版"]}.json').write_text(text + '\n', encoding='utf-8')


def add(path, version, name, root=ROOT):
    """届いた値に無い物（△など）は今の版から引き継ぐ。注意書きは、できたファイルを読んで直す。"""
    got, base = json.loads(Path(path).read_text(encoding='utf-8')), load(active(root), root)
    unknown = set(got) - set(base) - {'基準日'}
    assert not unknown, f'知らない項目: {unknown}'
    data = {k: got.get(k, v) for k, v in base.items()}
    edges = got.get('境目_以上', {})
    data['境目_以上'] = {k: {m: edges.get(k, {}).get(m, x) for m, x in v.items()} for k, v in base['境目_以上'].items()}
    data.update(版=version, 名前=name, ザンの範囲=got.get('ザンの範囲'))
    assert not (folder(root) / f'{version}.json').exists(), '同じ名前の版がある'
    write(check(data), root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('version', nargs='?', help='使う版の名前')
    parser.add_argument('--add', nargs=3, metavar=('届いた値.json', '版の名前', '名前'))
    args = parser.parse_args()
    try:
        if args.add:
            add(*args.add)
            print(f'data/aisho/{args.add[1]}.json を作った。注意書きを読んで直してから、python3 tools/aisho.py {args.add[1]}')
        if args.version:
            use(args.version)
        now = active()
        for v in versions():
            print('→' if v == now else '  ', v, load(v)['名前'])
    except (AssertionError, FileNotFoundError, KeyError, TypeError) as error:
        sys.exit(f'止めた: {type(error).__name__} {error}')
