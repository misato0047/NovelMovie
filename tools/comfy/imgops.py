"""画像処理の小さな部品（numpy と Pillow だけで動く。scipy は使わない）"""
from collections import deque

import numpy as np
from PIL import Image, ImageFilter


def _to_img(mask):
    return Image.fromarray((np.asarray(mask, dtype=bool) * 255).astype(np.uint8))


def dilate(mask, iterations=1):
    """白い部分を周りに広げる（3x3）"""
    im = _to_img(mask)
    for _ in range(iterations):
        im = im.filter(ImageFilter.MaxFilter(3))
    return np.asarray(im) > 127


def erode(mask, iterations=1):
    """白い部分を内側に削る（3x3）"""
    im = _to_img(mask)
    for _ in range(iterations):
        im = im.filter(ImageFilter.MinFilter(3))
    return np.asarray(im) > 127


def label(mask):
    """つながった部分ごとに番号を付ける（4近傍）。小さい画像用。戻り値 (番号の配列, 個数)"""
    m = np.asarray(mask, dtype=bool)
    h, w = m.shape
    lab = np.zeros((h, w), dtype=np.int32)
    n = 0
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if lab[y0, x0]:
            continue
        n += 1
        lab[y0, x0] = n
        q = deque([(y0, x0)])
        while q:
            y, x = q.popleft()
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and m[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n
                    q.append((yy, xx))
    return lab, n


def bbox(comp):
    ys, xs = np.nonzero(comp)
    return ys.min(), ys.max() + 1, xs.min(), xs.max() + 1


def border_connected(mask):
    """画像の外周とつながっている部分だけを True にする（大きい画像でも速いよう縮小して判定）"""
    m = np.asarray(mask, dtype=bool)
    h, w = m.shape
    s = max(1, int(max(h, w) / 400))
    small = np.asarray(_to_img(m).resize((w // s, h // s), Image.BOX)) > 200  # 縮小後も「ほぼ背景」の所だけ
    lab, n = label(small)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist()) - {0}
    keep = np.isin(lab, list(edge))
    big = np.asarray(_to_img(keep).resize((w, h), Image.NEAREST)) > 127
    # 縮小で消えた細い背景も拾う：元の背景色マスクと、広げた外周領域の重なり
    return m & dilate(big, max(1, s))
