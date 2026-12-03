"""NovelMovie の絵づくりを最初から最後まで自動で行う（Claude が1つずつ操作しなくてよいように）

  python tools/comfy/pipeline.py run   設定の全場面を ComfyUI で生成 → 受け取り → 合成 → 16色 → 一覧
  python tools/comfy/pipeline.py post  生成はせず、ComfyUI にある最新の結果から 合成 → 16色 → 一覧 だけ作り直す
  python tools/comfy/pipeline.py run 03 06   場面番号を付けると、その場面だけ
  python tools/comfy/pipeline.py run src     「元絵」を指定した場面だけ（元絵から今の方式で描き直す）

元絵：場面の設定に "source": {"path": 過去の絵, "wf": 使うワークフロー, "denoise": 0.5} を書くと、
      白紙から描かずに元絵の構図のまま、今の方式（CinEro → ScyraX）で描き直す。

設定: tools/comfy/pipeline_okaasan.json（場面ごとのワークフロー・合成位置・切り抜き）
出力: <workdir>/review/review.png（一覧）と <workdir>/review/<場面>_<候補>.png（16色の候補）
      <workdir>/pipeline_status.txt（進み具合。Godot の NovelMovie タブが表示する）
必要なもの: Python 3 と Pillow・numpy（ComfyUI に付いている Python で可）、起動中の ComfyUI
"""
import itertools
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "twostage"))

CONFIG = os.path.join(HERE, "pipeline_okaasan.json")
STATUS = None


def say(msg):
    """進み具合を画面とファイルの両方に出す"""
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    if STATUS:
        with open(STATUS, "a", encoding="utf-8") as f:
            f.write(line + "\n")


# ---------------------------------------------------------------- ComfyUI API
class Comfy:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.client = str(uuid.uuid4())

    def _get(self, path):
        with urllib.request.urlopen(self.url + path, timeout=60) as r:
            return r.read()

    def ok(self):
        try:
            self._get("/system_stats")
            return True
        except Exception:
            return False

    def upload(self, path):
        """構図画像などを ComfyUI の input に送る（同名は上書き）"""
        name = os.path.basename(path)
        boundary = uuid.uuid4().hex
        data = open(path, "rb").read()
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n"
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
                f"Content-Type: image/png\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(self.url + "/upload/image", data=body,
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        urllib.request.urlopen(req, timeout=120).read()

    def submit(self, wf):
        req = urllib.request.Request(self.url + "/prompt", data=json.dumps({"prompt": wf, "client_id": self.client}).encode(),
                                     headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=60).read())["prompt_id"]

    def history(self, pid=None):
        return json.loads(self._get("/history" + (f"/{pid}" if pid else "?max_items=500")))

    def download(self, img, dst):
        q = urllib.parse.urlencode({"filename": img["filename"], "subfolder": img.get("subfolder", ""), "type": img.get("type", "output")})
        with open(dst, "wb") as f:
            f.write(self._get("/view?" + q))


def final_images(entry, save_node="11"):
    """履歴1件から、2段目（完成）の保存ノードの画像だけ取り出す"""
    out = entry.get("outputs", {}).get(save_node, {})
    return out.get("images", [])


def latest_results(comfy, prefix, save_node="11"):
    """ComfyUI の履歴から、そのワークフロー（保存名 prefix）の一番新しい完成画像を探す"""
    best, best_t = [], -1
    for pid, e in comfy.history().items():
        imgs = [i for i in final_images(e, save_node) if i["filename"].startswith(prefix + "_0")]
        if not imgs:
            continue
        msgs = e.get("status", {}).get("messages", [])
        t = max([m[1].get("timestamp", 0) for m in msgs if isinstance(m, list) and len(m) > 1 and isinstance(m[1], dict)] or [0])
        if t >= best_t:
            best, best_t = imgs, t
    return best


# ---------------------------------------------------------------- 本体
def load_wf(name):
    return json.load(open(os.path.join(HERE, "twostage", f"wf_{name}.json"), encoding="utf-8"))


def wf_inputs(wf):
    return sorted({n["inputs"]["image"] for n in wf.values() if n.get("class_type") == "LoadImage"})


def result_names(s):
    """その場面の生成結果の保存名（元絵から描き直す場面は R<番号>）"""
    if s.get("source"):
        return {"image": f"R{s['id']}"}
    return {k: s[k] for k in ("image", "bg", "fig") if s.get(k)}


MOTHER = os.path.join(HERE, "mother_okaasan.json")


