# あつ～る

LINEモンスターファームで育てたい子に合う親・祖父母を探し、手持ちの秘伝を管理するブラウザー用ツールです。インストールや会員登録は不要です。

[公開中の本体](https://aknkakykhk-maker.github.io/atsutool/?v=v12-20261228a) ・ [公開中の使い方ガイド](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v12-20261228a)

[V12候補の変更前後と検査結果](docs/review-v12.md)

[以前の画面と検査記録](docs/review.md) に、[改良候補 #3](https://github.com/aknkakykhk-maker/atsutool/pull/3) の `1919529` からの変更をまとめています。

## スクショを登録して探す

[剣士モッチーの操作動画（3分51秒）](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v12-20261228a#watch) ・ [写真を選ぶ直前から](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v12-20261228a#watch/12) ・ [章ごとの字幕](docs/walkthrough.md)

1. ゲームの「秘伝一覧」か「モンスター詳細 → 伝授」で、一番上の親の名前が見える状態で撮ります。下にスクロールし、前の写真と少し重ねて残りの秘伝を撮ります。
2. ホームの **スクショを選んで登録** から、同じ親の写真をまとめて選びます。「秘伝一覧」で総合力も読み取るなら、親を選んだ「伝授モンスター選択」の写真も加えます。
3. 「自動で登録しました」と出れば完了です。3体の顔とメイン・サブも確認しましょう。確認画面が出たときは、元画像と違うところを直して **この内容で登録** を押します。親1体と祖父母2体で1セットです。グループは後から付けられます。
4. **手持ち → 一覧** で親・祖父母の組み合わせ、共通大会、ノーブル、間合い、地形、陣営などを絞り込めます。**親①** か **親②** を押すと、選んだ子との相性順で比べられます。

相性を調べるだけなら、ホームの **親・祖父母を探す** から始められます。親が決まっているときは **子を探す** で逆引きできます。

**早引き表 → 家系順** では、子を選ぶと、左から「祖父・祖母・親①・親②（逆親）」の4列が縦画面に収まります。列ごとに上下に動かせます。親②の祖父母を変えるには「詳細」から「親①と同じ」を外します。[画面と操作例](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v12-20261228a#table) ・ [早引き表の動画（2分59秒から）](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v12-20261228a#watch/179) ・ [点数と検査結果](docs/lineage.md)

## 保存と相性値

- スクショは端末内で読み取ります。手持ちと顔の学習は利用中のブラウザーに保存されます。機種変更やブラウザーのデータ削除の前に **登録・引き継ぎ** から控えを保存してください。控えには顔の切り抜きが含まれる場合があります。秘伝欄の画像や下書きは別に残してください。
- 顔・札・数字の候補には誤りがあり得ます。親と祖父母の顔が似ているときは元画像と見比べてください。
- 相性表には調査に伴う±2程度のずれがあります。王冠の下限やザンの推定範囲は従来の扱いを維持しています。

## 開発用の起動と資料

リポジトリ直下で `python -m http.server 8000 --bind 127.0.0.1` を実行し、[本体](http://127.0.0.1:8000/) と [ガイド](http://127.0.0.1:8000/guide.html) を開きます。画像認識用データの読み込みには HTTP が必要です。

- [認識の検証](docs/recognition.md) ・ [顔の学習と図鑑の出典](docs/learning.md) ・ [保存と復元](docs/storage.md)
- [手持ちの相性順位](docs/inventory.md) ・ [計算とゲージ](docs/compatibility.md) ・ [速度](docs/speed.md) ・ [独立検査](docs/audit.md)
- 本体は `index.html`、ガイドは `guide.html` と `guide/`、図鑑の表示用見本は `portraits/` にあります。文字認識には同梱の [Tesseract.js](https://github.com/naptha/tesseract.js) を利用しています（[Apache License 2.0](ocr/LICENSE.md)）。
