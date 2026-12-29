"""Offline, synthetic title checks. Usage: python tests/title_ocr.py --site .

Use --special --routes for the special-card near matches and EX correction checks.
Requires the same Playwright + Chromium environment as tests/recognition.py. No uploads,
training, screenshots, or application changes. Artwork is generated from scratch.
The first check counts the new typography matcher only. --routes also exercises both
OCR reading routes with known rectangles. These are regression cases, not a blind
accuracy estimate for future game screenshots. The OS font can affect the totals.
"""
import argparse
import random
import shutil
import sys
import tempfile
from pathlib import Path


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--site', type=Path, default=Path(__file__).resolve().parent.parent)
parser.add_argument('--special', action='store_true', help='Check only special cards, including near matches.')
parser.add_argument('--routes', action='store_true', help='Exercise both OCR paths as well.')
args = parser.parse_args()
source = args.site.resolve()
sys.path.insert(0, str(source / 'tests'))
from recognition import site, sync_playwright

GROUP1 = {'技': ['遠距離技（紫）', '近距離技（橙）', '中距離技（灰）', '零距離技（紅）', '中距離技（緋）', '中距離技（蒼）', '近距離技（紺）', '遠距離技（金）',
       '遠距離技（黄）', '遠距離技（青）', '近距離技（赤）', '零距離技（赤）', '中距離技（黒）', '超距離技（青）', '超距離技（黄）', '短距離技（赤）',
       '迷子の魚', '長距離技（緑）', '中距離技（白）', '遠距離技（緑）', '遠距離技（桃）', '遠距離技（黒）', '遠距離技（白）', '遠距離技（空）',
       '遠距離技（星）', '遠距離技（水）', '遠距離枝（赤）', '近距離枝（白）', '零距離抜（青）', '中距離術（白）', '遠距離技（碧）', '遠距離技（蒼）',
       '遠距離技（紅）', '遠距離技（箔）', '遠距離技（黄）', '遠距離技（桃）'],
 '適性': ['森の達人', '零距離速度', '近距離属性', '遠距離耐性', '中距離適性', '雪山適性', '森林適性', '海岸適性', '砂漠適性', '火山適性',
        '超距離適性', '長距離適性', '零距離適性', '近距離適性', '遠距離適性', '遠距離適正', '中距離適正', '夏山適性'],
 '能力': ['孤高の夢', 'かしこさ', 'ちから', '回避', 'ライフ', '丈夫さ', '命中', '命令', '丈夫な', 'ライヴ', 'ライク', 'かしこい',
        'ライプ', 'ライブ', 'ラィフ', 'ういフ', '回退', '命申', '大夫さ', 'ちがら', 'ちかろ', 'ちかう', 'ラィブ'],
 'モン種': ['幻像', '魔法', '魔族', '幻霊', '魔霊', '幻族', '魔旅', '鬼族', '獣族', '幻魔', '精霊', '幻神', '幻雪', '魔神',
         '魔術', '旅族', '幻想', '血族', '神族', '魔人', '妖族', '魔竜', '神霊', '龍族', '幻影'],
 'ノーブル': ['高貴なる夕陽', '高貴なる幻霊', '高貴なる魔族', '高貴なる幻像', '高貴なる魔法', '高貴なる幻族', '高貴なる魔霊', '高貴なる星空',
          '高貴な魔族', '高貴なる神族', '高貴なる精霊', '高貴なる幻影', '高貴なる魔人', '高貴なる魔竜', '高貴なる血族', '高貴なる魔術',
          '低貴なる魔族', '高貴やる幻霊', '高貴なろ魔族', '高貴なろ幻霊', '高貴なる幻雪', '高貴なう魔族', '高貴なり魔族', '高価なる魔族',
          '高貴なる磨族', '高貴なる魔旅', '高貴なる舞族', '高貴なる幻雲', '高貴なる幻零', '高貴なる幻魂', '高貴なる魔犬', '高貴なる陽族'],
 'ノラモン': ['ハム', 'ニャー', 'スナイプ', 'スナイフ', 'スナイパ', 'スナイブ', 'スナイフ', 'スナィプ', 'スナイゲ', 'スナイス', 'スナップ',
          'ズナイプ', 'スナイフー', 'ニヤー', 'ニャニ', 'ニャ一', 'ライプ', 'ライブ', 'ライク', 'ニヤー', 'モノリス', 'スエゾー',
          'スピナー', 'タイガー', 'モッチー', 'タイマー', 'ラッキー', 'ハマ', 'ガリ', 'カリ', 'スナフキン', 'スピカ', 'アローヘッド'],
 'gray': ['六英雄杯・雪', '六英雄杯・雲', '六英雄杯・夏', '六英雄杯・春', '六英雄杯・煌', '六英雄杯・紅', '六英雄杯・翠', '六英雄杯・蒼',
          '六英雄杯・冥', '六英雄杯・琥', '六英雄杯・星', '六英雄杯・晴', 'ウィナーズ杯', 'ウィナーズ賞', 'ウィナー杯', 'ウィナーズ盃',
          'グレイテスト4', 'グレイテスト5', 'グレイテスト3', 'グレイテスト9', 'グレイテスト１', 'グレイテスト7', 'グレイテスト8',
          'グレイテストA', 'M-1グランプリ', 'M-2グランプリ', 'M-3グランプリ', 'M-4グランプリ', 'M-5グランプリ', 'M-6グランプリ',
          'M-7グランプリ', 'M-8グランプリ', 'M-9グランプリ', 'M-0グランプリ', 'M-1グランフリ', 'M-1クランプリ', 'M-1グランプソ',
          'N-1グランプリ', 'M-1グラソプリ', 'M-1グランブリ', '育成論', '育成論者', '育成力', '育成期', '育成録', '育成法', '育成型',
          '四大大会\n完全制覇', '三大大会\n完全制覇', '四大大会\n制覇', '四大大会\n完全勝利', 'ワールド\nモンスターズ杯',
          'ワールド\nモンスターズ賞', 'モンスター\nダービー', 'モンスター\nトーナメント']}