def apply_mother(w, sid):
    """mother_okaasan.json に載っている場面なら、母を三面図を見本に描くようにする"""
    if not os.path.exists(MOTHER):
        return w
    m = json.load(open(MOTHER, encoding="utf-8"))
    sc = m.get("scenes", {}).get(sid)
    if not sc:
        return w
    if isinstance(sc, str):
        sc = {"view": sc}
    view = sc.get("view", "front")
    w["20"] = {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file": "ip-adapter_sdxl_vit-h.safetensors"}}
    w["21"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "clip-vision_vit-h.safetensors"}}
    w["22"] = {"class_type": "LoadImage", "inputs": {"image": m["ref"][view]}, "_meta": {"title": "母の三面図"}}
    w["23"] = {"class_type": "IPAdapterAdvanced", "inputs": {"model": ["1", 0], "ipadapter": ["20", 0], "image": ["22", 0],
               "clip_vision": ["21", 0], "weight": m.get("weight", 0.8), "weight_type": "linear", "combine_embeds": "concat",
               "start_at": 0.0, "end_at": m.get("end_at", 1.0), "embeds_scaling": "V only"}, "_meta": {"title": "母の見た目を三面図に合わせる"}}
    w["9"]["inputs"]["model"] = ["23", 0]
    for k in ("2", "41"):
        for a, b in m.get("prompt_replace", []):
            w[k]["inputs"]["text"] = w[k]["inputs"]["text"].replace(a, b)
    if "30" in w and m.get("restyle_denoise"):  # 元絵から描き直す場面は、母を描き直せるよう少し強めに
        w["9"]["inputs"]["denoise"] = sc.get("denoise", max(w["9"]["inputs"]["denoise"], m["restyle_denoise"]))
    return w


def restyle_wf(s):
    from make_two_stage import restyle_from
    src = s["source"]
    name = f"src_{s['id']}.png"
    w = restyle_from(load_wf(src["wf"]), name, denoise_a=src.get("denoise", 0.5), keep_ctrl=src.get("keep_ctrl", False))
    pre = f"R{s['id']}"
    w["11"]["inputs"]["filename_prefix"] = f"novelmovie/{pre}"
    w["13"]["inputs"]["filename_prefix"] = f"novelmovie/{pre}_A"
    return pre, name, apply_mother(w, s["id"])


def generate(comfy, cfg, scenes):
    jobs = {}  # 保存名 → ワークフロー
    for s in scenes:
        if s.get("source"):
            pre, name, w = restyle_wf(s)
            path = s["source"]["path"]
            tmp = os.path.join(cfg["workdir"], "review", name)
            os.makedirs(os.path.dirname(tmp), exist_ok=True)
            from PIL import Image
            Image.open(path).convert("RGB").save(tmp)  # ComfyUI には決まった名前で送る
            comfy.upload(tmp)
            jobs[pre] = w
        else:
            for kind, n in result_names(s).items():
                w = load_wf(n)
                jobs[n] = w if kind == "bg" else apply_mother(w, s["id"])
    sent = set()
    pids = {}
    for name, wf in jobs.items():
        for img in wf_inputs(wf):
            if img not in sent and os.path.exists(os.path.join(HERE, "inputs", img)):
                comfy.upload(os.path.join(HERE, "inputs", img))
                sent.add(img)
        pids[name] = comfy.submit(wf)
    say(f"ComfyUI に {len(pids)} 本の生成を頼みました。終わるまで待ちます（1本 2〜3 分）")
    left = dict(pids)
    t0 = time.time()
    while left:
        time.sleep(10)
        for name, pid in list(left.items()):
            h = comfy.history(pid)
            if pid in h:
                st = h[pid].get("status", {})
                if st.get("status_str") == "error":
                    say(f"× {name} は ComfyUI でエラーになりました")
                left.pop(name)
                say(f"生成済み {len(pids) - len(left)}/{len(pids)}：{name}（{int(time.time() - t0) // 60}分経過）")
        if time.time() - t0 > 3 * 3600:
            say("3時間たっても終わらないので打ち切りました")
            break


def collect(comfy, workdir, name):
    """完成画像を workdir/out/<name>/ に受け取り、パスの一覧を返す"""
    imgs = latest_results(comfy, name)
    d = os.path.join(workdir, "out", name)
    os.makedirs(d, exist_ok=True)
    paths = []
    for k, img in enumerate(imgs):
        p = os.path.join(d, f"final_{k}.png")
        comfy.download(img, p)
        paths.append(p)
    return paths


