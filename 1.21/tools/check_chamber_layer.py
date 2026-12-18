#!/usr/bin/env python3
"""Assert the Resonance Chamber draws cut out on this 1.21.x band, read from the BUILT jars.

Up to 1.21.11 a block draws in the solid layer unless declared otherwise, which paints the stand's
transparent pixels opaque (GitHub issue #1, grey panels). Nothing logs it. Two halves, one per loader:
  NeoForge  every resonance_chamber*.json block model carries "render_type": "minecraft:cutout"
  Fabric    a client class calls BlockRenderLayerMap.putBlock for the chamber (Fabric ignores the key)

Run: python tools/check_chamber_layer.py --mc <band>
"""
import json, os, re, sys, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "shared", "tools"))
from band import jar_path, LOADERS  # noqa: E402

NS = "ore_detector_reborn"
MODEL = re.compile(r"assets/%s/models/block/resonance_chamber[^/]*\.json$" % NS)
problems = []

for loader in LOADERS:
    path = jar_path(loader, NS)
    if not os.path.isfile(path):
        problems.append("%s: no jar at %s" % (loader, path))
        continue
    jar = zipfile.ZipFile(path)
    models = [n for n in jar.namelist() if MODEL.match(n)]
    if len(models) < 7:
        problems.append("%s: expected the 7 chamber models, found %d" % (loader, len(models)))
    if loader == "neoforge":
        for name in models:
            if json.loads(jar.read(name)).get("render_type") != "minecraft:cutout":
                problems.append("neoforge: %s has no cutout render_type" % name)
    if loader == "fabric":
        callers = [n for n in jar.namelist() if n.endswith(".class") and b"BlockRenderLayerMap" in jar.read(n)
                   and b"RESONANCE_CHAMBER" in jar.read(n)]
        if not callers:
            problems.append("fabric: no class puts RESONANCE_CHAMBER into BlockRenderLayerMap")

# The occlusion shape: a full-cube default makes culling mods (More Culling) hide the ground under the
# chamber. The chamber block or its per-band base must declare getOcclusionShape (method_9571 on Fabric).
OCCLUSION = (b"getOcclusionShape", b"method_9571")
for loader in LOADERS:
    path = jar_path(loader, NS)
    if not os.path.isfile(path):
        continue
    jar = zipfile.ZipFile(path)
    owners = ["com/chillpavz/oredetectorreborn/block/%s.class" % c for c in ("ResonanceChamberBlock", "NonOccludingEntityBlock")]
    if not any(n in jar.namelist() and any(m in jar.read(n) for m in OCCLUSION) for n in owners):
        problems.append("%s: the chamber does not declare its occlusion shape" % loader)

for p in problems:
    print("  FAIL: " + p)
print("chamber render layer and occlusion: " + ("FAILED" if problems else "cutout and empty occlusion on every loader"))
sys.exit(1 if problems else 0)
