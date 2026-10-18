"""The band the audits check: gradle.properties, with versions/<band>.properties over it.

The band is -Pmc's: ODR_MC in the environment, else the `mc=` default in gradle.properties (the
shipped 26.x build). Run every tool from the 26.x folder, as before.
"""
import io
import os


def _props(path):
    out = {}
    for line in io.open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            out[key.strip()] = value.strip()
    return out


PROPS = _props("gradle.properties")
BAND = os.environ.get("ODR_MC") or PROPS["mc"]
PROPS.update(_props(os.path.join("versions", BAND + ".properties")))

VER = PROPS["version"]
MC = PROPS["minecraft_version"]
LABEL = PROPS["jar_label"]


def jar_path(loader, ns):
    return "%s/build/libs/%s-%s-%s-%s.jar" % (loader, ns, loader, LABEL, VER)
