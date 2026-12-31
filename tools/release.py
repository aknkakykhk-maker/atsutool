"""本体、ガイド、更新告知の版を同時に進める。"""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re

import aisho
from replace_files import replace_files

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('version', help='新しい版の識別子')
parser.add_argument('message', help='ホームに出す変更点（200文字以内）')
args = parser.parse_args()
if not re.fullmatch(r'v[a-zA-Z0-9_.-]{1,64}', args.version) or not 1 <= len(args.message.strip()) <= 200:
    parser.error('版またはお知らせを確認してください')
updated = datetime.now(timezone(timedelta(hours=9))).strftime('%Y/%m/%d %H:%M')
paths = ('index.html', 'guide.html', 'README.md', 'docs/walkthrough.md', 'tests/guide_cache.py')
files = {p: (root/p).read_text(encoding='utf-8') for p in paths}
old = re.search(r'guide\.html\?v=([\w.-]+)', files['index.html'])[1]
stamp = re.search(r"const APP_UPDATED='([^']+)'", files['index.html'])[1]
if args.version == old or updated <= stamp:
    parser.error('新しい版と、前回より後の更新日時が必要です')
try:
    active = aisho.active(root)  # 本体とガイドの相性データが、同じ版の元の値どおりか
    aisho.check_images(active, root)
except AssertionError as error:
    parser.error(str(error))
release = dict(version=args.version, updated=updated, message=args.message.strip())
# 過去の版・日時はそのまま履歴に残し、リンクと本体の版だけを置き換える。
prefix, body = files['index.html'].split('\nconst RELEASE_LOG=', 1)
log_line, suffix = body.split('\n', 1)
history = json.loads(log_line.removesuffix(';'))
if history[0] != json.loads((root / 'version.json').read_text(encoding='utf-8')) or history[0]['version'] != old:
    parser.error('更新履歴と直前の版が一致しません')
if any(row['version'] == args.version for row in history):
    parser.error('過去と重複しない版を指定してください')
history.insert(0, release)
encoded = json.dumps(history, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
for p in paths:
    if old not in files[p]:
        parser.error(f'{p} の版が本体と一致しません')
    if p != 'index.html':
        files[p] = files[p].replace(old, args.version)
files['index.html'] = (prefix.replace(old, args.version) + '\nconst RELEASE_LOG=' + encoded + ';\n' +
                       suffix.replace(old, args.version).replace(f"const APP_UPDATED='{stamp}'", f"const APP_UPDATED='{updated}'"))
files['version.json'] = json.dumps(release, ensure_ascii=False, indent=2) + '\n'
replace_files(root, files)
print(updated, args.version)
