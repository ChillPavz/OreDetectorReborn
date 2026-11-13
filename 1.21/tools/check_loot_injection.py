#!/usr/bin/env python3
"""Assert every loader's loot injection describes the same thing.

The loot itself lives in one JSON per injection under
common/src/main/resources/data/<ns>/loot_table/inject/. Fabric reaches those tables through the
Java map in LootInjections, NeoForge through a neoforge:add_table modifier per JSON file.
Nothing in the build makes them agree, and a mismatch is silent: the loot simply never appears on
one loader. This checks they match and that every table they name exists.

Run: python tools/check_loot_injection.py
"""
import io, json, os, re, sys

from odr_build import NS, LOADERS

JAVA = "common/src/main/java/com/chillpavz/oredetectorreborn/loot/LootInjections.java"
TABLE_DIR = "common/src/main/resources/data/%s/loot_table" % NS

# loader -> (modifier type, loot_table_id condition)
MODIFIERS = {
    "neoforge": ("neoforge:add_table", "neoforge:loot_table_id"),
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
