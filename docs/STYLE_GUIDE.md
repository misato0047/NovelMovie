# NovelMovie 絵の基準（スタイルガイド）

> 絵づくりの全体の手順は `docs/ART_WORKFLOW.md`（2026-12-09 まとめ）。

2026-11-28 に Misato さんと決めた基準。新しい絵を作るときは必ずこれに合わせる。

## 解像度とドット
- 背景・一枚絵は **320×180 ドット** で描く（`formats/style.cfg` に記録。エンジンはこの値で整数倍に拡大する）
- 表示は **横長 6倍（1920×1080）**、**縦長 3倍（960×540、横に余白）**。拡大はニアレスト（ぼかさない）
- キャラの全身は **高さ 150 ドット前後**
- 1ドットの鉛筆で描く。半端な倍率の拡大・縮小はしない

## 見た目（見本：教室に立つパーカーの少女のドット絵）
- 輪郭線は黒ではなく、その部分の暗い色（紺・暗い紫など）
- 陰影は素材ごとに 2〜3 段のベタ塗り。ディザ（網目）はほぼ使わない
- 色数は「そこそこ」。多彩である必要はないが、髪・肌・服・背景で色味ははっきり分ける
- 背景は人物より明暗差と描き込みを控えめにして、人物を浮かせる
- ホラー作品は全体を暗く寒色寄りに。白い着物・肌・黒髪・血の赤は色としてはっきり見せる

## 基準の1枚（2026-11-29 決定）
- `assets/bg/oka_hall_mother.png`（場面1：異様な前傾姿勢の母）。以降の場面はこの質感・色調・解像度に合わせる
- 見本：`art/style_reference.png`、母の三面図：`art/mother_3view.png`（2026-12-02 作り直し）、前傾ポーズのラフ：`art/mother_pose_forward.png`

## 生成の手順（2026-12-02 時点。ComfyUI、Misato さんのPCで無料・回数無制限）
- Comfy Desktop（ポート 8188）。ふだんは Godot のパネル「絵づくり（ComfyUI）」のボタンから `tools/comfy/pipeline.py` を動かす（生成 → 切り抜き・合成 → 16色 → 一覧 `E:\NovelMovie_gen\review\review.png`）
- モデル：商用利用（生成画像の販売）が許可されたものだけ（`docs/MODEL_LICENSES.md`）。**2段階：CinEro（イラスト調）で描き、ScyraX で denoise 0.45 でなぞり直す**（`tools/comfy/twostage/make_two_stage.py`、場面ごとのワークフローは `twostage/wf_SNN*.json`）
- 構図：**過去に生成した絵を「元絵」に選び、今の方式で描き直す**（Godot の「元絵を選ぶ…」。設定は `tools/comfy/pipeline_okaasan.json` の `source`）。元絵がない場面は、絵コンテのラフから作った構図画像（`tools/comfy/inputs/ctrlB_sceneNN.png`）を ControlNet に渡す
- **母の見た目は三面図で固定**：`art/mother_3view.png`（2026-12-02、Magnific で作成）。正面・横・後ろを `tools/comfy/inputs/ref_mom3v_*.png` に切り出し、IP-Adapter（weight 0.8）で母を描く場面に効かせる。どの場面に効かせるかは `tools/comfy/mother_okaasan.json`
- 320×180 にボックス縮小 → **16色**（ディザなし）→ 仕上げに**全場面共通の24色**（`tools/comfy/palette_okaasan.gpl`、見本 `art/palette_okaasan.png`）にそろえる：`python tools/comfy/unify_palette.py --apply tools/comfy/palette_okaasan.gpl <出力先> <画像...>`。明るい赤は母の目だけ、血は暗い赤茶（YouTube の広告基準対策）。手で直すときもこのパレットを使う。`tools/comfy/to_pixel.py`（母の場面は `eyes=1` で赤い目を1つだけ残す。`crop=(x0,y0,x1,y1)` で寄りの切り抜き）
- 生成のコツ：男性は `2boys, male focus`、ネガティブに `1girl, female`。窓の外の光など「物」は化物にされやすいので、ネガティブに `monster, creature, silhouette`
- プロンプトの要点：母は **40代前半・2メートル超え**（`mature female, middle-aged woman, early 40s, gaunt face, extremely tall woman over 2 meters tall, towering`、ネガティブに `child, loli, young girl, teenager, petite, cute`）。`very long straight black hair, long bangs covering her face, one red eye visible through hair, dirty white kimono, blood stains, red obi`。ネガティブに `two red eyes`

## 作り方と分担（2026-11-29 改訂）
1. **台本＋絵コンテ**（Misato）：台本に `#= 番号 場面名` を書く。Claude が `tools/conte/make_conte.py` で絵コンテのテンプレートを作り、Misato さんが Krita で荒いラフを描く（ポーズが重要な場面は、人物のラフを1枚追加）。詳しく描くときは `--large` で1ページ2コマ版（カメラ・人物・背景・光の欄つき）
2. **生成**（Claude）：ラフを構図画像にして ComfyUI で生成（上の手順）。人物も背景も、すべてここで作る
3. **ドット化と仕上げ**（Claude）：320×180・40色に変換し、目などを描き足す
4. **確認**（Misato）：基準の1枚はできたので、以降は完成品だけ確認。ポーズが違えば、ラフを1枚もらって作り直す
- ファイルはチャットに貼らず、作業フォルダ `E:\NovelMovie_gen`（2026-11-29 にドキュメントから移動）またはリポジトリに置いてもらい、Claude が縮小して確認する（トークン節約）

## 確定したキャラ設定
- **母**（私のお母さんは変わり者）：床まで届く黒髪が体の前後を覆う／前髪の間から赤い片目／袖の広い白い着物と帯／腰から深く曲がった猫背／異様に長い腕。持ち物は出刃包丁のような包丁。三面図は Misato さん作
