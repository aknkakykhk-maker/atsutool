"""Extract only numerical tournament effects and the skill category for local search.

Usage: python tools/build_tournament_effects.py mirror/ikusei/hiden-kouka.html [--check]
Source: https://line-monster-farm-tetteikouryaku.com/ikusei/hiden-kouka.html
No network, private files, ability descriptions or acquisition instructions.
"""
import argparse
import ast
from collections import defaultdict
import html
import json
from pathlib import Path
import re

INDEX = Path(__file__).resolve().parents[1] / 'index.html'
STATS = ('ライフ', 'ちから', 'かしこさ', '命中', '回避', '丈夫さ', '全ステータス')


def effects(cells):
    if all('ひらめき' in value for value in cells):
        return []
    # A single bonus may apply to multiple stats, and different stats can
    # receive different bonuses at the same star level.
    stats = defaultdict(list)
    for cell in cells:
        seen = set()
        for names, amount in re.findall(r'([^+0-9、]+)\+([0-9]+)', cell):
            for stat in names.strip('／').split('／'):
                if stat not in STATS or stat in seen:
                    raise ValueError(cell)
                stats[stat].append(int(amount))
                seen.add(stat)
        if not seen:
            raise ValueError(cell)
    groups = defaultdict(list)
    for name, values in stats.items():
        if len(values) != 3 or sorted(values) != values:
            raise ValueError((name, values))
        groups[tuple(values)].append(name)
    return [[names, *levels] for levels, names in groups.items()]


def extract(page, names):
    rows = re.findall(r'<tr data-item[^>]+data-cat="1"[^>]*>(.*?)</tr>', page, re.S)
    lookup = {}
    for row in rows:
        cells = [html.unescape(re.sub(r'<.*?>', '', cell)).strip()
                 for cell in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
        if len(cells) != 5 or cells[0] in lookup:
            raise ValueError(cells[0])
        lookup[cells[0]] = effects(cells[1:4])
    if set(lookup) != set(names) or len(names) != len(lookup):
        raise ValueError('Check tournament names and missing rows')
    return {name: lookup[name] for name in names}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    source = INDEX.read_text()
    names = ast.literal_eval(re.search(r'const TA=(\[.*?\]);', source)[1])
    data = extract(args.source.read_text(), names)
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    marker = r'const tournamentEffects=.*?;'
    assert len(re.findall(marker, source)) == 1
    generated = re.sub(marker, lambda _: 'const tournamentEffects='+payload+';', source)
    if args.check:
        assert source == generated, 'Rebuild tournament effects'
    else:
        INDEX.write_text(generated)
    print(len(data), 'tournaments,', sum(bool(d) for d in data.values()), 'stat bonuses,',
          sum(not d for d in data.values()), 'skill effects')
