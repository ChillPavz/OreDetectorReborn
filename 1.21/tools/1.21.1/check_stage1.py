#!/usr/bin/env python3
"""Audit the BUILT JARS for Stage 1, rather than the source tree.

Every failure this looks for is silent in game: a missing model or lang key renders as a purple
cube or a raw translation key, a 1.21.2+ string ingredient makes a recipe uncraftable at 1.21.1
with only a log line, and a loot modifier in the wrong jar simply never fires.

1.21.1 has no item model definitions (assets/<ns>/items/ arrives at 1.21.4): an item is drawn by
models/item/<id>.json, and an items/ folder here would be dead data copied from a newer branch.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import zipfile, json, io, re, sys

from odr_build import NS, LOADERS, jar
ok = True
def bad(m):
    global ok; ok = False; print("  FAIL: " + m)

src = io.open("common/src/main/java/com/chillpavz/oredetectorreborn/registry/ModItems.java",
              encoding="utf-8").read()
mats = re.findall(r'material\("([^"]+)"\)', src)
ids = mats + re.findall(r'create\("([^"]+)"', src)
print("items registered via ITEMS: %d (%d new materials: %s)" % (len(ids), len(mats), ", ".join(mats)))

for loader in LOADERS:
    print("\n=== %s ===" % loader)
    z = jar(loader)
    names = set(z.namelist())
    files = {n for n in names if not n.endswith("/")}      # skip zip directory entries
    lang = json.loads(z.read("assets/%s/lang/en_us.json" % NS).decode("utf-8"))

    if any(n.startswith("assets/%s/items/" % NS) for n in files):
        bad("the jar carries assets/%s/items/, which 1.21.1 never reads" % NS)
    for i in ids:
        model_path = "assets/%s/models/item/%s.json" % (NS, i)
        if model_path not in files:
            bad("item model missing for '%s'" % i)
        else:
            # Every texture the model names must be in the jar, or the item is purple and black.
            model = json.loads(z.read(model_path).decode("utf-8"))
            for tex in model.get("textures", {}).values():
                ns, _, path = tex.partition(":")
                if ns == NS and "assets/%s/textures/%s.png" % (NS, path) not in files:
                    bad("'%s' names a missing texture %s" % (i, tex))
        if "item.%s.%s" % (NS, i) not in lang: bad("lang key missing for '%s'" % i)
    print("  all %d items have a model, its textures and a name: OK" % len(ids))

    for t in ("trial_chambers_supply", "trial_chambers_pot", "trial_chambers_reward"):
        p = "data/%s/loot_table/inject/%s.json" % (NS, t)
        if p not in files:
            bad("injection loot table missing: %s" % t); continue
        for pool in json.loads(z.read(p).decode("utf-8"))["pools"]:
            for e in pool["entries"]:
                if e["type"] == "minecraft:item" and not e["name"].startswith(NS + ":"):
                    bad("%s drops a non-mod item: %s" % (t, e["name"]))
    print("  3 injection loot tables present and drop only mod items: OK")

    for rp in sorted(p for p in files if "/recipe/" in p and p.endswith(".json")):
        d = json.loads(z.read(rp).decode("utf-8"))
        # 1.21.1 reads only the object form: {"item": ..} or {"tag": ..}, or a list of those.
        ings = list(d.get("ingredients", [])) + list(d.get("key", {}).values())
        if "ingredient" in d:
            ings.append(d["ingredient"])
        for ing in ings:
            for one in (ing if isinstance(ing, list) else [ing]):
                if not isinstance(one, dict):
                    bad("%s uses the 1.21.2+ string ingredient form: %r" % (rp, one))
        if "item" in d.get("result", {}):
            bad("%s result uses 'item', should be 'id'" % rp)
    wc = "data/minecraft/recipe/wind_charge.json"
    if wc not in files:
        bad("wind charge override missing")
    elif {"item": "%s:breeze_powder" % NS} not in json.loads(z.read(wc).decode("utf-8"))["ingredients"]:
        bad("wind charge override does not consume breeze powder")
    else:
        print("  recipes use the 1.21.1 object ingredient form; wind_charge override present: OK")

    # A Forge jar with no pack.mcmeta is a mod loading WARNING, and on the client any warning makes
    # Forge shut the game event bus down, for every mod. Every jar ships one.
    if "pack.mcmeta" not in files:
        bad("pack.mcmeta missing from the %s jar" % loader)
    glms = sorted(p for p in files if "/loot_modifiers/" in p and p.endswith(".json")
                  and not p.endswith("/global_loot_modifiers.json"))
    if loader in ("neoforge", "forge"):
        kind = "neoforge:add_table" if loader == "neoforge" else NS + ":add_table"
        if len(glms) != 3: bad("expected 3 loot modifiers, found %d: %s" % (len(glms), glms))
        else: print("  3 global loot modifiers present: OK")
        for g in glms:
            d = json.loads(z.read(g).decode("utf-8"))
            if d.get("type") != kind: bad("%s: modifier type %r, expected %r" % (g, d.get("type"), kind))
        if loader == "forge":
            gl = "data/forge/loot_modifiers/global_loot_modifiers.json"
            listed = set(json.loads(z.read(gl).decode("utf-8"))["entries"]) if gl in files else set()
            want = {"%s:%s" % (NS, g.rsplit("/", 1)[1][:-5]) for g in glms}
            if listed != want:
                bad("forge global_loot_modifiers.json lists %s, the jar has %s" % (sorted(listed), sorted(want)))
            else:
                print("  forge global_loot_modifiers.json names exactly the 3 modifiers: OK")
            if "com/chillpavz/oredetectorreborn/forge/loot/AddTableModifier.class" not in files:
                bad("Forge AddTableModifier class missing")
    else:
        if glms: bad("NeoForge loot modifiers leaked into the fabric jar: %s" % glms)
        else: print("  no NeoForge loot modifiers in the fabric jar: OK")
        c = "com/chillpavz/oredetectorreborn/fabric/loot/BreezeLootInjection.class"
        if c not in files: bad("Fabric injection class missing")
        else: print("  BreezeLootInjection class present: OK")

    if "com/chillpavz/oredetectorreborn/loot/LootInjections.class" not in files:
        bad("shared LootInjections class missing")

print("\n" + ("STAGE 1 AUDIT PASSED" if ok else "STAGE 1 AUDIT FAILED"))
sys.exit(0 if ok else 1)
