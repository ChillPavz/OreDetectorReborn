"""What this band builds, read from the build files so no audit hardcodes a jar name.

A version or loader added to the build used to break every jar path in the audits, which reads as
the jars being missing rather than as a stale constant. Run the audits from the toolchain folder.
The band (and the layered source tree) comes from shared/tools/band.py.
"""
import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "shared", "tools"))
import band  # noqa: E402  (installs the src/main -> era/shared redirect)

NS = "ore_detector_reborn"
VER = band.VER
MC = band.MINECRAFT
LOADERS = band.LOADERS


def jar_path(loader):
    return band.jar_path(loader, NS)


def jar(loader):
    return zipfile.ZipFile(jar_path(loader))
