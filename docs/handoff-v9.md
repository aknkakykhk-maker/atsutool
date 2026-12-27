# あつ～る v9 引き継ぎ（2026-12-27）

作業枝は `codex/atsutool-mobile-review-20261227`。指定の #3 `191952985231ff19fd31611a8c82a4c80a0a030b` を祖先に持ち、今回の比較元は #11 の main `66770e7`。本体・ガイドは `v9-20261227d`。ユーザーの希望でここで中断。今回の変更は未マージ・未公開。個人スクショ、登録データはリポジトリに入れない。

## 次に着手すること

1. **ユーザーの最新要望（未実装）**　逆引き → 子の順位 →「秘伝と★を入れる」のゲージ直下にある共通Ⅲ・共通Ⅱ・ノーブルをタップして、その場で調整窓を開く。下まで移動せずに増減、リセット、加算後の値と次の判定までの差を確認し、1回で反映できるようにする。
   - index.html の affGainBars にある .agPart[data-part]（iii, ii, nb）をボタンにする案。#sh_ex 内 #exAffinityLive で外側の編集を保持し、戻る・取消で数値が変わらないようにする。#res、#affCompareBody など共用箇所も点検する。
   - 親①②の a3/b3、a2/b2 と an0..2、bn0..2 を参照。countMode、S.directCounts と大会自動集計 S.hd の切替に注意。既存の nv、syncBonusFields、updateAcBonus を確認し、計算式や確定データを変えない。二重選択の再発と保存も検査。
2. **既知の誤認識**　python tests/title_ocr.py --special --routes の Chromium style13 で合成の「サンドコーレム」を「サンドゴーレム」と誤確定。合成診断263条件中7件で清音を濁音に誤認。printedVoiced が偽で detailLetters の「コ」が明確に強い場合は候補に留める案は未検証。
3. ガイドの最終確認は tests/guide_tabs.py、tests/film_interrupt.py、tests/player.py --engine webkit --repeat を再実行。比較元を別ディレクトリに展開して tests/measure.py で起動・画面遷移・認識時間を再計測。README と docs/lineage.md の旧バージョンや動画案内を整理。iPhone 実機、未使用の別の実スクショによる汎化確認、全件の最終回帰検査が残る。

## 保存した変更と検査範囲

- スクショ登録を画像選択から開始し、判断が難しい項目は確認へ。詳細と一覧の分割・重なり、祖父母の所属、名前、総合力、重複を改良。手持ち一覧で総合力の省略を解消。早引きの子を34種のアイコンから選べるようにし、計算の項目別リセットと全リセット、取り消しを追加。
- 早引き家系順の重複表示を削減。Chromium・WebKit のスマホ幅 320 / 390 / 430px で上下余白を模擬し、見える行数は 3 / 5 / 7 → 6 / 10 / 12。34位までスクロールと選択を確認。[変更前](review/v9/old-390-47.png) ／ [変更後](review/v9/new-390-47.png)
- 実画像2セット計6枚の重なりを除いた札の所属・名前・★の一致は、詳細 22/39 → 39/39、一覧 36/40 → 40/40。2セット×8入力順・追加方法×2エンジンで32/32。3幅で保存・再読込・重複確認12/12。**この2セットは修正にも使用したため未知画像の精度ではない**。私的な元画像は非収録。
- 別枠の合成数字検査 tests/detail_holdout.py は全桁可視で265→330/336、部分可視16→18/144（旧版で読めた4件の後退あり）、桁欠け時の誤推測52→0/145。公開用の匿名化画像の recognition.py は原寸・縮小・明暗で各24/24。
- compatibility でザンを含む1156セルと境界等、lineage_density、lineage_rank、lineage_touch、lineage_flows、intake、intake_races（8件）、registration_cleanup（26件）、effects 等を検査。実機での合格判定はしていない。
- [操作ガイドと検証手順](walkthrough.md) を参照。架空データ39札による実画面での登録から検索・計算を確認。guide/v9/steps.mp4 は3分51秒、7章、62字幕区間。guide_media.py でデコード確認済み。guide_cache.py は旧キャッシュを残して3幅とも往復成功。
