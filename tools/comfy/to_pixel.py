"""ComfyUIの生成画像を NovelMovie の基準（320x180・16色・ディザなし）に変換する。
使い方: python to_pixel.py 入力.png 出力.png [色数=16]
- 縮小で消えやすい「光る赤い目」などの差し色は、減色後に元の色で描き戻す。
"""
import sys
import numpy as np

import imgops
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
    sm_rgb = np.asarray(Image.fromarray(np.asarray(full)).resize(size, Image.BOX)).astype(int)
    lum = np.asarray(Image.fromarray(sm_rgb.astype(np.uint8)).convert("L")).astype(float)
    lab, n = imgops.label(small)
    keep, weak = [], []
    for i in range(1, n + 1):
        comp = lab == i
        area = comp.sum()
        y0, y1, x0, x1 = imgops.bbox(comp)
        h, w = y1 - y0, x1 - x0
        if area > 220 or h > 20 or w > 20:
            continue
        ring = imgops.dilate(comp, 3) & ~imgops.dilate(comp, 1)
        if 3 <= area <= 220 and h <= 20 and w <= 20 and lum[ring].mean() < 70:
            rmax = sm_rgb[comp][:, 0].max()
            if rmax >= 245:      # 光っている（ほぼ真っ赤）
                keep.append(i)
            elif rmax >= 150:    # 少し暗い赤い点（もう片方の目など）
                weak.append(i)
    if eyes:
        # 母は「片目だけ」光る：一番強く光る点だけ残し、残り（暗めの赤い点も含む）は消す
        # 目は体の一番上にあるので、強く光る点のうち一番上のものを目とする（帯などの赤を選ばないように）
        # 画面の下半分の赤（帯・血だまり）は目ではない
        keep = [i for i in keep if np.argwhere(lab == i)[:, 0].mean() < size[1] * 0.5]
        weak = [i for i in weak if np.argwhere(lab == i)[:, 0].mean() < size[1] * 0.5]
        cands = sorted(keep, key=lambda i: np.argwhere(lab == i)[:, 0].mean()) + sorted(weak, key=lambda i: -sm_rgb[lab == i][:, 0].max())
        keep = cands[:eyes]
        # 消すのは「残した目のすぐ横（同じ高さ・近く）」にある点だけ。着物の血などは消さない
        centers = [np.argwhere(lab == i).mean(axis=0) for i in keep]
        dropped = []
        for i in cands[eyes:]:
            cy, cx = np.argwhere(lab == i).mean(axis=0)
            if any(abs(cy - ky) <= 8 and abs(cx - kx) <= 30 for ky, kx in centers):
                dropped.append(i)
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
            ring = imgops.dilate(drop, 4) & ~imgops.dilate(drop, 2)
            rc = o[ring]  # 消す目は、まわりで一番暗い色（髪）で塗る
            o[imgops.dilate(drop, 2)] = rc[rc.sum(axis=1).argmin()]
        # 大きく光る目（モデルによっては光が大きい）は、中心の数ドットだけを光る赤にする
        lab, n = imgops.label(m)
        for i in range(1, n + 1):
            comp = lab == i
            if comp.sum() > 30:
                cy, cx = [int(v) for v in np.argwhere(comp).mean(axis=0)]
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