GROUP2 = {'ノラモン': ['スナイプ', 'スナイブ', 'スナイフ', 'スナイパ', 'ズナイプ', 'ニャー', 'ニャ一', 'ニヤー'],
 'gray': ['M-1グランプリ', 'M-1グランブリ', 'M-1グランフリ', 'N-1グランプリ', 'M-7グランプリ', 'M-3グランプリ', 'M-Iグランプリ',
          'グレイテストA', 'グレイテスト4', 'グレイテスト7', 'ウィナーズ盃', 'ウィナーズ杯', 'ウィナーズ賞', 'ウイナーズ杯'],
 'ノーブル': ['高貴なる幻霊', '高貴なる魔族', '高貴なる幻雲', '高貴なる幻零', '高貴なる幻雪', '高貴なる磨族', '高貴なろ魔族', '低貴なる魔族'],
 'モン種': ['幻霊', '魔族', '幻雪', '幻雲', '幻零', '幻露', '神族', '磨族'],
 '適性': ['近距離適性', '近距離属性', '遠距離耐性', '中距離適正', '海岸適性', '雪山適性', '夏山適性'],
 '技': ['近距離技（赤）', '近距離枝（赤）', '遠距離技（白）', '遠距離技（紫）', '遠距離枝（白）', '遠距離技（紅）', '遠距離技（橙）', '遠距離技（青）',
       '遠距離技（蒼）', '近距離技（黄）', '近距離技（灰）']}

GROUP3 = {'ノラモン': ['スナイプ', 'スナイブ', 'スナイフ', 'スナイパ', 'スナイス', 'スナィプ', 'スナイフー', 'モッチー', 'モツチー', 'スピナー',
          'スビナー', 'ズナイプ', 'ニャー', 'ニャ一', 'ニヤー'],
 'gray': ['M-1グランプリ', 'M-1グランブリ', 'M-1グランフリ', 'N-1グランプリ', 'M-7グランプリ', 'M-3グランプリ', 'M-Iグランプリ',
          'グレイテストA', 'グレイテスト4', 'グレイテスト7', 'ウィナーズ盃', 'ウィナーズ杯', 'ウィナーズ賞', 'ウイナーズ杯'],
 'ノーブル': ['高貴なる幻霊', '高貴なる魔族', '高貴なる幻雲', '高貴なる幻零', '高貴なる幻雪', '高貴なる磨族', '高貴なろ魔族', '低貴なる魔族'],
 'モン種': ['幻霊', '魔族', '幻雪', '幻雲', '幻零', '幻露', '幻雷', '幻霜', '幻震', '幻雲', '幻影', '神族', '磨族'],
 '適性': ['近距離適性', '近距離属性', '遠距離耐性', '中距離適正', '海岸適性', '雪山適性', '夏山適性', '零距離適性', '雪距離適性', '雲山適性',
        '砂浜適性', '火山属性'],
 '技': ['近距離技（赤）', '近距離枝（赤）', '遠距離技（白）', '遠距離技（紫）', '遠距離枝（白）', '遠距離技（紅）', '遠距離技（橙）', '遠距離技（青）',
       '遠距離技（蒼）', '雪距離技（黄）', '零距離技（黄）', '零距離技（赤）', '遠距離技（藍）', '零距離技（紫）', '零距離技（黒）', '遠距離技（紺）',
       '遠距離技（碧）', '遠距離技（緑）', '近距離技（黄）', '近距離技（灰）']}

