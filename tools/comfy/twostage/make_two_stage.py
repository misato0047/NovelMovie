"""2段階生成ワークフローを作る：CinEro で描く → 同じ潜在画像を ScyraX でなぞり直す（1本のワークフローで実行）"""
import json

CIN = "CinEro-V6-R4c_00001_.safetensors"
SCY = "ScyraX Pastel Core_v1.2.1.safetensors"
STY_A = "masterpiece, best quality, illustration, semi-realistic illustration, painterly, detailed illustration, 1990s \\(style\\), "
STY_B = "masterpiece, best quality, amazing quality, illustration, 1990s \\(style\\), retro artstyle, "
NEG_STYLE = ", photo, photorealistic, realistic photo, 3d render, cgi, nude"


def build(prompt, negative, ctrl, strength=0.7, seed=1, prefix="x", batch=2, denoise=0.45,
          ipa_ref=None, ipa_weight=0.5):
    """prompt: 画風を除いた中身（場面・人物）。画風は段階ごとに付ける"""
    n = negative + NEG_STYLE
    w = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CIN}, "_meta": {"title": "1段目：CinEro"}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": STY_A + prompt, "clip": ["1", 1]}, "_meta": {"title": "1段目プロンプト"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": n, "clip": ["1", 1]}, "_meta": {"title": "1段目ネガティブ"}},
        "4": {"class_type": "LoadImage", "inputs": {"image": ctrl}, "_meta": {"title": "構図画像"}},
        "5": {"class_type": "ControlNetLoader", "inputs": {"control_net_name": "diffusion_pytorch_model_promax.safetensors"}},
        "6": {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["5", 0], "type": "hed/pidi/scribble/ted"}},
        "7": {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["2", 0], "negative": ["3", 0], "control_net": ["6", 0],
              "image": ["4", 0], "strength": strength, "start_percent": 0.0, "end_percent": 0.7, "vae": ["1", 2]}, "_meta": {"title": "構図を守る（1段目）"}},
        "8": {"class_type": "EmptyLatentImage", "inputs": {"width": 1344, "height": 768, "batch_size": batch}},
        "9": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["7", 0], "negative": ["7", 1], "latent_image": ["8", 0],
              "seed": seed, "steps": 28, "cfg": 5.5, "sampler_name": "euler_ancestral", "scheduler": "normal", "denoise": 1.0}, "_meta": {"title": "1段目：描く"}},
        "40": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": SCY}, "_meta": {"title": "2段目：ScyraX"}},
        "41": {"class_type": "CLIPTextEncode", "inputs": {"text": STY_B + prompt, "clip": ["40", 1]}, "_meta": {"title": "2段目プロンプト"}},
        "42": {"class_type": "CLIPTextEncode", "inputs": {"text": n, "clip": ["40", 1]}, "_meta": {"title": "2段目ネガティブ"}},
        "43": {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["41", 0], "negative": ["42", 0], "control_net": ["6", 0],
               "image": ["4", 0], "strength": min(strength, 0.5), "start_percent": 0.0, "end_percent": 0.6, "vae": ["40", 2]}, "_meta": {"title": "構図を守る（2段目）"}},
        "44": {"class_type": "KSampler", "inputs": {"model": ["40", 0], "positive": ["43", 0], "negative": ["43", 1], "latent_image": ["9", 0],
               "seed": seed + 1, "steps": 28, "cfg": 5.5, "sampler_name": "euler_ancestral", "scheduler": "normal", "denoise": denoise}, "_meta": {"title": "2段目：なぞり直す"}},
        "10": {"class_type": "VAEDecode", "inputs": {"samples": ["44", 0], "vae": ["40", 2]}},
        "11": {"class_type": "SaveImage", "inputs": {"images": ["10", 0], "filename_prefix": f"novelmovie/{prefix}"}, "_meta": {"title": "保存（完成）"}},
        "12": {"class_type": "VAEDecode", "inputs": {"samples": ["9", 0], "vae": ["1", 2]}},
        "13": {"class_type": "SaveImage", "inputs": {"images": ["12", 0], "filename_prefix": f"novelmovie/{prefix}_A"}, "_meta": {"title": "保存（1段目）"}},
    }
    if ipa_ref:
        w["20"] = {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file": "ip-adapter_sdxl_vit-h.safetensors"}}
        w["21"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "clip-vision_vit-h.safetensors"}}
        w["22"] = {"class_type": "LoadImage", "inputs": {"image": ipa_ref}, "_meta": {"title": "キャラの見本"}}
        w["23"] = {"class_type": "IPAdapterAdvanced", "inputs": {"model": ["1", 0], "ipadapter": ["20", 0], "image": ["22", 0], "clip_vision": ["21", 0],
                   "weight": ipa_weight, "weight_type": "linear", "combine_embeds": "concat", "start_at": 0.0, "end_at": 0.7, "embeds_scaling": "V only"},
                   "_meta": {"title": "見本の見た目を引き継ぐ（1段目）"}}
        w["9"]["inputs"]["model"] = ["23", 0]
    return w


def restyle_from(wf, source_image, denoise_a=0.5, batch=2, keep_ctrl=False):
    """2段階ワークフローを「元絵から描き直す」形にする：白紙の代わりに元絵から始める。
    denoise_a: 1段目（CinEro）でどれだけ描き直すか（小さいほど元絵の構図・形が残る）"""
    w = json.loads(json.dumps(wf))
    w["30"] = {"class_type": "LoadImage", "inputs": {"image": source_image}, "_meta": {"title": "元絵"}}
    w["31"] = {"class_type": "ImageScale", "inputs": {"image": ["30", 0], "upscale_method": "lanczos", "width": 1344, "height": 768, "crop": "center"}}
    w["32"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["31", 0], "vae": ["1", 2]}}
    w["33"] = {"class_type": "RepeatLatentBatch", "inputs": {"samples": ["32", 0], "amount": batch}}
    w["9"]["inputs"]["latent_image"] = ["33", 0]
    w["9"]["inputs"]["denoise"] = denoise_a
    w.pop("8", None)
    if not keep_ctrl:  # 元絵の構図を優先し、絵コンテの構図画像は使わない
        w["7"]["inputs"]["strength"] = 0.0
        w["43"]["inputs"]["strength"] = 0.0
    return w
