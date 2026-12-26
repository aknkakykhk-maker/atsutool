# あつ～る

LINEモンスターファームの相性計算と、手持ち秘伝を管理するツールです。入れる物も会員登録もなく、ブラウザで開くだけで使えます。

- **使う:** https://aknkakykhk-maker.github.io/atsutool/
- **使い方ガイド:** https://aknkakykhk-maker.github.io/atsutool/guide.html

## できる事

- 育てる子に合う、親と祖父母の組み合わせを探す
- 使いたい親や祖父母から、逆引きする
- 相性表を見て、タップした2体をそのまま組み合わせに入れる
- ゲームの「秘伝一覧」のスクショから、秘伝を登録する
- 登録した秘伝を、探す、並べる、直す、控えを取る

## 知っておいてほしい事

- 登録した秘伝は、使っている端末の、そのブラウザの中だけに残ります。スクショの読み取りも端末の中で行い、どこにも送りません。
- 相性表は人が調べた値なので、±2ほどのズレがあります。冠の下限は仮の値です。

## ファイル

- `index.html` ツール本体
- `guide.html`、`guide/` 使い方ガイドと、その絵
- `ocr/` スクショの読み取りに使う [tesseract.js](https://github.com/naptha/tesseract.js)（Apache License 2.0、`ocr/LICENSE.md`）