COLORS = {'陣営': '#b5ffdb', '技': '#ffbfc5',
 '適性': '#baee87',
 '能力': '#cde4ff',
 'モン種': '#cf99ff',
 'ノーブル': '#30beff',
 'ノラモン': '#fff8c1',
 'gray': '#dedede'}
ROUTE_LABELS = ['近距離技（赤）', '近距離枝（赤）', '遠距離枝（白）', '遠距離技（紫）', 'スナイブ', 'スナイフ', 'M-1グランブリ', 'N-1グランプリ', 'グレイテストA',
 'M-7グランプリ', 'ニャ一', '高貴なる幻雲', '雲山適性', '砂浜適性', '火山属性', '雪距離適性', '零距離適性', '近距離属性', '遠距離耐性',
 '雪距離技（黄）', '零距離技（黄）', '雪山適性', '海岸適性', '夏山適性', '幻雲', '幻雷', '幻露', '幻零', '高貴なる幻雪', '磨族']
RENDER = r'''async ([cases,colors,[scale,jpeg,weight,size,stroke,dx=0,dy=0]])=>{
    const out=[];for(const [kind,labels] of Object.entries(cases))for(const name of labels){
     const c=document.createElement('canvas');c.width=198;c.height=84;
     const g=c.getContext('2d');g.fillStyle=colors[kind];g.fillRect(0,0,198,74);
     g.fillStyle={'陣営':'#12d488','技':'#fe6154','適性':'#3aba35','能力':'#38a7ea','モン種':'#a551ee','ノーブル':'#1aa2db','ノラモン':'#ffa309','gray':'#aaaaaa'}[kind];
     g.beginPath();g.moveTo(1,1);g.lineTo(59,1);g.lineTo(1,36);g.closePath();g.fill();
     g.save();g.translate(10,23);g.rotate(-.5);g.fillStyle='#ffffff';g.font='bold 10px sans-serif';g.fillText('秘伝',0,0);g.restore();
     g.font=weight+' '+size+'px "Noto Sans CJK JP",sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillStyle=g.strokeStyle=kind==='ノーブル'?'white':'#57320f';
     g.lineWidth=stroke;g.lineJoin='round';g.letterSpacing='1px';
     const lines=name.split('\n');
     lines.forEach((line,i)=>{let y=35+(i-(lines.length-1)/2)*19;g.fillText(line,99+dx,y+dy);if(stroke)g.strokeText(line,99+dx,y+dy)});
     for(let i=0;i<3;i++){
      const cx=99+25*(i-1),cy=69;g.fillStyle=i<2?'#ffc627':'#cfcfcf';
      g.beginPath();for(let j=0;j<10;j++){const radius=j%2?6:12,angle=j*Math.PI/5;g.lineTo(cx+radius*Math.sin(angle),cy-radius*Math.cos(angle))}
      g.closePath();g.fill();
     }
     const ref=document.createElement('canvas');ref.width=Math.round(scale*c.width);ref.height=Math.round(scale*c.height);
     ref.getContext('2d').drawImage(c,0,0,ref.width,ref.height);
     out.push({id:out.length,ref:name.replace('\n',''),category:kind,h:Math.round(scale*74),data:ref.toDataURL('image/jpeg',jpeg)});
    }
    return out
   }'''
