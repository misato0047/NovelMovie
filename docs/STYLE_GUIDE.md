# NovelMovie 絵の基準（スタイルガイド）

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
- 見本：`art/style_reference.png`、母の三面図：`art/mother_3view.png`、前傾ポーズのラフ：`art/mother_pose_forward.png`

## 生成の手順（ComfyUI、Misato さんのPCで無料・回数無制限）
- Comfy Desktop（ポート 8188、モデル置き場は `E:\krita-models\models`）を Claude が MCP（comfy-mcp）で操作する
- モデル：商用利用（生成画像の販売）が許可されたものだけを使う（`docs/MODEL_LICENSES.md`）。**使用モデルは `waiIllustriousSDXL_v170`（2026-11-30 決定）**。共通プロンプトに `1990s \(style\), retro artstyle` を入れる。ControlNet：`diffusion_pytorch_model_promax`（xinsir union、type=`hed/pidi/scribble/ted`）
- 絵コンテのラフを白線・黒地の構図画像（1344×768）にして ControlNet に渡す（strength 0.6〜0.75、end 0.6〜0.7）。ポーズが大事な場面ほど強く
- 構図画像：`tools/comfy/ctrl/sceneNN.png`、ワークフロー：`tools/comfy/wf_scene_txt2img.json`（作り直しは `wf_scene_img2img.json`、denoise 0.6）
- 1回 4案・約1分。良い案を選び、320×180 にボックス縮小 → **16色**に減色（ディザなし。2026-11-30 に40色から変更）→ 目などの差し色を描き足す
- 変換は `tools/comfy/to_pixel.py`（母の場面は `eyes=1` で赤い目を1つだけ残す。絵コンテに合わせて寄るときは `crop=(x0,y0,x1,y1)` で切り抜く。光る赤い目などの鮮やかな赤は、減色で消えないよう自動で描き戻す。目が2つ残ったら片方を髪の色で消す）
- 場面ごとのワークフローは `tools/comfy/scenes/wf_sceneNN*.json`（b, c は作り直し版）
- 生成のコツ（2026-11-29）：男性は `2boys, male focus` を入れ、ネガティブに `1girl, female` を入れないと少女になる。窓の外の光など「物」は人型の化物にされやすいので、ネガティブに `monster, creature, silhouette` を入れる。ラフの文字（「母」「手」など）は構図画像から消す
- プロンプトの要点：母は **40代前半・2メートル超え**（`mature female, middle-aged woman, early 40s, gaunt face, extremely tall woman over 2 meters tall, towering`、ネガティブに `child, loli, young girl, teenager, petite, cute`）。`extremely long black hair, hair covering face, one red eye visible through hair, dirty white kimono, stained kimono, old faded blood stains, red obi, long arms`。ネガティブに `two red eyes, clean clothes`
- 母のポーズは「異様な前傾姿勢」（腰から深く折れ、頭が垂れ、髪と腕が床までまっすぐ垂れる）が基本

## 作り方と分担（2026-11-29 改訂）
1. **台本＋絵コンテ**（Misato）：台本に `#= 番号 場面名` を書く。Claude が `tools/conte/make_conte.py` で絵コンテのテンプレートを作り、Misato さんが Krita で荒いラフを描く（ポーズが重要な場面は、人物のラフを1枚追加）。詳しく描くときは `--large` で1ページ2コマ版（カメラ・人物・背景・光の欄つき）
2. **生成**（Claude）：ラフを構図画像にして ComfyUI で生成（上の手順）。人物も背景も、すべてここで作る
3. **ドット化と仕上げ**（Claude）：320×180・40色に変換し、目などを描き足す
4. **確認**（Misato）：基準の1枚はできたので、以降は完成品だけ確認。ポーズが違えば、ラフを1枚もらって作り直す
- ファイルはチャットに貼らず、作業フォルダ `E:\NovelMovie_gen`（2026-11-29 にドキュメントから移動）またはリポジトリに置いてもらい、Claude が縮小して確認する（トークン節約）

## 確定したキャラ設定
- **母**（私のお母さんは変わり者）：床まで届く黒髪が体の前後を覆う／前髪の間から赤い片目／袖の広い白い着物と帯／腰から深く曲がった猫背／異様に長い腕。持ち物は出刃包丁のような包丁。三面図は Misato さん作
