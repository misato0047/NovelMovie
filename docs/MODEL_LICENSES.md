# 生成モデルの商用利用の確認記録

NovelMovie の絵は YouTube（収益化）や販売物に使うため、**生成画像の販売（商用利用）が許可されたモデルだけ**を使う。
作者は許可設定を後から変えられるので、新しいモデルを入れたとき・作品を公開する前に確認し直す。

確認方法：Civitai の公開API（`/api/v1/models/<ID>` の `allowCommercialUse`）。
`Image` が入っていれば「生成画像の販売可」。`RentCivit` だけなら Civitai のサイト上での生成のみ許可（＝手元で作った画像の販売は不可）。

## 確認結果（2026-11-30）

| ファイル | Civitai のモデル | 生成画像の販売 | 判断 |
|---|---|---|---|
| `waiIllustriousSDXL_v170.safetensors` | WAI-illustrious-SDXL（ID 827184） | 可（Image） | 使える |
| `flanime_v50f.fp16.safetensors` | RIN Flanime Illustrious（ID 1544647、v5.0） | 可（Image） | 使える |
| `mistoon_anime_illustrious.safetensors` | Mistoon_Anime（ID 24149、v1.0 Illustrious） | 可（Image） | 使える。※同じページの「v1.0 noobai」版は NoobAI 系（NoobAI は生成物を含む商用利用を禁止）なので使わない |
| `ScyraX Pastel Core_v1.2.1.safetensors` | ScyraX Pastel Core（ID 2021419、v1.2.1） | 可（Image） | 使える（2026-12-01 確認） |
| `CinEro-V6-R4c_00001_.safetensors` | CinEro ILL V6（ID 1404813、R4c DR34MY） | 可（Image） | 使える（2026-12-01 確認）。※同じ作者の「CinEro Illustrious」v1〜v5 は販売不可なので使わない |
| `oneObsession_anima29BV1.safetensors` | One obsession_Anima（ID 2695493） | 不可（RentCivit のみ） | 使わない |
| `MatureRitual-v2.0.4.safetensors` | MatureRitual（ID 994401） | 不可（RentCivit のみ） | 使わない |
| `hassakuXLIllustrious_v34.safetensors` | 未特定（検索で見つからず） | 未確認 | 確認できるまで使わない |
| IP-Adapter `ip-adapter_sdxl_vit-h.safetensors` | h94/IP-Adapter（Hugging Face） | Apache-2.0 | 使える |
| ControlNet `diffusion_pytorch_model_promax.safetensors` | xinsir/controlnet-union-sdxl-1.0（Hugging Face） | Apache-2.0 | 使える |

## 注意
- 上の3モデルはどれも Illustrious XL v0.1 が元（Fair AI Public License 1.0-SD）。このライセンスは生成画像の扱いを定めていない。開発元の OnomaAI は「収益目的での使用は推奨しない」と書いているが、禁止はしていない。
- 法的な判断が必要なときは専門家に確認する。
