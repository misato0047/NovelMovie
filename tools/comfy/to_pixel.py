"""ComfyUIの生成画像を NovelMovie の基準（320x180・40色・ディザなし）に変換する。
使い方: python to_pixel.py 入力.png 出力.png [色数=40]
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
    small = Image.fromarray(m).resize(size, Image.BOX)
    return np.asarray(small) > 40

def quantize(im, colors=40):
    return im.quantize(colors=colors, method=Image.Quantize.MEDIANCUT,
                       dither=Image.Dither.NONE).convert("RGB")

def to_pixel(src, dst, colors=40, pre=None, accents=True):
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
    to_pixel(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 40)
