"""本体、ガイド、更新告知の版を同時に進める。"""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re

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
for p in paths:
    if old not in files[p]:
        parser.error(f'{p} の版が本体と一致しません')
    files[p] = files[p].replace(old, args.version)
files['index.html'] = files['index.html'].replace(f"const APP_UPDATED='{stamp}'", f"const APP_UPDATED='{updated}'")
release = dict(version=args.version, updated=updated, message=args.message.strip())
files['version.json'] = json.dumps(release, ensure_ascii=False, indent=2) + '\n'
for p, content in files.items():
    (root/p).write_text(content, encoding='utf-8')
print(updated, args.version)
