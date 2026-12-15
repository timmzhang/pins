#!/usr/bin/env python3
"""把当前目录的 HTML 视觉稿渲染成上一级 PNG（2x，整页高度自适应）。"""
import pathlib, sys
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
OUT = HERE.parent
OUT.mkdir(parents=True, exist_ok=True)

targets = sys.argv[1:] or sorted(p.name for p in HERE.glob("*.html"))

with sync_playwright() as p:
    b = p.chromium.launch()
    for name in targets:
        f = HERE / name
        pg = b.new_page(viewport={"width": 1700, "height": 900}, device_scale_factor=2)
        pg.goto(f.as_uri())
        pg.wait_for_timeout(300)
        w = pg.evaluate("Math.ceil(document.body.getBoundingClientRect().width)")
        pg.set_viewport_size({"width": w, "height": 900})
        pg.wait_for_timeout(200)
        h = pg.evaluate(
            "Math.ceil(Math.max(...[...document.body.children].map(e=>e.getBoundingClientRect().bottom)))"
        )
        pg.set_viewport_size({"width": w, "height": max(h, 200)})
        pg.wait_for_timeout(150)
        png = OUT / (f.stem + ".png")
        pg.screenshot(path=str(png), full_page=True)
        print(f"{png.name}  {w}x{h}")
        pg.close()
    b.close()
