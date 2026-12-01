"""ComfyUIの生成画像を NovelMovie の基準（320x180・16色・ディザなし）に変換する。
使い方: python to_pixel.py 入力.png 出力.png [色数=16]
- 縮小で消えやすい「光る赤い目」などの差し色は、減色後に元の色で描き戻す。
"""
import sys
import numpy as np
from PIL import Image

def shrink(src, size=(320, 180), crop=None):
    im = Image.open(src).convert("RGB")
    if crop:  # 絵コンテに合わせて一部を切り抜いてアップにする（元画像の座標 x0,y0,x1,y1）
        im = im.crop(crop)
    w, h = im.size
    tw = min(w, h * size[0] // size[1]); th = tw * size[1] // size[0]
    im = im.crop(((w - tw) // 2, (h - th) // 2, (w + tw) // 2, (h + th) // 2))
    return im.resize(size, Image.BOX), im

def accent_mask(full, size=(320, 180), eyes=None):
    """元画像の『明るく鮮やかな赤』（光る目など）を 320x180 のマスクにする"""
    a = np.asarray(full).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = ((r > 170) & (g < 90) & (b < 90) & (r - g > 110)).astype(np.uint8) * 255
    small = np.asarray(Image.fromarray(m).resize(size, Image.BOX)) > 40
    # 「光る目」らしいものだけ残す：小さく（3〜220ドット、20x20以内）、まわりが暗く、強く光る赤い点。
    # スープ・血だまり（広い）や、細かい血しぶき（2ドット以下）は対象外
    from scipy import ndimage
    sm_rgb = np.asarray(Image.fromarray(np.asarray(full)).resize(size, Image.BOX)).astype(int)
    lum = np.asarray(Image.fromarray(sm_rgb.astype(np.uint8)).convert("L")).astype(float)
    lab, n = ndimage.label(small)
    keep, weak = [], []
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        comp = lab == i
        area = comp.sum()
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        ring = ndimage.binary_dilation(comp, iterations=3) & ~ndimage.binary_dilation(comp, iterations=1)
        if 3 <= area <= 220 and h <= 20 and w <= 20 and lum[ring].mean() < 70:
            rmax = sm_rgb[comp][:, 0].max()
            if rmax >= 245:      # 光っている（ほぼ真っ赤）
                keep.append(i)
            elif rmax >= 150:    # 少し暗い赤い点（もう片方の目など）
                weak.append(i)
    if eyes:
        # 母は「片目だけ」光る：一番強く光る点だけ残し、残り（暗めの赤い点も含む）は消す
        cands = sorted(keep, key=lambda i: -sm_rgb[lab == i][:, 0].sum()) + sorted(weak, key=lambda i: -sm_rgb[lab == i][:, 0].max())
        keep, dropped = cands[:eyes], cands[eyes:]
        return np.isin(lab, keep), np.isin(lab, dropped)
    small = np.isin(lab, keep)
    return small

def quantize(im, colors=16):
    return im.quantize(colors=colors, method=Image.Quantize.MEDIANCUT,
                       dither=Image.Dither.NONE).convert("RGB")

def to_pixel(src, dst, colors=16, pre=None, accents=True, crop=None, eyes=None):
    """eyes=1 で「光る目」を1つだけ残す（もう片方はまわりで一番暗い色＝髪で塗る）"""
    small, full = shrink(src, crop=crop)
    if pre:
        small = pre(small)
    out = quantize(small, colors)
    if accents:
        m = accent_mask(full, eyes=eyes)
        drop = None
        if isinstance(m, tuple):
            m, drop = m
        o = np.asarray(out).copy()
        if drop is not None and drop.any():
            from scipy import ndimage
            ring = ndimage.binary_dilation(drop, iterations=4) & ~ndimage.binary_dilation(drop, iterations=2)
            rc = o[ring]  # 消す目は、まわりで一番暗い色（髪）で塗る
            o[ndimage.binary_dilation(drop, iterations=2)] = rc[rc.sum(axis=1).argmin()]
        # 大きく光る目（モデルによっては光が大きい）は、中心の数ドットだけを光る赤にする
        from scipy import ndimage
        lab, n = ndimage.label(m)
        for i in range(1, n + 1):
            comp = lab == i
            if comp.sum() > 30:
                cy, cx = [int(v) for v in ndimage.center_of_mass(comp)]
                core = np.zeros_like(comp)
                core[max(cy - 1, 0):cy + 2, max(cx - 2, 0):cx + 2] = True
                o[comp & ~core] = (110, 20, 24)  # まわりの光は暗い赤
                comp = core
            o[comp] = (226, 36, 36)  # 光る赤（基準の1枚の目の色に近い）
        out = Image.fromarray(o)
    out.save(dst)
    return out

if __name__ == "__main__":
    to_pixel(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 16)
