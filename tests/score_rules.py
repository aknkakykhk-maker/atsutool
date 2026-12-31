"""検査で使う相性データの決まり。画面の計算は使わず、ここと data/aisho の表だけで点を出す。

新しい版を足したら RULES に1つ足す。版を戻しても、同じ検査がその版の点数で動く。
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

RARE = 'レア等'
SLOTS = ('p1', 'g1', 'g2', 'p2', 'g3', 'g4')
RANKS = ['×', '△', '○', '◎', '☆', '王冠']
# 表とノーブル★は、確かめた時の指紋。1マスでも変わると止まる。変える時は元の資料と突き合わせてから。
# 境目は、片親・両親・親①×親②の順に △ ○ ◎ ☆ 王冠 の下限。
RULES = {
    '2026-12-31': dict(
        table='d4b10f6471bb40978028527657ffd399b7babe6a15792e1f2843213f8d294cf5',
        noble='ff5900d1cf3dd16c475bf307bddef149e55f0fd57bc9ea700c1a2abfed60fbcf',
        zan='74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b',
        three=10, two=4,
        j1=[111, 159, 209, 258, 297], j2=[258, 378, 487, 587, 626], jp=[38, 55, 71, 87]),
    # 1919529 から使っていた値。
    '2026-12-27': dict(
        table='5c34fbd47c2f41a9bcd7b218bc12554275db77685d8519deff77505ed4d76ba1',
        noble='7a82501377fff5d6ac4d216e5b19ebdf1212b2490e68c63fee93433c796aded2',
        zan='1c93307d8d0574b326a3c12066731b8f9b1617478174d8098e1af7f91288ebd7',
        three=12.5, two=5,
        j1=[111, 161, 211, 261, 311], j2=[258, 375, 491, 612, 660.5], jp=[38, 55, 71, 87]),
}


def digest(value):
    text = json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(re.sub(r'(\d)\.0(?!\d)', r'\1', text).encode()).hexdigest()


def literal(html, name):
    return json.loads(re.search(r'^const ' + name + r'=(.*);$', html, re.M)[1])


@contextmanager
def matching(root, reference):
    """前の画面と丸ごと比べる検査用。相性データの版が違えば、root の写しを前の版に切り替えて渡す。"""
    root, version = Path(root), Rules.of(reference).version
    if Rules.of(root).version == version:
        yield root
        return
    sys.path.insert(0, str(root / 'tools'))
    import aisho
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder).resolve() / 'site'
        shutil.copytree(root, copy, ignore=shutil.ignore_patterns('.git', 'guide', 'docs', 'ocr', 'tests'))
        aisho.use(version, copy)
        yield copy


class Rules:
    """本体に入っている版の、表と決まり。"""

    def __init__(self, html):
        # 版の区切りが入る前のサイトは、2026-12-27 の版と同じ値。
        app = (literal(html, 'AISHO') if '\nconst AISHO=' in html else
               {'id': '2026-12-27', 'zanRange': literal(html, 'ZR')})
        self.version, self.zan = app['id'], app['zanRange']
        rule = RULES[self.version]
        data = literal(html, 'D')
        self.names, self.table, self.stars = data['m'], data['t'], literal(html, 'NB')
        for name, value in (('table', data), ('noble', self.stars), ('zan', self.zan)):
            assert digest(value) == rule[name], (self.version, name, digest(value))
        self.three, self.two = rule['three'], rule['two']
        self.marks = {k: rule[k] for k in ('j1', 'j2', 'jp')}
        self.at = {name: i for i, name in enumerate(self.names)}

    @classmethod
    def of(cls, root):
        return cls((Path(root) / 'index.html').read_text(encoding='utf-8'))

    def w(self, child, parent):
        return 32 if RARE in (child, parent) else self.table[self.at[child]][self.at[parent]]

    def gain(self, three=0, two=0, stars=0):
        """共通Ⅲ・共通Ⅱ・ノーブル★で上がる相性。"""
        return three * self.three + two * self.two + ([0] + self.stars)[stars]

    def side(self, child, parent, father, mother):
        """サブがレアの片親。"""
        return self.w(child, parent) + 96 + sum(min(self.w(child, g), self.w(parent, g)) for g in (father, mother))

    def total(self, child, family):
        p1, g1, g2, p2, g3, g4 = family
        return self.side(child, p1, g1, g2) + self.side(child, p2, g3, g4) + self.w(p1, p2) + 32

    def grand(self, child, parent):
        """その親に一番高い祖父母。同点なら図鑑の順で先の血統。"""
        return max(self.names, key=lambda g: min(self.w(child, g), self.w(parent, g)))

    def best(self, child, parent=None):
        """サブがレアの時の合算順。親①と親②を入れ替えただけの組は、高い方だけ。parent は親①を決めた時。"""
        half = {p: (p, self.grand(child, p), self.grand(child, p)) for p in self.names}
        rows = sorted(((self.total(child, half[a] + half[b]), half[a] + half[b])
                       for a in ([parent] if parent else self.names) for b in self.names), key=lambda row: -row[0])
        seen, out = set(), []
        for total, family in rows:
            pair = frozenset((family[0], family[3]))
            if pair not in seen:
                seen.add(pair)
                out.append((total, family))
        return out

    def ranked(self, name, parent=False):
        """早引き表の1体ずつの順位。name が子の時の親、parent なら name が親の時の子。"""
        value = (lambda n: self.w(n, name)) if parent else (lambda n: self.w(name, n))
        return sorted(((value(n), n) for n in self.names if n != name), key=lambda row: -row[0])

    def mark(self, kind, value):
        return RANKS[sum(value >= edge for edge in self.marks[kind])]
