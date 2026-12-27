# 公開（Cloudflare Pages）: 公開してよいファイルだけを _site/ に集めて wrangler で送る。
#   2026-12-27 GitHub Pages から移行（GitHub の規約が「主に商取引を促すサイト」の無料ホスティングを認めていないため）。
#   公開先: https://oya-mimamori.pages.dev/ （Cloudflare Pages プロジェクト oya-mimamori）
#   GitHub は保存場所のまま。旧住所 kurage-inc.github.io/senior-gift-guide/ は gh-pages ブランチの転送ページが新住所へ案内する。
#   使い方: python3 _tools/deploy.py   （先に _tools/build.py を実行しておく）
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
PROJECT = "oya-mimamori"
NOT_FOUND = """<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ページが見つかりません｜親の暮らし見守りガイド</title><meta name="robots" content="noindex"><link rel="stylesheet" href="/assets/site.css"></head>
<body><main style="max-width:640px;margin:60px auto;padding:0 20px"><h1>ページが見つかりません</h1>
<p>お探しのページは移動したか、なくなった可能性があります。</p><p><a href="/">トップページへ</a></p></main></body></html>
"""


def stage() -> int:
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    n = 0
    for f in ROOT.iterdir():
        if f.is_file() and (f.suffix == ".html" or f.name in ("sitemap.xml", "robots.txt")):
            shutil.copy2(f, SITE / f.name); n += 1
    shutil.copytree(ROOT / "assets", SITE / "assets")
    # サイト内リンクを .html なしの住所に（Cloudflare が .html を 308 で転送するため、1回の転送を省く）
    for h in SITE.glob("*.html"):
        s = h.read_text()
        s = re.sub(r'href="index\.html(#[^"]*)?"', lambda m: f'href="./{m.group(1) or ""}"', s)
        s = re.sub(r'href="([a-z0-9_-]+)\.html(#[^"]*)?"', lambda m: f'href="{m.group(1)}{m.group(2) or ""}"', s)
        h.write_text(s)
    # 存在しない住所はトップではなく 404 を返す（Pages は 404.html が無いとトップを 200 で返す）
    (SITE / "404.html").write_text(NOT_FOUND)
    # 旧 GitHub Pages の階層（/senior-gift-guide/...）で来た人をトップ階層へ
    (SITE / "_redirects").write_text("/senior-gift-guide/* /:splat 301\n")
    return n


def deploy() -> bool:
    n = stage()
    wr = shutil.which("wrangler", path="/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", ""))
    if not wr:
        print("wrangler が見つかりません", file=sys.stderr); return False
    env = {**os.environ, "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"}
    p = subprocess.run([wr, "pages", "deploy", str(SITE), "--project-name", PROJECT, "--branch", "main",
                        "--commit-dirty=true"], env=env, cwd=str(ROOT), capture_output=True, text=True, timeout=600)
    print(f"{n}ファイル＋assets を送信: " + ("成功" if p.returncode == 0 else "失敗"))
    print((p.stdout + p.stderr).strip()[-800:])
    return p.returncode == 0


if __name__ == "__main__":
    sys.exit(0 if deploy() else 1)
