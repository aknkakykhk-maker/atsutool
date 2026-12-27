"""Test a stalled worker, late startup and a retry using the real local OCR engine."""
import argparse
import shutil

from playwright.sync_api import sync_playwright
from recognition import ROOT, site, LABELS


def check(browser, failure):
    with site(browser, ROOT, mobile=True, warm=False) as p:
        p.set_default_timeout(30000)
        p.evaluate("""mode=>{
          window.oldLibrary=localStorage.getItem('lmf_hiden_v1');
          window.numClosed=0;window.releaseWorker=null;
          window.originalTimeout=window.setTimeout;
          // Advance only the two worker deadlines. No CPU or network sleeps in the test.
          window.setTimeout=(fn,ms,...args)=>originalTimeout(fn,[60000,20000].includes(ms)?80:ms,...args);
          const api={terminate:()=>{numClosed++},setParameters:async()=>{},
            recognize:()=>new Promise(()=>{})};
          window.Tesseract={createWorker:async()=>{
            if(mode==='init')await new Promise(ok=>{window.releaseWorker=ok});
            return api
          }}
        }""",failure)
        picture=ROOT/'guide'/'guide-game-detail-first.png'
        p.locator('#hshot').set_input_files(picture)
        p.wait_for_function("recHarness.review()?.busy===false")
        assert p.evaluate("recHarness.review().noOcr && !recHarness.SHOT.ocrOK()")
        assert '読み取りが止まりました' in p.locator('#hrev').inner_text()
        assert p.evaluate("localStorage.getItem('lmf_hiden_v1')===oldLibrary")
        p.evaluate("""async ()=>{
          window.setTimeout=originalTimeout;delete window.Tesseract;
          const r=recHarness;r.reset(); await r.SHOT.warm();
          window.releaseWorker?.()
        }""")
        p.wait_for_function('numClosed===1')
        p.locator('#hshot').set_input_files(picture)
        p.wait_for_function("recHarness.review()?.busy===false")
        result=p.evaluate("""()=>{
          const r=recHarness,v=r.review(),s=v.items[0];
          return [!!v.noOcr,r.SHOT.ocrOK(),localStorage.getItem('lmf_hiden_v1')===oldLibrary,
           s.m.flatMap((m,i)=>r.rgCards(m,r.ucnt(s)).map(t=>[i,t.k,t.n,t.s]))];
        }""")
        assert result[:3]==[False,True,True] and list(map(tuple,result[3]))==LABELS['detail-first'],result
        print('PASS',failure,'late worker discarded, original library unchanged, real retry 3/3')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--engine',choices=('chromium','webkit'),default='chromium')
    args=parser.parse_args()
    with sync_playwright() as pw:
        b=pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for failure in ('init','recognize'):
                check(b,failure)
        finally:
            b.close()
