#!/usr/bin/env python3
"""Assert the Resonance Chamber declares an empty occlusion shape, read from the BUILT jars.

Without it the occlusion shape defaults to the outline, a full cube, and culling mods that build
per-face shapes from it (More Culling) hide the top face of the block under the chamber: the ground
goes see-through. The source has the override; this proves the jar does.

Run: python tools/check_chamber_occlusion.py [--mc <band>]
"""
import os, sys, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "shared", "tools"))
from band import jar_path, LOADERS  # noqa: E402

NS = "ore_detector_reborn"
CLASS = "com/chillpavz/oredetectorreborn/block/ResonanceChamberBlock.class"
problems = []
for loader in LOADERS:
    path = jar_path(loader, NS)
    if not os.path.isfile(path):
        problems.append("%s: no jar at %s" % (loader, path))
        continue
    jar = zipfile.ZipFile(path)
    if CLASS not in jar.namelist() or b"getOcclusionShape" not in jar.read(CLASS):
        problems.append("%s: ResonanceChamberBlock does not declare getOcclusionShape" % loader)
for p in problems:
    print("  FAIL: " + p)
print("chamber occlusion: " + ("FAILED" if problems else "empty on every loader"))
sys.exit(1 if problems else 0)
