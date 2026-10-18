#!/usr/bin/env python3
"""Audit the component-driven dust item in the BUILT JARS.

Everything here fails silently in game. 1.21.1 has no item model definitions, so the per-ore
texture is chosen by an item model predicate (client/OreModelIndex) and one override per ore in
models/item/crushed_ore.json and attunement_liquid.json. An override whose threshold does not match
the ore's index in OreModelIndex.ORDER shows ANOTHER ore's texture (the last override met wins); a
predicate id that is not the one Java registers matches nothing, so every dust shows the fallback;
a missing model or texture is a purple cube; a missing lang key shows the raw translation string.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import zipfile, json, io, re, sys

from odr_build import NS, LOADERS, jar
ok = True
def bad(m):
    global ok; ok = False; print("  FAIL: " + m)

# what Java actually registers / grinds
comp_src = io.open("common/src/main/java/com/chillpavz/oredetectorreborn/registry/ModDataComponents.java",
                   encoding="utf-8").read()
registered = set(re.findall(r'register\("([^"]+)"', comp_src))
grind_src = io.open("common/src/main/java/com/chillpavz/oredetectorreborn/item/OreGrinding.java",
                    encoding="utf-8").read()
grind_src = re.sub(r"//.*", "", grind_src)
grindable = [m.group(1) for m in re.finditer(r'add\("([^"]+)"\s*,\s*Items\.(\w+)\s*,\s*(\d+)\s*,\s*(\d+)\)', grind_src)]
tiers = {m.group(1): (m.group(2), int(m.group(3)), int(m.group(4)))
         for m in re.finditer(r'add\("([^"]+)"\s*,\s*Items\.(\w+)\s*,\s*(\d+)\s*,\s*(\d+)\)', grind_src)}
print("registered components: %s" % sorted(registered))

index_src = io.open("common/src/main/java/com/chillpavz/oredetectorreborn/client/OreModelIndex.java",
                    encoding="utf-8").read()
ORDER = re.findall(r'"([a-z_]+)"', index_src[index_src.index("ORDER = List.of("):
                                             index_src.index(");", index_src.index("ORDER = List.of("))])
PROPERTY = NS + ":" + re.search(r'fromNamespaceAndPath\(Constants.MOD_ID, "([a-z_]+)"\)', index_src).group(1)
if "1.0F / 64.0F" not in index_src:
    bad("OreModelIndex.STEP is not 1/64, which the override thresholds assume")
print("ore index: %d ores, predicate %s" % (len(ORDER), PROPERTY))
print("grindable materials: %d" % len(grindable))
for ore, (item, yld, dmg) in tiers.items():
    print("  %-10s <- %-16s yield %d, shears -%d" % (ore, item, yld, dmg))
if "redstone" in tiers:
    bad("redstone should NOT be grindable; vanilla redstone dust feeds the chamber directly")

for loader in LOADERS:
    print("\n=== %s ===" % loader)
    z = jar(loader)
    files = {n for n in z.namelist() if not n.endswith("/")}
    lang = json.loads(z.read("assets/%s/lang/en_us.json" % NS).decode("utf-8"))

    def overrides_of(item):
        """{ore: model id} from an item model's overrides, checked against the index table."""
        model = json.loads(z.read("assets/%s/models/item/%s.json" % (NS, item)).decode("utf-8"))
        found = {}
        for o in model.get("overrides", []):
            pred = o.get("predicate", {})
            if list(pred) != [PROPERTY]:
                bad("%s override keys on %s, not the registered predicate %s" % (item, list(pred), PROPERTY))
                continue
            index = round(pred[PROPERTY] * 64) - 1
            if abs((index + 1) / 64.0 - pred[PROPERTY]) > 1e-9 or not 0 <= index < len(ORDER):
                bad("%s override threshold %r is not a step of the ore index" % (item, pred[PROPERTY]))
                continue
            found[ORDER[index]] = o["model"]
        missing = [ore for ore in ORDER if ore not in found]
        if missing:
            # The last override met wins, so a gap shows the ore BELOW it instead of the fallback.
            bad("%s has no override for %s, so it would show a neighbour's texture" % (item, missing))
        for tex in model.get("textures", {}).values():
            tns, _, tpath = tex.partition(":")
            if tns == NS and "assets/%s/textures/%s.png" % (NS, tpath) not in files:
                bad("%s base model names a missing texture %s" % (item, tex))
        return found

    def resolves(model_id):
        mns, _, mpath = model_id.partition(":")
        if mns != NS:
            return True
        path = "assets/%s/models/%s.json" % (NS, mpath)
        if path not in files:
            return False
        m = json.loads(z.read(path).decode("utf-8"))
        return all("assets/%s/textures/%s.png" % (NS, t.partition(":")[2]) in files
                   for t in m.get("textures", {}).values() if t.startswith(NS + ":"))

    cases = overrides_of("crushed_ore")
    for ore, mid in sorted(cases.items()):
        if not resolves(mid):
            bad("crushed ore override for %r names a missing model or texture: %s" % (ore, mid))
    liquid = overrides_of("attunement_liquid")
    for ore, mid in sorted(liquid.items()):
        if not resolves(mid):
            bad("attunement liquid override for %r names a missing model or texture: %s" % (ore, mid))
    print("  every override matches the ore index and resolves to a model and texture: OK")

    # every grindable ore must have its OWN dust texture (not the fallback) and a name
    for ore in grindable:
        if ore not in ORDER:
            bad("grindable '%s' is not in OreModelIndex.ORDER, so its dust shows the fallback" % ore)
        elif cases.get(ore, "").endswith("/iron_dust") and ore != "iron":
            bad("grindable '%s' falls back to the iron dust texture" % ore)
        k = "item.%s.crushed_ore.%s" % (NS, ore)
        if k not in lang:
            bad("grindable '%s' has no lang key (%s)" % (ore, k))
    if "item.%s.crushed_ore" % NS not in lang:
        bad("no base lang key for a component-less crushed_ore stack")
    print("  every grindable ore has its own texture and a name: OK")

    for c in ("com/chillpavz/oredetectorreborn/registry/ModDataComponents.class",
              "com/chillpavz/oredetectorreborn/item/CrushedOreItem.class",
              "com/chillpavz/oredetectorreborn/item/OreGrindingInteraction.class"):
        if c not in files:
            bad("missing class: %s" % c)


