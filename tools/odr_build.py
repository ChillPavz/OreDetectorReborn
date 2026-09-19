"""What this branch builds, read from the build files so no audit hardcodes a jar name.

A version or loader added to the build used to break every jar path in the audits, which reads as
the jars being missing rather than as a stale constant. Run the audits from the project root.
"""
import io
import re
import zipfile

NS = "ore_detector_reborn"

_props = io.open("gradle.properties", encoding="utf-8").read()


def prop(name):
    return re.search(r"^%s=(.+)$" % re.escape(name), _props, re.M).group(1).strip()


VER = prop("version")
MC = prop("minecraft_version")
# Every loader module the build includes, in the order settings.gradle names them.
LOADERS = [m for m in re.findall(r"include\(\s*'([^']+)'\s*\)",
                                 io.open("settings.gradle", encoding="utf-8").read())
           if m != "common"]


def jar_path(loader):
    return "%s/build/libs/%s-%s-%s-%s.jar" % (loader, NS, loader, MC, VER)


def jar(loader):
    return zipfile.ZipFile(jar_path(loader))