ROUTES = r'''async ([rows,legacy])=>{
 const r=recHarness.SHOT,W=710,H=100*rows.length;
 const c=document.createElement('canvas');c.width=W;c.height=H;const ctx=c.getContext('2d',{willReadFrequently:true});
 ctx.fillStyle='#fefbda';ctx.fillRect(0,0,W,H);
 const boxes=[];
 for(const [i,row] of rows.entries()){
  const im=new Image();im.src=row.data;await im.decode();
  const y=i*100+3;
  ctx.drawImage(im,24,y);boxes.push({x0:24,y0:y,x1:24+im.width,y1:y+row.h,role:0})
 }
 const d=ctx.getImageData(0,0,W,H).data,frame={c,d,W,H};
 if(!legacy){
  const cards=boxes.map(b=>({...b,y1:b.y1+6}));
  const out=await r.readDetailCards({cards,frame});
  return out.map((o,j)=>[rows[j].ref,o.n,o.s,o.k,o.options,o.outside])
 }
 const cards=boxes.map((box,j)=>window.prepareCard(d,W,H,box,rows[j].category));
 const s=[{cards,heads:[{}],frame}];
 await r.readLegacyExtras(s);await r.readTournaments(s,()=>true);await r.readTraits(s,()=>true);
 return cards.map((o,j)=>[rows[j].ref,o.extra?.n||o.apt?.n||o.tournament||'',o.extra?.s||o.apt?.s||o.extraStar||o.nb||o.extraPending?.s||0,o.kind,o.extraPending?.options||o.options||o.apt?.options,o.extraPending?.k])
}'''
INJECT = r'''
window.prepareCard=(d,W,H,b,k)=>{
 const trait=['適性','技','能力'].includes(k),cls=k==='gray'?printedVisual(d,W,b):null;
 const family=k,seq=starSequence(d,W,H,b);
 const apt=trait?{family,n:'',glyph:family==='能力'?'':firstGlyph(d,W,b)||stableGlyph(d,W,b),color:family==='技'?detailTechniqueColour(d,W,b):'',s:seq&&(seq===traitStars(d,W,H,b)||seq===detailCardStars(d,W,H,b))?seq:0,cvs:[traitCanvas(d,W,b),traitCanvas(d,W,b,1),detailInk(d,W,b,family)].filter(Boolean)}:null;
 return {box:b,kind:trait?'trait':k==='gray'?'silver':k==='ノーブル'?'blue':'other',nb:k==='ノーブル'?seq:null,apt,cls,ink:cls?tournamentInk(d,W,b):null}
};

window.testSpecialStorage = async (row) => {
  const m=[{t:[]},{t:[]},{t:[]}];
  const cases=[
   ['陣営','交錯する運命・天',3],['陣営','トーブルの護り手モングラ',2],
   ['EXトレ','天星翼',3],['ノラモン','グジラキング',3],['ノラモン','フェニックス',2]
  ];
  for(const [k,n,s] of cases){
   if(!irKnownNames(k).includes(n)||!putPending(m[0],k,n,s))return false
  }
  const [unit]=hUnits(JSON.parse(JSON.stringify([{id:'demo',m}])),true);
  const cards=rgCards(unit.m[0],ucnt(unit));
  if(unit.m[0].t.length||cards.length!==cases.length||
     !cases.every(([k,n,s])=>cards.some(e=>e.k===k&&e.n===n&&e.s===s)))return false;
  // A strong category template alone cannot supply the EX title.
  const im=new Image();im.src=row.data;await im.decode();
  const c=document.createElement('canvas'),W=c.width=im.width,H=c.height=im.height;
  const ctx=c.getContext('2d');ctx.drawImage(im,0,0);
  const d=ctx.getImageData(0,0,W,H).data,b={x0:0,y0:0,x1:W,y1:row.h};
  const card={...prepareCard(d,W,H,b,'gray'),x:0,y:0,cls:{label:'EX',score:.96},cut:'test'};
  const shots=[{cards:[card],heads:[{parent:true,y:-1}],frame:{c,d,W,H}}];
  await readLegacyExtras(shots);await readTournaments(shots,()=>true);
  const first=assemble(shots)[0]?.m[0],hold=first?.extraPending;
  return !first?.extra?.length&&hold?.length===1&&hold[0].k==='EXトレ'&&hold[0].s===2&&
    hold[0].options.includes('天星翼')&&hold[0].cut==='test'
};

window.testTitles = async rows => {
  const counts={known:0,unknown:0,accepted:0,errors:[]};
  for(const row of rows){
    const im = new Image();im.src=row.data;await im.decode();
    const cv=document.createElement('canvas');cv.width=im.width;cv.height=im.height;
    const ctx=cv.getContext('2d',{willReadFrequently:true});ctx.drawImage(im,0,0);
    const w=cv.width,d=ctx.getImageData(0,0,w,cv.height).data;
    const b={x0:0,y0:0,x1:w,y1:row.h};
    const kind=detailCardColour(d,w,b),visual=kind==='gray'?printedVisual(d,w,b):null;
    const name=printedTitle(d,w,b,kind,visual)?.n;
    const known=detailWords[row.category].includes(row.ref);
    counts[known?'known':'unknown']++;
    if(name)counts.accepted++;
    if(name&&(!known||name!==row.ref))counts.errors.push([row.ref,name]);
  }
  return counts;
};
'''


