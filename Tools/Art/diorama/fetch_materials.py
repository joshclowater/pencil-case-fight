#!/usr/bin/env python3
"""Fetches the photographed surfaces and a few models that real.py uses, from polyhaven.com (all CC0, about 460 MB).

    python3 Tools/Art/diorama/fetch_materials.py

They go to Tools/Art/diorama/materials, which git ignores. Only needed to make the art again: the game has the finished pictures.
"""
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent / "materials"
SURFACES = "oak_veneer_01 oak_wood_planks wood_table_001 plywood fine_grained_wood white_planks_clean wood_floor rough_linen denim_fabric_04 cotton_jersey wool_boucle knitted_fleece terracotta_floor_tiles white_plaster_02 brown_leather"
CLOSE_UP = "oak_veneer_01 oak_wood_planks"  # These fill half the screen, so they are needed in full size as well.
MODELS = "book_encyclopedia_set_01 decorative_book_set_01 binder_notebook clipboard cardboard_box_01 potted_plant_02 planter_pot_clay office_notepads medical_tape plastic_container cheiridopsis_succulent"


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch"}), timeout=60).read()


def wanted():
    for name in SURFACES.split():
        files = json.loads(get("https://api.polyhaven.com/files/" + name))
        for kind, short in (("Diffuse", "color"), ("nor_gl", "normal"), ("Rough", "rough"), ("Displacement", "height")):
            if "2k" in files.get(kind, {}):
                yield files[kind]["2k"]["jpg"]["url"], HERE / "tex" / ("%s_%s.jpg" % (name, short))
    for name in CLOSE_UP.split():
        files = json.loads(get("https://api.polyhaven.com/files/" + name))
        for kind, short in (("Diffuse", "color"), ("Rough", "rough"), ("Displacement", "height")):
            yield files[kind]["8k"]["jpg"]["url"], HERE / "tex" / ("%s_8k_%s.jpg" % (name, short))
    for name in MODELS.split():
        file = json.loads(get("https://api.polyhaven.com/files/" + name))["blend"]["1k"]["blend"]
        yield file["url"], HERE / "mod" / name / (name + ".blend")
        for path, more in file.get("include", {}).items():
            yield more["url"], HERE / "mod" / name / path


def fetch(job):
    url, path = job
    if path.exists() or not url.startswith("https://dl.polyhaven.org/") or HERE not in path.resolve().parents:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(get(url))
    return 1


if __name__ == "__main__":
    with ThreadPoolExecutor(8) as pool:
        print("fetched", sum(pool.map(fetch, list(wanted()))), "files")
