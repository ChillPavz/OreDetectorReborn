"""Which Minecraft band the tools are looking at, and that band's properties.

Every toolchain folder (1.21/, 26.x/) builds several bands from versions/<band>.properties, picked
with -Pmc. The tools pick the same way: `--mc <band>` on the command line, else ODR_MC, else the
band a tool's own folder is named after (tools/1.21.1/...), else the folder's `mc=` default. The
band's file is read OVER gradle.properties, exactly as settings.gradle does for the build.

Run the tools from the toolchain folder (`python tools/1.21.1/check_stage1.py` from 1.21/).
"""
import builtins
import functools
import io
import os
import sys

ROOT = os.path.abspath(os.getcwd())
if not os.path.isfile(os.path.join(ROOT, "settings.gradle")):
    sys.exit(f"run the tools from a toolchain folder (1.21, 26.x), not {ROOT}")
SHARED = os.path.join(os.path.dirname(ROOT), "shared")
VERSIONS = os.path.join(ROOT, "versions")


def _read(path):
    out = {}
    with io.open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def known():
    if not os.path.isdir(VERSIONS):
        return []
    return sorted(f[:-len(".properties")] for f in os.listdir(VERSIONS) if f.endswith(".properties"))


def _take_mc():
    if "--mc" in sys.argv:
        i = sys.argv.index("--mc")
        if i + 1 >= len(sys.argv):
            sys.exit("--mc needs a band")
        value = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        os.environ["ODR_MC"] = value
        return value
    if os.environ.get("ODR_MC"):
        return os.environ["ODR_MC"]
    script_dir = os.path.basename(os.path.dirname(os.path.abspath(sys.argv[0]))) if sys.argv and sys.argv[0] else ""
    if script_dir in known():
        return script_dir
    return _read(os.path.join(ROOT, "gradle.properties")).get("mc")


MC = _take_mc()


@functools.lru_cache(maxsize=None)
def _props():
    out = _read(os.path.join(ROOT, "gradle.properties"))
    if known():
        if MC not in known():
            sys.exit(f"this folder builds several bands; pass --mc with one of {', '.join(known())}")
        out.update(_read(os.path.join(VERSIONS, MC + ".properties")))
    return out


def props():
    return dict(_props())


def prop(name):
    return _props()[name]


VER = prop("version")
MINECRAFT = prop("minecraft_version")
# The jar's Minecraft label: jar_label (26.x, one jar for several versions), else minecraft_version.
LABEL = _props().get("jar_label", MINECRAFT)
LOADERS = [l.strip() for l in _props().get("loaders", "fabric,neoforge").split(",") if l.strip()]


def jar_path(loader, ns):
    return "%s/build/libs/%s-%s-%s-%s.jar" % (loader, ns, loader, LABEL, VER)


def band_name():
    """This band's name as shared/eras folders spell it: version_band (26.x), else minecraft_version."""
    p = _props()
    return p.get("version_band") or p.get("minecraft_version")


# ---------------------------------------------------------------- the layered source tree
# A file the tools name as <module>/src/main/<rest> may live in one of this band's era folders,
# <module>/src/<era>/<rest> (an era names the bands it serves, joined by '+'), or in the repository's
# shared/ layers. Every tool was written against src/main, so instead of rewriting each path,
# opening or testing a src/main path that does not exist resolves it to the first layer that holds
# it. A path that exists nowhere is left as it is, so the miss is reported under the tool's name.
_SEP = os.sep + "src" + os.sep + "main" + os.sep


def _dirs(parent):
    if not _real_isdir(parent):
        return []
    return sorted(os.path.join(parent, d) for d in _real_listdir(parent) if _real_isdir(os.path.join(parent, d)))


def _names(d):
    return os.path.basename(d).split("+")


def shared_layers(module):
    """The shared folders this module takes in this band, as shared-sources.gradle adds them."""
    this = band_name()
    out = []
    if module != "common":
        out += [d for d in _dirs(os.path.join(SHARED, "loaders")) if module in _names(d)]
    for era in _dirs(os.path.join(SHARED, "eras")):
        if this in _names(era):
            out += [d for d in _dirs(era) if module in _names(d)]
    if module == "common":
        out.append(SHARED)
    return out


def layers(module_main):
    """Every folder a module's src/main is spread over in this band."""
    src = os.path.dirname(module_main)
    module = os.path.basename(os.path.dirname(src))
    eras = [d for d in _dirs(src) if os.path.basename(d) != "main" and MC in _names(d)]
    return [module_main] + eras + shared_layers(module)


_real_exists = os.path.exists
_real_isfile = os.path.isfile
_real_isdir = os.path.isdir
_real_listdir = os.listdir
_real_open = builtins.open
_real_io_open = io.open


def resolve(path):
    if not isinstance(path, (str, os.PathLike)):
        return path
    text = os.path.normpath(os.path.abspath(os.fspath(path)))
    if _SEP not in text or _real_exists(text):
        return path
    module_main, rest = text.split(_SEP, 1)
    module_main += os.sep + "src" + os.sep + "main"
    for layer in layers(module_main)[1:]:
        candidate = os.path.join(layer, rest)
        if _real_exists(candidate):
            return candidate
    return path


def _counterparts(path):
    """Every existing folder that holds this src/main folder's files in this band, src/main first."""
    text = os.path.normpath(os.path.abspath(os.fspath(path)))
    if _SEP not in text + os.sep:
        return [text] if _real_isdir(text) else []
    module_main, rest = (text + os.sep).split(_SEP, 1)
    module_main += os.sep + "src" + os.sep + "main"
    return [d for d in (os.path.normpath(os.path.join(l, rest)) for l in layers(module_main)) if _real_isdir(d)]


def listdir(path="."):
    """A src/main folder lists every layer's entries, as the build merges them."""
    parts = _counterparts(path)
    if not parts:
        return _real_listdir(path)
    out = []
    for d in parts:
        out += [n for n in _real_listdir(d) if n not in out]
    return out


def walk(top, topdown=True, onerror=None, followlinks=False):
    names = listdir(top)
    dirs = [n for n in names if os.path.isdir(os.path.join(top, n))]
    files = [n for n in names if n not in dirs]
    if topdown:
        yield top, dirs, files
    for d in dirs:
        yield from walk(os.path.join(top, d), topdown, onerror, followlinks)
    if not topdown:
        yield top, dirs, files


def _install():
    os.path.exists = lambda p: _real_exists(resolve(p))
    os.path.isfile = lambda p: _real_isfile(resolve(p))
    os.path.isdir = lambda p: bool(_counterparts(p)) if isinstance(p, (str, os.PathLike)) else _real_isdir(p)
    os.listdir = listdir
    os.walk = walk
    builtins.open = lambda p, *a, **k: _real_open(resolve(p), *a, **k)
    io.open = lambda p, *a, **k: _real_io_open(resolve(p), *a, **k)


_install()
