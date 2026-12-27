"""One file selection, one read per identical photo. Run with Python Playwright
and a local Chromium or add --webkit. Only public guide images are selected.
"""
import argparse
import shutil

from playwright.sync_api import sync_playwright

import recognition


def compare(page):
    # Same name, size and timestamp, with only the final byte different. Also
    # protect the fast path, incomplete reads and first occurrence ordering.
    assert page.evaluate("""async()=>{
      const bytes=new Uint8Array(530000),file=(data,name='image.png')=>new File([data],name,{lastModified:123});
      const a=file(bytes),copy=file(bytes,'renamed.png'),bad=file(bytes),short=file(bytes),solo=file('x');
      bytes[bytes.length-1]=1;
      const b=file(bytes),again=file(bytes);
      let touched=false;
      solo.slice=()=>{touched=true;throw Error()};
      bad.slice=()=>({arrayBuffer:async()=>{throw Error()}});
      short.slice=()=>new Blob([]);
      const got=await recHarness.unique([a,b,copy,solo,bad,again,short]);
      const expected=[a,b,solo,bad,short];
      return !touched&&got.length===expected.length&&got.every((f,i)=>f===expected[i])
    }""")


def interrupt(page):
    # Release a stalled comparison only after stopping the old import.
    page.evaluate("""async()=>{
      const body=await (await fetch('guide/v9/photo-a.webp')).blob();
      const f=new File([body],'a.webp'),g=new File([body],'b.webp');
      f.slice=(...args)=>({arrayBuffer:async()=>{
        await new Promise(ok=>{window.resumeFile=ok});
        return body.slice(...args).arrayBuffer()
      }});
      window.previousRun=recHarness.runShots([f,g])
    }""")
    page.wait_for_function('!!window.resumeFile')
    page.locator('[data-rvstop]').tap()
    assert page.evaluate('!recHarness.review()&&!localStorage.lmf_hiden_draft')


def observe(page):
    page.evaluate("""()=>{
      const h=recHarness,read=h.SHOT.readDetail;
      window.trace={reads:0,mounts:0,steps:[],focus:true,label:'',note:''};
      h.SHOT.readDetail=(...args)=>{trace.reads++;return read(...args)};
      let stop;
      new MutationObserver(()=>{
        const button=document.querySelector('#hrev [data-rvstop]');
        if(!button)return;
        if(button!==stop){trace.mounts++;stop=button;stop.focus()}
        trace.focus&&=document.activeElement===stop;
        const bar=document.querySelector('#hrev .pbar');
        trace.steps.push(+bar.getAttribute('aria-valuenow'));
        trace.label=document.getElementById(bar.getAttribute('aria-labelledby'))?.textContent;
        trace.note=document.querySelector('#hrev .note').textContent
      }).observe(document.querySelector('#hrev'),{childList:true,subtree:true,attributeFilter:['aria-valuenow']})
    }""")


def batch(page, group):
    root = recognition.ROOT / 'guide'
    paths = {'a': 'v9/photo-a.webp', 'b': 'v9/photo-b.webp', 'n': 'v9/photo-number.webp',
             'd': 'guide-game-detail-first.png'}
    files = []
    for code in group:
        path = root / paths[code.lower()]
        name = ('copy-' if code.isupper() else '') + path.name
        files.append(dict(name=name, mimeType='image/' + path.suffix[1:], buffer=path.read_bytes()))
    observe(page)
    page.locator('#hshot').set_input_files(files)
    if group == 'aAbb':
        page.evaluate('async()=>{resumeFile();await previousRun}')
        page.locator('[data-read-undo]').wait_for()
    page.wait_for_function('trace.reads&&recHarness.idle()')
    trace = page.evaluate('trace')
    unique = len(set(group.lower()))
    assert trace['reads'] == unique and trace['mounts'] == 1 and trace['focus'], trace
    assert trace['steps'] == sorted(trace['steps']) and max(trace['steps']) > 0, trace
    assert f'{unique}枚' in trace['label'] and f'{len(group)-unique}枚' in trace['note'], trace
    result = page.evaluate("""()=>{
      const h=recHarness,v=h.review(),items=v?.items||h.library(),s=items[0];
      return [h.library().length,items.length,v?.bad.length||0,v?.slots.length||0,s.pw||'',
              s.m.map(m=>h.rgCards(m,{II:[],III:[]}).length)]
    }""")
    if group == 'aAbb':
        assert result == [1, 1, 0, 0, '', [15, 12, 12]], result
    elif group == 'nNaAbB':
        assert result == [0, 1, 0, 0, '12345', [15, 12, 12]], result
    else:
        assert result == [0, 1, 0, 0, '12345', [3, 0, 0]], result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--webkit', action='store_true')
    args = parser.parse_args()
    recognition.HARNESS = recognition.HARNESS.replace('SHOT, runShots,', '''SHOT, runShots,
      unique:files=>uniqueShotFiles(files,RUN),idle:()=>!readingShots&&!hWriting&&!quickRead&&!pendingIntake,''')
    with sync_playwright() as pw:
        engine = pw.webkit.launch() if args.webkit else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for group in ['aAbb', 'nNaAbB', 'dD']:
                with recognition.site(engine, recognition.ROOT, mobile=True, warm=False) as page:
                    page.set_default_timeout(90000)
                    if group == 'aAbb':
                        compare(page)
                        interrupt(page)
                    batch(page, group)
                print('PASS', group, flush=True)
        finally:
            engine.close()
