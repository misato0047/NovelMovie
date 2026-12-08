"""全場面を共通のパレット（既定24色）にそろえる。

使い方:
  python unify_palette.py <出力フォルダ> <場面画像...>          # パレットを作って全場面に適用
  python unify_palette.py --apply <パレット.gpl> <出力フォルダ> <画像...>  # 既存パレットを使う

方針
- 母の赤い目（to_pixel が入れる (226,36,36)）だけを明るい赤に残す
- 血などほかの赤は、暗い赤茶に寄せる（YouTube の広告基準で「血が主役」に見えにくくするため）
- 白い着物・黒髪・肌など、母の色は固定色として必ず入れる
- 残りの色は、全場面をまとめてメディアンカットで選ぶ
"""
import os
import sys

import numpy as np
from PIL import Image

EYE = (226, 36, 36)
FIXED = [
    (16, 14, 18),     # 黒（髪・影）
    (58, 54, 64),     # 暗い灰
    (232, 228, 216),  # 白い着物
    (160, 156, 148),  # 着物の影
    (206, 198, 192),  # 青白い肌
    (92, 18, 22),     # 乾いた血（暗）
    (128, 40, 38),    # 乾いた血（中）
]


def load(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.int32)


def eye_mask(a):
    return (a[..., 0] == EYE[0]) & (a[..., 1] == EYE[1]) & (a[..., 2] == EYE[2])


def calm_reds(a):
    """目以外の鮮やかな赤を暗くする（パレット作りと適用の両方で使う）"""
    a = a.copy()
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    red = (r > 110) & (r > g * 1.8) & (r > b * 1.8) & ~eye_mask(a)
    a[red] = (a[red] * np.array([0.62, 0.55, 0.6])).astype(np.int32)
    return a


def build_palette(images, total=24, seed=0):
    """全場面の色を集め、暗い色ばかりに偏らないよう「色の種類」を重視して選ぶ
    （ピクセル数の平方根で重みづけした k-means。固定色は動かさない）"""
    cols, wts = [], []
    for a in images:
        c = calm_reds(a)[~eye_mask(a)]
        u, n = np.unique(c.reshape(-1, 3), axis=0, return_counts=True)
        cols.append(u)
        wts.append(np.sqrt(n / n.sum()))   # 場面ごとに同じ重み
    X = np.concatenate(cols).astype(float)
    w = np.concatenate(wts)
    fixed = np.array(FIXED, float)
    k = total - 1 - len(FIXED)
    rng = np.random.default_rng(seed)
    # 固定色から遠い色を優先して初期値に
    d0 = ((X[:, None] - fixed[None]) ** 2).sum(-1).min(1) * w
    C = X[rng.choice(len(X), k, replace=False, p=d0 / d0.sum())]
    for _ in range(60):
        allc = np.vstack([fixed, C])
        lab = ((X[:, None] - allc[None]) ** 2).sum(-1).argmin(1)
        for j in range(k):
            m = lab == len(fixed) + j
            if m.any():
                C[j] = (X[m] * w[m, None]).sum(0) / w[m].sum()
    return [EYE] + FIXED + [tuple(int(round(v)) for v in c) for c in C]


def apply(a, pal):
    """目のピクセルだけを EYE に、それ以外は EYE を除く色の最も近いものに"""
    eye = eye_mask(a)
    c = calm_reds(a)
    others = np.array(pal[1:])
    d = ((c[..., None, :] - others[None, None, :, :]) ** 2).sum(-1)
    out = others[d.argmin(-1)]
    out[eye] = EYE
    return Image.fromarray(out.astype(np.uint8))


def save_gpl(pal, path, name="okaasan"):
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"GIMP Palette\nName: {name}\nColumns: 8\n#\n")
        for r, g, b in pal:
            f.write(f"{r:3d} {g:3d} {b:3d}\n")


def load_gpl(path):
    pal = []
    for line in open(path, encoding="utf-8"):
        p = line.split()
        if len(p) >= 3 and all(x.isdigit() for x in p[:3]):
            pal.append(tuple(int(x) for x in p[:3]))
    return pal


def save_swatch(pal, path, cell=24):
    im = Image.new("RGB", (cell * 8, cell * ((len(pal) + 7) // 8)))
    for i, c in enumerate(pal):
        im.paste(c, ((i % 8) * cell, (i // 8) * cell, (i % 8 + 1) * cell, (i // 8 + 1) * cell))
    im.save(path)


def main(argv):
    if argv and argv[0] == "--apply":
        pal = load_gpl(argv[1])
        outdir, files = argv[2], argv[3:]
    else:
        outdir, files = argv[0], argv[1:]
        pal = None
    os.makedirs(outdir, exist_ok=True)
    imgs = [load(f) for f in files]
    if pal is None:
        pal = build_palette(imgs)
        save_gpl(pal, os.path.join(outdir, "palette.gpl"))
        save_swatch(pal, os.path.join(outdir, "palette.png"))
    for f, a in zip(files, imgs):
        apply(a, pal).save(os.path.join(outdir, os.path.basename(f)))
    print(f"{len(files)} 枚を {len(pal)} 色にそろえました → {outdir}")


if __name__ == "__main__":
    main(sys.argv[1:])
