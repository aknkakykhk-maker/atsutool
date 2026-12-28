"""Colourless distance techniques, colour lookalikes and old backup compatibility.

Only illustrated test data. Does not estimate accuracy on game screenshots.
"""
from pathlib import Path
import shutil
import tempfile

from title_pairs import parts

ROOT = Path(__file__).resolve().parents[1]
CHECK = """
window.checkTech = () => {
  const valid = ['零','近','中','遠'].flatMap(c=>['','赤','青','黄','緑','白','黒'].map(
    t=>c+'距離技'+(t?'（'+t+'）':'')));
  const names = irKnownNames('技');
  if(names.length!==valid.length||valid.some(n=>!names.includes(n)))return false;
  const old='近距離技（桃）',m={t:[]};
  if(putPending(m,'技',old,2))return false;
  if(!putPending(m,'技','近距離技',2)||!putPending(m,'技','近距離技（黄）',3))return false;
  const original=[{id:'sample',m:[m,{t:[],fx:[{n:old,s:1}]},{t:[]}]}];
  const [u]=hUnits(original,true);
  const restored=hUnits([hnorm(u)],true)[0];
  return [u,restored].every(row=>row.m[1].fx[0].n===old&&row.m[1].fx[0].s===1&&
    row.m[0].fx.length===2&&row.m[0].fx[0].n==='近距離技'&&row.m[0].fx[0].s===2&&
    row.m[0].fx[1].n==='近距離技（黄）'&&row.m[0].fx[1].s===3)
};
"""


def main():
    lib = parts()
    plain = [d + '距離技' for d in '零近中遠']
    colored = [n + '（' + c + '）' for n, c in zip(plain, '黄青緑白')]
    invalid = [n + '（桃）' for n in plain] + ['近距離技（紫）', '近距離枝', '遠距離技（']
    with tempfile.TemporaryDirectory() as temp, lib['sync_playwright']() as pw:
        root = Path(temp)
        for folder in ('assets', 'ocr', 'guide'):
            shutil.copytree(ROOT / folder, root / folder)
        marker = 'window.__SHOT={readShot,assemble,ready:loadTemplates};'
        html = (ROOT / 'index.html').read_text()
        assert html.count(marker) == 1
        (root / 'index.html').write_text(html.replace(marker, lib['INJECT'] + CHECK + marker))
        for engine in ('chromium', 'webkit'):
            browser = pw.webkit.launch() if engine == 'webkit' else pw.chromium.launch(
                executable_path=shutil.which('chromium'))
            with lib['site'](browser, root) as page:
                assert page.evaluate('checkTech()')
                rows = page.evaluate(lib['RENDER'], [
                    {'技': plain + colored + invalid}, lib['COLORS'], [1, .91, 700, 18, 0]])
                for legacy in (False, True):
                    result = page.evaluate(lib['ROUTES'], [rows, legacy])
                    print(engine, 'list' if legacy else 'detail',
                          [(r[0], r[1], r[2]) for r in result], flush=True)
                    assert len(result) == len(rows)
                    assert all(s == 2 and (not name or name == ref and ref not in invalid)
                               for ref, name, s, *_ in result)
                    assert all(name == ref for ref, name, *_ in result if ref in plain)
                    assert any(name for ref, name, *_ in result if ref in colored)
            browser.close()


if __name__ == '__main__':
    main()
