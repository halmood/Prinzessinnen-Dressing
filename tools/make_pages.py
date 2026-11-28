"""Erzeugt prototype-v2/app.html für GitHub Pages: dieselbe Seite wie das Artifact,
aber mit eigenem HTML-Gerüst (Artifacts fügen das Gerüst selbst hinzu)."""
import os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(root, 'prototype-v2', 'index.html'), encoding='utf-8').read()
head = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>:root { padding-top: env(safe-area-inset-top, 0px); padding-bottom: env(safe-area-inset-bottom, 0px); }
body { margin: 0; font: 14px system-ui, sans-serif; } [hidden] { display: none !important; }</style>
</head>
<body>
"""
open(os.path.join(root, 'prototype-v2', 'app.html'), 'w', encoding='utf-8').write(head + src + "\n</body>\n</html>\n")
print("app.html geschrieben")