# --- creative tab must expand crushed ore into one stack per ore ---------------------------
# A bare crushed_ore stack carries no ore, so it renders as the fallback and is useless. Both
# loader must go through ModItems.creativeStacks, and nothing in the build enforces that.
_strip = lambda t: re.sub(r'//.*', '', t)
items_src = io.open("common/src/main/java/com/chillpavz/oredetectorreborn/registry/ModItems.java",
                    encoding="utf-8").read()
if "creativeStacks(Item" not in _strip(items_src) or "item == CRUSHED_ORE" not in _strip(items_src):
    bad("ModItems.creativeStacks does not special-case CRUSHED_ORE")
for _loader, _path in (
        ("fabric", "fabric/src/main/java/com/chillpavz/oredetectorreborn/fabric/OreDetectorFabric.java"),
        ("neoforge", "neoforge/src/main/java/com/chillpavz/oredetectorreborn/neoforge/OreDetectorNeoForge.java"),
        ("forge", "forge/src/main/java/com/chillpavz/oredetectorreborn/forge/OreDetectorForge.java")):
    if "ModItems.creativeStacks(" not in _strip(io.open(_path, encoding="utf-8").read()):
        bad("%s builds its creative tab without ModItems.creativeStacks, so only a bare "
            "crushed ore would appear in it" % _loader)
    else:
        print("  %s expands crushed ore in the creative tab: OK" % _loader)

print("\n" + ("STAGE 2 AUDIT PASSED" if ok else "STAGE 2 AUDIT FAILED"))
sys.exit(0 if ok else 1)
