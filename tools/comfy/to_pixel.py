"""ComfyUIの生成画像を NovelMovie の基準（320x180・16色・ディザなし）に変換する。
使い方: python to_pixel.py 入力.png 出力.png [色数=16]
- 縮小で消えやすい「光る赤い目」などの差し色は、減色後に元の色で描き戻す。
"""
import sys
import numpy as np
from PIL import Image

def shrink(src, size=(320, 180)):
    im = Image.open(src).convert("RGB")
    w, h = im.size
    tw = min(w, h * size[0] // size[1]); th = tw * size[1] // size[0]
    im = im.crop(((w - tw) // 2, (h - th) // 2, (w + tw) // 2, (h + th) // 2))
    return im.resize(size, Image.BOX), im

def accent_mask(full, size=(320, 180)):
    """元画像の『明るく鮮やかな赤』（光る目など）を 320x180 のマスクにする"""
    a = np.asarray(full).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = ((r > 170) & (g < 90) & (b < 90) & (r - g > 110)).astype(np.uint8) * 255
    small = np.asarray(Image.fromarray(m).resize(size, Image.BOX)) > 40
    # 「光る目」らしいものだけ残す：小さく（3〜60ドット、12x12以内）、まわりが暗く、強く光る赤い点。
    # スープ・血だまり（広い）や、細かい血しぶき（2ドット以下）は対象外
    from scipy import ndimage
    sm_rgb = np.asarray(Image.fromarray(np.asarray(full)).resize(size, Image.BOX)).astype(int)
    lum = np.asarray(Image.fromarray(sm_rgb.astype(np.uint8)).convert("L")).astype(float)
    lab, n = ndimage.label(small)
    keep = []
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        comp = lab == i
        area = comp.sum()
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        ring = ndimage.binary_dilation(comp, iterations=3) & ~ndimage.binary_dilation(comp, iterations=1)
        if 3 <= area <= 60 and h <= 12 and w <= 12 and lum[ring].mean() < 70 \
                and sm_rgb[comp][:, 0].max() >= 245:  # 光っている（ほぼ真っ赤）
            keep.append(i)
    small = np.isin(lab, keep)
    return small

def quantize(im, colors=16):
    return im.quantize(colors=colors, method=Image.Quantize.MEDIANCUT,
                       dither=Image.Dither.NONE).convert("RGB")

def to_pixel(src, dst, colors=16, pre=None, accents=True):
    small, full = shrink(src)
    if pre:
        small = pre(small)
    out = quantize(small, colors)
    if accents:
        m = accent_mask(full)
        o = np.asarray(out).copy()
        o[m] = (226, 36, 36)  # 光る赤（基準の1枚の目の色に近い）
        out = Image.fromarray(o)
    out.save(dst)
    return out

if __name__ == "__main__":
    to_pixel(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 16)
