"""Amazon の商品画像を取ってきて、1枚の一覧画像にする（画像と商品名が合っているかを目で確かめる用）。

使い方: python3 _tools/imgcheck.py B0XXXXXXX B0YYYYYYY ...
- 画像は m.media-amazon.com（画像配信）から取るだけで、Amazon の商品ページや検索ページは開かない。
- 1x1 の画像しか返らない ASIN は「画像なし」＝サイトでは使わない。
"""
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path("/Volumes/HDPH-UT/ClaudeWork/home/sgg-nightly/tmp")


def main(asins):
    OUT.mkdir(parents=True, exist_ok=True)
    ok = []
    for a in asins:
        f = OUT / f"{a}.jpg"
        try:
            urllib.request.urlretrieve(f"https://m.media-amazon.com/images/P/{a}.09.LZZZZZZZ.jpg", f)
            w, h = Image.open(f).size
        except Exception as e:  # noqa: BLE001
            print(a, "取得失敗", e); continue
        if w <= 1:
            print(a, "画像なし（使わない）"); continue
        print(a, f"{w}x{h}"); ok.append(a)
    if not ok:
        return
    W = 240
    im = Image.new("RGB", (W * 4, (W + 20) * ((len(ok) + 3) // 4)), "white")
    d = ImageDraw.Draw(im)
    for i, a in enumerate(ok):
        x = Image.open(OUT / f"{a}.jpg").convert("RGB"); x.thumbnail((W, W))
        im.paste(x, ((i % 4) * W, (i // 4) * (W + 20))); d.text(((i % 4) * W + 4, (i // 4) * (W + 20) + W + 4), a, fill="black")
    g = OUT / "grid.jpg"; im.save(g)
    print("一覧画像:", g, "← Read で開いて、商品名と写真が合っているか確かめる")


if __name__ == "__main__":
    main(sys.argv[1:])
