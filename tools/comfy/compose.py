"""人物と背景を別々に生成して重ねる（NovelMovie）

人物は「plain grey background（単色の背景）」で生成し、画像の外周から
背景色とつながっている部分を抜いて切り抜く。白い着物など、背景に近い色でも
人物の内側にあるものは残る（外周から塗りつぶしでたどれる部分だけを抜くため）。

使い方（Python から）:
    from compose import cutout, compose
    fig = cutout("母.png")                       # RGBA（背景が透明）
    img = compose("背景.png", [(fig, dict(x=0, y=0, scale=1.0))], "合成.png")
    # その後 to_pixel.to_pixel("合成.png", "assets/bg/xxx.png", eyes=1)
"""
import numpy as np
from PIL import Image, ImageFilter
import imgops


def cutout(src, tol=38, feather=1):
    """単色背景の人物画像から背景を抜き、RGBA で返す。
    tol: 背景色とみなす色の差（大きいほど広く抜く）"""
    im = Image.open(src).convert("RGB") if isinstance(src, str) else src.convert("RGB")
    a = np.asarray(im).astype(int)
    h, w, _ = a.shape
    # 背景色＝外周の色の中央値
    edge = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bgc = np.median(edge, axis=0)
    near = np.abs(a - bgc).sum(axis=2) < tol * 3 / 2
    # 外周からつながっている「背景色に近い」部分だけを背景とする（人物の内側の白などは残る）
    bg = imgops.border_connected(near)
    fg = ~bg
    # 離れた小さな欠片（血しぶきなど）は捨て、一番大きなかたまり＝人物だけ残す（縮小して判定）
    sm = np.asarray(Image.fromarray((fg * 255).astype(np.uint8)).resize((w // 4, h // 4), Image.BOX)) > 127
    lab2, n2 = imgops.label(sm)
    if n2 > 1:
        sizes = np.bincount(lab2.ravel())[1:]
        keep = lab2 == (int(np.argmax(sizes)) + 1)
        keep = np.asarray(Image.fromarray((keep * 255).astype(np.uint8)).resize((w, h), Image.NEAREST)) > 127
        fg = fg & imgops.dilate(keep, 3)
    fg = imgops.erode(fg, 1)
    # 緑のにじみを消す（G が R・B より強い部分は G を抑える）
    a2 = a.copy()
    gmax = np.maximum(a2[..., 0], a2[..., 2])
    spill = a2[..., 1] > gmax
    a2[..., 1][spill] = gmax[spill]
    im = Image.fromarray(a2.astype(np.uint8))
    alpha = Image.fromarray((fg * 255).astype(np.uint8))
    if feather:
        alpha = alpha.filter(ImageFilter.GaussianBlur(feather))
    out = im.convert("RGBA")
    out.putalpha(alpha)
    return out


def match_tone(fig, bg, amount=0.6):
    """人物の明るさと色味を背景に寄せる（人物だけ浮かないように）。amount: 0=そのまま 1=背景に完全に寄せる"""
    b = np.asarray(bg.convert("RGB")).reshape(-1, 3).astype(float)
    f = np.asarray(fig).astype(float)
    m = f[..., 3] > 128
    fmean = f[..., :3][m].mean(axis=0)
    bmean = b.mean(axis=0)
    gain = (bmean / np.maximum(fmean, 1)) ** amount
    glow = (f[..., 0] > 170) & (f[..., 1] < 90) & (f[..., 2] < 90)  # 光る赤い目は暗くしない
    keep = f[..., :3][glow].copy()
    f[..., :3] = np.clip(f[..., :3] * gain, 0, 255)
    f[..., :3][glow] = keep
    return Image.fromarray(f.astype(np.uint8), "RGBA")


def compose(bg, layers, dst=None, size=(1344, 768)):
    """背景の上に人物（RGBA）を重ねる。
    layers: [(RGBA画像, dict(x=..., y=..., scale=..., below_y=None))]
      below_y を指定すると、その高さより下（テーブルの手前など）は描かない
      tone=0.5 などで人物の明るさ・色味を背景に寄せる"""
    base = (Image.open(bg) if isinstance(bg, str) else bg).convert("RGBA").resize(size, Image.LANCZOS)
    for fig, opt in layers:
        if opt.get("tone"):
            fig = match_tone(fig, base, opt["tone"])
        s = opt.get("scale", 1.0)
        f = fig.resize((int(fig.width * s), int(fig.height * s)), Image.LANCZOS) if s != 1.0 else fig
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        layer.paste(f, (int(opt.get("x", 0)), int(opt.get("y", 0))), f)
        by = opt.get("below_y")
        if by is not None:
            a = np.asarray(layer).copy()
            a[int(by):, :, 3] = 0
            layer = Image.fromarray(a)
        base = Image.alpha_composite(base, layer)
    out = base.convert("RGB")
    if dst:
        out.save(dst)
    return out
