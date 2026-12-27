# あつ～る

LINEモンスターファームで育てたい子に合う親・祖父母を探し、手持ちの秘伝を管理するブラウザー用ツールです。インストールや会員登録は不要です。

[公開中の本体](https://aknkakykhk-maker.github.io/atsutool/?v=v8-20261227b) ・ [公開中の使い方ガイド](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v8-20261227b)

[変更前後の画面と検査記録](docs/review.md) に、[改良候補 #3](https://github.com/aknkakykhk-maker/atsutool/pull/3) の `1919529` からの変更をまとめています。

## 最初の1セット

[剣士モッチーの操作動画（3分58秒）](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v8-20261227b#watch) ・ [写真を選ぶ直前から](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v8-20261227b#watch/20) ・ [章ごとの字幕](docs/walkthrough.md)

1. **スクショから登録する** を押します。ゲームの「秘伝一覧」か「モンスター詳細 → 伝授」を、名前の帯と前の札を重ねて下まで撮ります。親の顔と総合力は「伝授モンスター選択」も使えます。手入力でも始められます。
2. **読み取り結果** と **元の秘伝画像** を見比べます。札を押すと名前、★、持ち主を直せます。ゲームで付けた名前は残したまま、図鑑の顔や正式名からメインとサブを選べます。
3. **まとめて登録** で手持ちに保存します。親1体と祖父母2体が1セットです。グループは用途に応じて後から付けられます。
4. **手持ち → 一覧** で親・祖父母の組み合わせ、共通大会、ノーブル、間合い、地形、能力を絞り込めます。**親①** か **親②** を押すと、選んだ子との相性順で比べられます。

相性を調べるだけなら、ホームの **親・祖父母を探す** から始められます。親が決まっているときは **子を探す** で逆引きできます。

**早引き表 → 家系順** では、子を選ぶと、左から「祖父・祖母・親①・親②（逆親）」の4列が縦画面に収まります。列ごとに上下に動かせます。親②の祖父母を変えるには「詳細」から「親①と同じ」を外します。[画面と操作例](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v8-20261227b#table) ・ [早引き表の動画（3分08秒から）](https://aknkakykhk-maker.github.io/atsutool/guide.html?v=v8-20261227b#watch/188) ・ [点数と検査結果](docs/lineage.md)

## 保存と相性値

- スクショは端末内で読み取ります。手持ちと顔の学習は利用中のブラウザーに保存されます。機種変更やブラウザーのデータ削除の前に **登録・引き継ぎ** から控えを保存してください。控えには顔の切り抜きが含まれる場合があります。秘伝欄の画像や下書きは別に残してください。
- 顔・札・数字の候補には誤りがあり得ます。親と祖父母の顔が似ているときは登録前に原画像も確認してください。
- 相性表には調査に伴う±2程度のずれがあります。王冠の下限やザンの推定範囲は従来の扱いを維持しています。

## 開発用の起動と資料

リポジトリ直下で `python -m http.server 8000 --bind 127.0.0.1` を実行し、[本体](http://127.0.0.1:8000/) と [ガイド](http://127.0.0.1:8000/guide.html) を開きます。画像認識用データの読み込みには HTTP が必要です。

- [認識の検証](docs/recognition.md) ・ [顔の学習と図鑑の出典](docs/learning.md) ・ [保存と復元](docs/storage.md)
- [手持ちの相性順位](docs/inventory.md) ・ [計算とゲージ](docs/compatibility.md) ・ [速度](docs/speed.md) ・ [独立検査](docs/audit.md)
- 本体は `index.html`、ガイドは `guide.html` と `guide/`、図鑑の表示用見本は `portraits/` にあります。文字認識には同梱の [Tesseract.js](https://github.com/naptha/tesseract.js) を利用しています（[Apache License 2.0](ocr/LICENSE.md)）。
