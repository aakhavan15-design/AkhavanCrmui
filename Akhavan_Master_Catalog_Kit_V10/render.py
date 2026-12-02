"""usage: python render.py interior.html out_rgb.pdf   (Chromium via Playwright, 176x246mm = 170x240 + 3mm bleed)"""
import sys, os
from playwright.sync_api import sync_playwright
html, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 665, 'height': 930})
    pg.goto('file://' + os.path.abspath(html)); pg.wait_for_timeout(1500)
    pg.pdf(path=out, width='176mm', height='246mm', print_background=True, prefer_css_page_size=True); b.close()
