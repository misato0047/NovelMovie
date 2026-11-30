"""見本のキャラ画像を IP-Adapter で参照して、同じ見た目の人物を別ポーズで生成するワークフローを作る
使い方: python make_ipa.py 元のwf.json 見本画像名 出力wf.json [weight=0.7]
（元の wf はノード1=モデル, 9=KSampler の txt2img＋ControlNet 形式）"""
import json, sys

def add_ipadapter(w, ref_image, weight=0.7):
    w["20"] = {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file": "ip-adapter_sdxl_vit-h.safetensors"}, "_meta": {"title": "IP-Adapter"}}
    w["21"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "clip-vision_vit-h.safetensors"}, "_meta": {"title": "CLIP Vision"}}
    w["22"] = {"class_type": "LoadImage", "inputs": {"image": ref_image}, "_meta": {"title": "キャラの見本"}}
    w["23"] = {"class_type": "IPAdapterAdvanced", "inputs": {
        "model": ["1", 0], "ipadapter": ["20", 0], "image": ["22", 0], "clip_vision": ["21", 0],
        "weight": weight, "weight_type": "linear", "combine_embeds": "concat",
        "start_at": 0.0, "end_at": 1.0, "embeds_scaling": "V only"}, "_meta": {"title": "見本の見た目を引き継ぐ"}}
    w["9"]["inputs"]["model"] = ["23", 0]
    return w

if __name__ == "__main__":
    w = json.load(open(sys.argv[1], encoding="utf-8"))
    add_ipadapter(w, sys.argv[2], float(sys.argv[4]) if len(sys.argv) > 4 else 0.7)
    json.dump(w, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