def variations(seed):
    rng = random.Random(seed)
    for _ in range(20):
        yield [rng.uniform(.53,1.12),rng.uniform(.68,.94),rng.choice([600,700,800,900]),
               rng.uniform(17.,19.3),rng.uniform(.3,1.35),rng.uniform(-1.25,1.25),rng.uniform(-.72,1.0)]


def similar_endings(page):
    # The same typeface may rasterize at a different weight in a new browser.
    # Examine the same synthetic cards with each route, including the legacy
    # retry at higher scales. No spelling outside the dictionary may be filled.
    group2,group3=list(variations(49235)),list(variations(126624))
    cases=[
        ((.55,.8,700,18,.75), ['高貴なる幻族','高貴なる幻震']),
        (group2[7], ['幻露','幻霧']),
        (group3[4], ['幻雪','幻電']),
        (group3[9], ['幻雪','幻雷','高貴なる幻震','高貴なる幻霰','幻霞']),
        (group3[16], ['幻雷','高貴なる幻雹']),
        (group3[18], ['幻雷','幻霜']),
    ]
    rows=[]
    for params,labels in cases:
        group={'モン種':[v for v in labels if len(v)==2],
               'ノーブル':[v for v in labels if len(v)>2]}
        rows+=page.evaluate(RENDER,[group,COLORS,params])
    typed=page.evaluate('rows => testTitles(rows)',rows)
    assert typed['known']==0 and typed['unknown']==len(rows) and not typed['errors'],typed
    for route,legacy in [('detail',False),('legacy',True)]:
        result=page.evaluate(ROUTES,[rows,legacy])
        assert len(result)==len(rows)
        bad=[item[:3] for item in result if item[1] or item[2]!=2]
        assert not bad,(route,bad)
        print(route,'held',len(result),'unlisted titles with the original two stars',flush=True)


