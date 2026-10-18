#!/usr/bin/env python3
"""Assert the Fabric and NeoForge loot injections describe the same thing.

The loot itself lives in one JSON per injection under
common/src/main/resources/data/<ns>/loot_table/inject/. Fabric reaches those tables through the
Java map in LootInjections, NeoForge through a neoforge:add_table modifier per JSON file. Nothing
in the build makes the two agree, and a mismatch is silent on both loaders: the loot simply never
appears on one of them. This checks they match, and that every table they name exists.

Run: python tools/check_loot_injection.py
"""
import io, json, os, re, sys

NS = "ore_detector_reborn"
JAVA = "common/src/main/java/com/chillpavz/oredetectorreborn/loot/LootInjections.java"
GLM = "neoforge/src/main/resources/data/%s/loot_modifiers" % NS
TABLE_DIR = "common/src/main/resources/data/%s/loot_table" % NS

fail = []

# --- Fabric side: parse the add(...) calls out of the shared map ---------------------------
src = io.open(JAVA, encoding="utf-8").read()
src = re.sub(r"//.*", "", src)                      # ignore commented-out entries
java_pairs = {
    (m.group(1) + ":" + m.group(2), NS + ":" + m.group(3))
    for m in re.finditer(r'add\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)', src)
}
if not java_pairs:
    fail.append("parsed zero injections out of %s - has the add() signature changed?" % JAVA)

# --- NeoForge side: parse the global loot modifiers ----------------------------------------
neo_pairs = set()
if not os.path.isdir(GLM):
    fail.append("no loot_modifiers directory at %s" % GLM)
else:
    for f in sorted(os.listdir(GLM)):
        if not f.endswith(".json"):
            continue
        d = json.load(io.open(os.path.join(GLM, f), encoding="utf-8"))
        if d.get("type") != "neoforge:add_table":
            fail.append("%s: type is %r, expected 'neoforge:add_table'" % (f, d.get("type")))
            continue
        # 26.3 reads ONE "condition" dispatched on "type". The 26.2 "conditions" list is not an
        # error there, it is ignored, and an add_table with no condition injects into EVERY table.
        if "conditions" in d:
            fail.append("%s: uses the pre-26.3 'conditions' list, which 26.3 ignores" % f)
            continue
        cond = d.get("condition") or {}
        if cond.get("type") != "neoforge:loot_table_id":
            fail.append("%s: expected one neoforge:loot_table_id condition, found %r" % (f, cond))
            continue
        neo_pairs.add((cond["loot_table_id"], d["table"]))

# --- no pre-26.3 loot keys anywhere in our own tables -------------------------------------------
# "conditions"/"functions" (and "condition"/"function" as the dispatch key) became
# "condition"/"modifier" dispatched on "type". The old keys are dropped without a log line, which
# turns a 25% drop into a certain one.
def old_keys(node, where):
    if isinstance(node, dict):
        for k in ("conditions", "functions", "function"):
            if k in node:
                fail.append("%s: pre-26.3 loot key %r, ignored at 26.3" % (where, k))
        if isinstance(node.get("condition"), str):
            fail.append("%s: pre-26.3 'condition' dispatch key, 26.3 dispatches on 'type'" % where)
        for v in node.values():
            old_keys(v, where)
    elif isinstance(node, list):
        for v in node:
            old_keys(v, where)
for root, _, files in os.walk(TABLE_DIR):
    for f in sorted(files):
        if f.endswith(".json"):
            p = os.path.join(root, f)
            old_keys(json.load(io.open(p, encoding="utf-8")), p)

# --- compare -------------------------------------------------------------------------------
for pair in sorted(java_pairs - neo_pairs):
    fail.append("injected on Fabric but NOT on NeoForge: %s -> %s" % pair)
for pair in sorted(neo_pairs - java_pairs):
    fail.append("injected on NeoForge but NOT on Fabric: %s -> %s" % pair)

# --- every table named must actually exist -------------------------------------------------
for _, ours in sorted(java_pairs | neo_pairs):
    ns, path = ours.split(":", 1)
    if ns != NS:
        continue
    p = os.path.join(TABLE_DIR, path + ".json")
    if not os.path.isfile(p):
        fail.append("names a loot table that does not exist: %s (expected %s)" % (ours, p))

print("Fabric injections:   %d" % len(java_pairs))
print("NeoForge injections: %d" % len(neo_pairs))
for pair in sorted(java_pairs & neo_pairs):
    print("  both loaders: %s -> %s" % pair)
if fail:
    print("\nFAILED:")
    for f in fail:
        print("  " + f)
    sys.exit(1)
print("\nloot injection is consistent across both loaders")
