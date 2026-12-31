#!/usr/bin/env python3
"""Puts a piece of a mockup and one of our pictures next to each other, and says how their colours differ.

    python3 compare.py mockup.jpg 500,130,820,380 ours.jpg out.png [x0,y0,x1,y1 of ours]
"""
import sys
from PIL import Image
import numpy as np

mock, box, ours, out, *cut = sys.argv[1:]
a = Image.open(mock).convert("RGB").crop([int(x) for x in box.split(",")])
b = Image.open(ours).convert("RGB")
if cut:
    b = b.crop([int(x) for x in cut[0].split(",")])
high = 620
a, b = (i.resize((round(i.width * high / i.height), high), Image.LANCZOS) for i in (a, b))
page = Image.new("RGB", (a.width + b.width + 12, high), "black")
page.paste(a, (0, 0))
page.paste(b, (a.width + 12, 0))
page.thumbnail((1900, 1900))
page.save(out)
for name, i in (("mockup", a), ("ours", b)):
    p = np.asarray(i).reshape(-1, 3)
    print(name, "average", p.mean(0).round().astype(int), "dark/middle/bright", np.percentile(p.mean(1), [5, 50, 95]).round().astype(int))