def special_titles(page):
    # Public in-game vocabulary. Each negative is an invented spelling.
    group = {
        'ノーブル': ['高貴なる怪物','高貴なる創造','高貴なる獣族','高貴なる無機','高貴なる魔族','高貴なる幻霊',
                 '高貴なる怪勿','高貴なる創進','高貴なる獣旅','高貴なる無幾'],
        'モン種': ['怪物','創造','獣族','無機','怪勿','創進','獣旅','無幾'],
        'ノラモン': ['カワズモー', 'カワスモー', 'カワズモ一', 'ディノ', 'ティノ', 'デイノ',
                 'サンドゴーレム', 'サンドコーレム', 'サントゴーレム', 'サンドゴーレス',
                 'フェニックス', 'フェ二ックス', 'フエニックス', 'フェニツクス',
                 'グジラキング', 'クジラキング', 'グジラキンク', 'グシラキング'],
        '陣営': ['交錯する運命・天', '交錯する運命・地', '交錯する運命・夫', '交錯すろ運命・天',
               'トーブルの護り手\nモングラ', 'トーブルの語り手\nモングラ',
               'トーフルの護り手\nモングラ', 'トーブルの護り手\nモンクラ'],
        'gray': ['天星翼', '天星冀', '天星異', '天星翌', '天皇翼', '夫星翼',
                 'ガブリエル記念', 'ガブリエル記忠', 'ガブリエル記忌'],
        '適性': ['森林適性', '森材適性', '森村適性', '森林過性', '森林適正'],
    }
    # A list and a detail card use different readers. Share the generated sheet,
    # dimensions and star pattern. Never treat an unresolved EX marker as a name.
    params = [(1,1,700,18,0), (.74,.80,700,17,1), (.64,.84,900,18,1), *variations(928142)]
    total = dict(known=0, unknown=0, accepted=0)
    for i, style in enumerate(params):
        rows = page.evaluate(RENDER, [group, COLORS, style])
        answer = page.evaluate('rows=>testTitles(rows)', rows)
        assert not answer['errors'], (i, answer['errors'])
        for k in total:
            total[k] += answer[k]
        if i == 1:
            sheet = rows
    example = next(row for row in sheet if row['ref'] == '天皇翼')
    assert page.evaluate('row=>testSpecialStorage(row)', example)
    print('Special titles', total, 'including EX correction and import checks', flush=True)
    assert all(total.values())
    if not args.routes:
        return
    for legacy in (False, True):
        actual = page.evaluate(ROUTES, [sheet, legacy])
        assert len(actual) == len(sheet)
        for name in ('高貴なる怪物','高貴なる創造'):
            assert any(e[0]==e[1]==name for e in actual),name
        print('Noble',[(e[0],e[1]) for e in actual if e[0].startswith('高貴なる')], flush=True)
        bad = [e[:3] for e in actual if e[2] != 2 or (e[1] and e[1] != e[0] and not (legacy and e[1]=='EX' and e[5]=='EXトレ'))]
        print('Legacy' if legacy else 'Detail', 'special cards', len(actual),
              'matched', sum(e[1] == e[0] for e in actual), 'incorrect', len(bad), flush=True)
        assert not bad, bad


def run(page):
    if args.special:
        return special_titles(page)
    print('Reference font metrics',page.evaluate('''()=>{
        const ctx=document.createElement('canvas').getContext('2d');
        ctx.font='900 64px "Noto Sans CJK JP","Hiragino Sans",sans-serif';
        const m=ctx.measureText('国');
        return [m.actualBoundingBoxAscent,m.actualBoundingBoxDescent]
    }'''),flush=True)
    total = {'known':0,'unknown':0,'accepted':0}
    failures = []
    routes = []
    fixed = [(1,1,700,18,0),(.64,.84,900,18,1),(.55,.8,700,18,.75),(.74,.8,700,17,1),(.89,.74,900,19,.5)]
    for group, cases in [(GROUP1,fixed),(GROUP2,variations(49235)),(GROUP3,variations(126624))]:
        for index, params in enumerate(cases):
            rows = page.evaluate(RENDER,[group,COLORS,params])
            result = page.evaluate('rows => testTitles(rows)',rows)
            for k in total:
                total[k] += result[k]
            failures.extend(result['errors'])
            if group is GROUP3 and index in (0,10):
                # Keep one instance per title even if the synthetic sheet repeats it.
                selected = {}
                for row in rows:
                    if row['ref'] in ROUTE_LABELS:
                        selected.setdefault(row['ref'],row)
                routes.append(list(selected.values()))
    print('Typed title checks',total,'incorrect',len(failures),flush=True)
    assert total['known'] and total['unknown'] and total['accepted'] and not failures, failures
    if not args.routes:
        return
    for index, rows in enumerate(routes):
        assert len(rows) == len(ROUTE_LABELS)
        for legacy in (False, True):
            result = page.evaluate(ROUTES,[rows,legacy])
            assert len(result) == len(rows), len(result)
            assert all(item[2] == 2 for item in result), result
            bad = [item for item in result if item[1] and item[1]!=item[0]]
            print('Legacy' if legacy else 'Detail','sheet',index+1,'cards',len(rows),
                  'accepted',sum(bool(item[1]) for item in result),'incorrect',len(bad),flush=True)
            assert not bad,bad
    similar_endings(page)


with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    root = Path(tmp)
    for folder in ('assets','ocr','guide'):
        shutil.copytree(source / folder,root / folder)
    html = (source / 'index.html').read_text()
    marker = 'window.__SHOT={readShot,assemble,ready:loadTemplates};'
    assert html.count(marker) == 1
    (root / 'index.html').write_text(html.replace(marker,INJECT+marker))
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    with site(browser,root) as page:
        page.set_default_timeout(180000)
        run(page)
    browser.close()
