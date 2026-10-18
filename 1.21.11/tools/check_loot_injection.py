#!/usr/bin/env python3
"""Assert every loader's loot injection describes the same thing.

The loot itself lives in one JSON per injection under
common/src/main/resources/data/<ns>/loot_table/inject/. Fabric reaches those tables through the
Java map in LootInjections, NeoForge through a neoforge:add_table modifier per JSON file, and Forge
(which has no add_table of its own) through the mod's own ore_detector_reborn:add_table, listed in
data/forge/loot_modifiers/global_loot_modifiers.json. Nothing in the build makes them agree, and a
mismatch is silent on every loader: the loot simply never appears on one of them. On Forge a
modifier file that the global list does not name is never loaded at all. This checks they match,
that every table they name exists, and that the Forge modifier type is the one the mod registers.

Run: python tools/check_loot_injection.py
"""
import io, json, os, re, sys

from odr_build import NS, LOADERS

JAVA = "common/src/main/java/com/chillpavz/oredetectorreborn/loot/LootInjections.java"
TABLE_DIR = "common/src/main/resources/data/%s/loot_table" % NS
FORGE_MAIN = "forge/src/main/java/com/chillpavz/oredetectorreborn/forge/OreDetectorForge.java"
FORGE_MODIFIER = "forge/src/main/java/com/chillpavz/oredetectorreborn/forge/loot/AddTableModifier.java"

# loader -> (modifier type, loot_table_id condition)
MODIFIERS = {
    "neoforge": ("neoforge:add_table", "neoforge:loot_table_id"),
    "forge": (NS + ":add_table", "forge:loot_table_id"),
}

fail = []

# --- Fabric side: parse the add(...) calls out of the shared map ---------------------------
src = io.open(JAVA, encoding="utf-8").read()
src = re.sub(r"//.*", "", src)                      # ignore commented-out entries
pairs = {"fabric": {
    (m.group(1) + ":" + m.group(2), NS + ":" + m.group(3))
    for m in re.finditer(r'add\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)', src)
}}
if not pairs["fabric"]:
    fail.append("parsed zero injections out of %s - has the add() signature changed?" % JAVA)


def read_modifiers(loader):
    """The (target, table) pairs a loader's global loot modifiers inject."""
    kind, condition = MODIFIERS[loader]
    glm = "%s/src/main/resources/data/%s/loot_modifiers" % (loader, NS)
    found = set()
    if not os.path.isdir(glm):
        fail.append("%s: no loot_modifiers directory at %s" % (loader, glm))
        return found, []
    files = sorted(f for f in os.listdir(glm) if f.endswith(".json"))
    for f in files:
        d = json.load(io.open(os.path.join(glm, f), encoding="utf-8"))
        if d.get("type") != kind:
            fail.append("%s/%s: type is %r, expected %r" % (loader, f, d.get("type"), kind))
            continue
        conds = [c for c in d.get("conditions", []) if c.get("condition") == condition]
        if len(conds) != 1:
            fail.append("%s/%s: expected exactly one %s condition, found %d"
                        % (loader, f, condition, len(conds)))
            continue
        found.add((conds[0]["loot_table_id"], d["table"]))
    return found, files


for loader in LOADERS:
    if loader == "fabric":
        continue
    if loader not in MODIFIERS:
        fail.append("no loot injection rule known for loader %r" % loader)
        continue
    pairs[loader], files = read_modifiers(loader)

    if loader == "forge":
        # Forge only loads the modifiers the global list names; an unlisted file is dead data.
        gl = "forge/src/main/resources/data/forge/loot_modifiers/global_loot_modifiers.json"
        listed = set(json.load(io.open(gl, encoding="utf-8")).get("entries", [])) \
            if os.path.isfile(gl) else set()
        if not listed:
            fail.append("forge: %s is missing or lists nothing" % gl)
        on_disk = {"%s:%s" % (NS, f[:-5]) for f in files}
        for m in sorted(on_disk - listed):
            fail.append("forge: modifier %s is not in global_loot_modifiers.json, so it never loads" % m)
        for m in sorted(listed - on_disk):
            fail.append("forge: global_loot_modifiers.json names %s, which has no file" % m)
        # The type the JSON names must be the serializer the mod registers, and the codec field
        # must be the one the JSON uses.
        main = io.open(FORGE_MAIN, encoding="utf-8").read()
        if not re.search(r'GLOBAL_LOOT_MODIFIER_SERIALIZERS[\s\S]{0,200}"add_table"', main):
            fail.append("forge: %s does not register the add_table serializer" % FORGE_MAIN)
        if 'fieldOf("table")' not in io.open(FORGE_MODIFIER, encoding="utf-8").read():
            fail.append("forge: AddTableModifier's codec does not read a 'table' field")

# --- compare every loader against Fabric ---------------------------------------------------
for loader in pairs:
    if loader == "fabric":
        continue
    for pair in sorted(pairs["fabric"] - pairs[loader]):
        fail.append("injected on fabric but NOT on %s: %s -> %s" % ((loader,) + pair))
    for pair in sorted(pairs[loader] - pairs["fabric"]):
        fail.append("injected on %s but NOT on fabric: %s -> %s" % ((loader,) + pair))

# --- every table named must actually exist -------------------------------------------------
for _, ours in sorted(set().union(*pairs.values())):
    ns, path = ours.split(":", 1)
    if ns != NS:
        continue
    p = os.path.join(TABLE_DIR, path + ".json")
    if not os.path.isfile(p):
        fail.append("names a loot table that does not exist: %s (expected %s)" % (ours, p))

for loader in pairs:
    print("%-9s injections: %d" % (loader, len(pairs[loader])))
for pair in sorted(set.intersection(*pairs.values())):
    print("  every loader: %s -> %s" % pair)
if fail:
    print("\nFAILED:")
    for f in fail:
        print("  " + f)
    sys.exit(1)
print("\nloot injection is consistent across %s" % ", ".join(pairs))
