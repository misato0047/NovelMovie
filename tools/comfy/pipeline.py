"""NovelMovie の絵づくりを最初から最後まで自動で行う（Claude が1つずつ操作しなくてよいように）

  python tools/comfy/pipeline.py run   設定の全場面を ComfyUI で生成 → 受け取り → 合成 → 16色 → 一覧
  python tools/comfy/pipeline.py post  生成はせず、ComfyUI にある最新の結果から 合成 → 16色 → 一覧 だけ作り直す
  python tools/comfy/pipeline.py run 03 06   場面番号を付けると、その場面だけ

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


def generate(comfy, cfg, scenes):
    names = sorted({n for s in scenes for n in (s.get("image"), s.get("bg"), s.get("fig")) if n})
    sent = set()
    pids = {}
    for name in names:
        wf = load_wf(name)
        for img in wf_inputs(wf):
            if img not in sent:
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


def post(comfy, cfg, scenes, workdir):
    from compose import cutout, compose
    from to_pixel import to_pixel
    rv = os.path.join(workdir, "review")
    os.makedirs(rv, exist_ok=True)
    rows = []
    for s in scenes:
        sid = s["id"]
        say(f"場面{sid}：受け取り・合成・16色")
        cands = []
        if s.get("image"):
            for k, p in enumerate(collect(comfy, workdir, s["image"])):
                cands.append(p)
        else:
            bgs = collect(comfy, workdir, s["bg"])
            figs = collect(comfy, workdir, s["fig"])
            pl = s.get("place", {})
            for bi, fi in itertools.product(range(len(bgs)), range(len(figs))):
                fig = cutout(figs[fi], tol=s.get("tol", 40))
                dst = os.path.join(rv, f"{sid}_comp_b{bi}f{fi}.png")
                compose(bgs[bi], [(fig, pl)], dst)
                cands.append(dst)
        outs = []
        for k, p in enumerate(cands):
            dst = os.path.join(rv, f"{sid}_{k}.png")
            to_pixel(p, dst, colors=cfg.get("colors", 16), eyes=s.get("eyes"),
                     crop=tuple(s["crop"]) if s.get("crop") else None)
            outs.append(dst)
        if not outs:
            say(f"× 場面{sid}：ComfyUI に結果が見つかりません（まだ生成していない？）")
        rows.append((s, outs))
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
    scenes = [s for s in cfg["scenes"] if not only or s["id"] in only]
    comfy = Comfy(cfg.get("comfy", "http://127.0.0.1:8188"))
    if not comfy.ok():
        say("× ComfyUI につながりません。Comfy Desktop を起動してから、もう一度押してください。")
        sys.exit(1)
    try:
        if mode == "run":
            generate(comfy, cfg, scenes)
        post(comfy, cfg, scenes, workdir)
        say("おわり")
    except Exception as e:  # 途中で止まっても理由が Godot に見えるように
        say(f"× エラーで止まりました：{e!r}")
        raise


if __name__ == "__main__":
    main()
