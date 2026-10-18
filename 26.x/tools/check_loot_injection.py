#!/usr/bin/env python3
"""Assert the Fabric and NeoForge loot injections describe the same thing, in both data formats.

The loot itself lives in one JSON per injection under data/<ns>/loot_table/inject/. Fabric reaches
those tables through the Java map in LootInjections, NeoForge through a neoforge:add_table modifier
per JSON file. Nothing in the build makes the two agree, and a mismatch is silent on both loaders:
the loot simply never appears on one of them. This checks they match, and that every table they
name exists.

One jar serves 26.1 to 26.3, and 26.3 reshaped loot JSON. So every table and modifier exists twice:
the base copy in the pre-26.3 shape (26.1 and 26.2 read it), and a twin in the mc26.3 pack overlay
in the 26.3 shape, which replaces it there. Each layer is checked against its own format, and every
file must have its twin: a base file with no overlay copy is read on 26.3 in the old shape, where
its keys are dropped without a log line.

Run: python tools/check_loot_injection.py
"""
import io, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "shared", "tools"))
import band  # noqa: E402,F401  (src/main paths follow files into shared/)

NS = "ore_detector_reborn"
JAVA = "common/src/main/java/com/chillpavz/oredetectorreborn/loot/LootInjections.java"
LAYERS = {"base": "", "mc26.3": "mc26.3/"}

fail = []


def glm_dir(layer):
    return "neoforge/src/main/resources/%sdata/%s/loot_modifiers" % (LAYERS[layer], NS)


def table_dir(layer):
    return "common/src/main/resources/%sdata/%s/loot_table" % (LAYERS[layer], NS)


def json_files(root):
    out = set()
    for base, _, files in os.walk(root):
        for f in files:
            if f.endswith(".json"):
                out.add(os.path.relpath(os.path.join(base, f), root).replace(os.sep, "/"))
    return out


# --- Fabric side: parse the add(...) calls out of the shared map ---------------------------
src = io.open(JAVA, encoding="utf-8").read()
src = re.sub(r"//.*", "", src)                      # ignore commented-out entries
java_pairs = {
    (m.group(1) + ":" + m.group(2), NS + ":" + m.group(3))
    for m in re.finditer(r'add\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)', src)
}
if not java_pairs:
    fail.append("parsed zero injections out of %s - has the add() signature changed?" % JAVA)


# --- NeoForge side: parse the global loot modifiers, per layer ------------------------------
def neo_pairs_of(layer):
    pairs = set()
    root = glm_dir(layer)
    if not os.path.isdir(root):
        fail.append("no loot_modifiers directory at %s" % root)
        return pairs
    for f in sorted(os.listdir(root)):
        if not f.endswith(".json"):
            continue
        where = "%s %s" % (layer, f)
        d = json.load(io.open(os.path.join(root, f), encoding="utf-8"))
        if d.get("type") != "neoforge:add_table":
            fail.append("%s: type is %r, expected 'neoforge:add_table'" % (where, d.get("type")))
            continue
        if layer == "mc26.3":
            # 26.3 reads ONE "condition" dispatched on "type". The 26.2 "conditions" list is not an
            # error there, it is ignored, and an add_table with no condition injects into EVERY table.
            if "conditions" in d:
                fail.append("%s: uses the pre-26.3 'conditions' list, which 26.3 ignores" % where)
                continue
            cond = d.get("condition") or {}
            kind = cond.get("type")
        else:
            # 26.1 and 26.2 read a "conditions" list, each entry dispatched on "condition".
            if "condition" in d or not isinstance(d.get("conditions"), list) or len(d["conditions"]) != 1:
                fail.append("%s: expected the pre-26.3 'conditions' list of one" % where)
                continue
            cond = d["conditions"][0]
            kind = cond.get("condition")
        if kind != "neoforge:loot_table_id":
            fail.append("%s: expected one neoforge:loot_table_id condition, found %r" % (where, cond))
            continue
        pairs.add((cond["loot_table_id"], d["table"]))
    return pairs


neo = {layer: neo_pairs_of(layer) for layer in LAYERS}


# --- each layer's tables in its own format ---------------------------------------------------
# 26.3: "conditions"/"functions" (and "condition"/"function" as the dispatch key) became
# "condition"/"modifier" dispatched on "type". Either shape is dropped without a log line by the
# version that does not read it, which turns a 25% drop into a certain one.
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


def new_keys(node, where):
    if isinstance(node, dict):
        if "modifier" in node:
            fail.append("%s: 26.3 loot key 'modifier', ignored before 26.3" % where)
        if isinstance(node.get("condition"), dict):
            fail.append("%s: 26.3 'condition' object, ignored before 26.3" % where)
        for v in node.values():
            new_keys(v, where)
    elif isinstance(node, list):
        for v in node:
            new_keys(v, where)


for layer, check in (("base", new_keys), ("mc26.3", old_keys)):
    for rel in sorted(json_files(table_dir(layer))):
        p = os.path.join(table_dir(layer), rel)
        check(json.load(io.open(p, encoding="utf-8")), "%s %s" % (layer, rel))

# --- every file has its twin in the other layer -----------------------------------------------
for what, of in (("loot table", table_dir), ("loot modifier", glm_dir)):
    base, over = json_files(of("base")), json_files(of("mc26.3"))
    for rel in sorted(base - over):
        fail.append("%s %s has no mc26.3 twin, so 26.3 reads it in the old shape" % (what, rel))
    for rel in sorted(over - base):
        fail.append("%s %s exists only in mc26.3, so 26.1 and 26.2 have none" % (what, rel))

# --- compare -------------------------------------------------------------------------------
for layer, neo_pairs in neo.items():
    for pair in sorted(java_pairs - neo_pairs):
        fail.append("%s: injected on Fabric but NOT on NeoForge: %s -> %s" % ((layer,) + pair))
    for pair in sorted(neo_pairs - java_pairs):
        fail.append("%s: injected on NeoForge but NOT on Fabric: %s -> %s" % ((layer,) + pair))

# --- every table named must actually exist, in both layers ---------------------------------
for layer in LAYERS:
    for _, ours in sorted(java_pairs | neo[layer]):
        ns, path = ours.split(":", 1)
        if ns != NS:
            continue
        p = os.path.join(table_dir(layer), path + ".json")
        if not os.path.isfile(p):
            fail.append("%s: names a loot table that does not exist: %s (expected %s)" % (layer, ours, p))

print("Fabric injections:   %d" % len(java_pairs))
for layer, neo_pairs in neo.items():
    print("NeoForge injections, %s: %d" % (layer, len(neo_pairs)))
for pair in sorted(java_pairs & neo["base"] & neo["mc26.3"]):
    print("  both loaders: %s -> %s" % pair)
if fail:
    print("\nFAILED:")
    for f in fail:
        print("  " + f)
    sys.exit(1)
print("\nloot injection is consistent across both loaders and both data formats")