def post(comfy, cfg, scenes, workdir, all_scenes=None):
    from compose import cutout, compose
    from to_pixel import to_pixel
    rv = os.path.join(workdir, "review")
    os.makedirs(rv, exist_ok=True)
    rows = []
    for s in scenes:
        sid = s["id"]
        say(f"場面{sid}：受け取り・合成・16色")
        cands = []
        rn = result_names(s)
        if rn.get("image"):
            for k, p in enumerate(collect(comfy, workdir, rn["image"])):
                cands.append(p)
        else:
            bgs = collect(comfy, workdir, rn["bg"])
            figs = collect(comfy, workdir, rn["fig"])
            pl = s.get("place", {})
            for bi, fi in itertools.product(range(len(bgs)), range(len(figs))):
                fig = cutout(figs[fi], tol=s.get("tol", 40))
                dst = os.path.join(rv, f"{sid}_comp_b{bi}f{fi}.png")
                compose(bgs[bi], [(fig, pl)], dst)
                cands.append(dst)
        outs = []
        for k, p in enumerate(cands):
            dst = os.path.join(rv, f"{sid}_{k}.png")
            to_pixel(p, dst, colors=int(cfg.get("colors", 16)), eyes=int(s["eyes"]) if s.get("eyes") else None,
                     crop=tuple(int(v) for v in s["crop"]) if s.get("crop") else None)
            outs.append(dst)
        if not outs:
            say(f"× 場面{sid}：ComfyUI に結果が見つかりません（まだ生成していない？）")
        rows.append((s, outs))
    # 今回作らなかった場面も、前回の候補で一覧に並べる（一覧はいつも全場面）
    done = {s["id"]: o for s, o in rows}
    rows = []
    for s in (all_scenes or scenes):
        if s["id"] in done:
            rows.append((s, done[s["id"]]))
        else:
            import glob
            old = sorted(glob.glob(os.path.join(rv, f"{s['id']}_[0-9].png")))
            rows.append((s, old))
    sheet(rows, os.path.join(rv, "review.png"))
    say("一覧ができました：" + os.path.join(rv, "review.png"))


def sheet(rows, dst, tw=320, th=180):
    """場面ごとに1行、候補を横に並べた一覧（候補番号つき）"""
    from PIL import Image, ImageDraw
    ncol = max([len(o) for _, o in rows] + [1])
    lab = 150
    W = Image.new("RGB", (lab + ncol * (tw + 4), len(rows) * (th + 4)), (20, 20, 20))
    d = ImageDraw.Draw(W)
    font = None
    for fp in ("C:/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/YuGothM.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        if os.path.exists(fp):
            from PIL import ImageFont
            font = ImageFont.truetype(fp, 18)
            break
    for r, (s, outs) in enumerate(rows):
        y = r * (th + 4)
        d.text((6, y + 6), f"{s['id']} {s.get('title', '')}", fill=(255, 220, 0), font=font)
        d.text((6, y + 30), s.get("asset", ""), fill=(180, 180, 180), font=font)
        if s.get("source"):
            d.text((6, y + 54), "元絵から", fill=(120, 200, 255), font=font)
        for k, p in enumerate(outs):
            x = lab + k * (tw + 4)
            W.paste(Image.open(p).convert("RGB").resize((tw, th), Image.NEAREST), (x, y))
            d.text((x + 4, y + 2), str(k), fill=(255, 220, 0), font=font)
    W.save(dst)


def main():
    global STATUS
    args = sys.argv[1:]
    mode = args[0] if args else "post"
    only = set(args[1:])
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    workdir = cfg["workdir"]
    os.makedirs(workdir, exist_ok=True)
    STATUS = os.path.join(workdir, "pipeline_status.txt")
    open(STATUS, "w", encoding="utf-8").close()
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        say(f"× この Python（{sys.executable}）には Pillow と numpy が入っていません。"
            "tools/comfy/pipeline_settings.cfg に、ComfyUI に付いている python.exe の場所を書いてください。")
        sys.exit(1)
    if "src" in only:
        scenes = [s for s in cfg["scenes"] if s.get("source")]
    else:
        scenes = [s for s in cfg["scenes"] if not only or s["id"] in only]
    comfy = Comfy(cfg.get("comfy", "http://127.0.0.1:8188"))
    if not comfy.ok():
        say("× ComfyUI につながりません。Comfy Desktop を起動してから、もう一度押してください。")
        sys.exit(1)
    try:
        if mode == "run":
            generate(comfy, cfg, scenes)
        post(comfy, cfg, scenes, workdir, cfg["scenes"])
        say("おわり")
    except Exception as e:  # 途中で止まっても理由が Godot に見えるように
        say(f"× エラーで止まりました：{e!r}")
        raise


if __name__ == "__main__":
    main()
