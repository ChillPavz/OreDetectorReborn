"""Copy the files the mod shares with the Java line, then run the mod tool.

Nothing under assets/ is edited by hand: the model, texture, sounds and texts live in the Java repo
(the `main` branch, checked out beside this folder) and are copied from there.

USAGE (from anywhere)
    py -3 tools/build.py              # copy, then build the .hmod and the local library
    py -3 tools/build.py run -- ...   # copy, then any other mod tool command
    py -3 tools/build.py --sync       # copy only
"""
import json
import os
import shutil
import subprocess
import sys

MOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JAVA = os.path.join(os.path.dirname(MOD), 'ore_detector_reborn-monolith')
SPACE = os.path.join('assets', 'ore_detector_reborn')
ASSETS = os.path.join(MOD, SPACE)
SHARED = os.path.join(JAVA, 'shared', 'resources', SPACE)
ERA = os.path.join(JAVA, 'shared', 'eras', '1.21.11+26.x+26.4', 'common', 'resources', SPACE)
LANG = os.path.join(JAVA, '26.x', 'common', 'src', 'main', 'resources', SPACE, 'lang', 'en_us.json')

FILES = [
    (ERA, 'items/ore_detector.json'),
    (ERA, 'items/attunement_liquid.json'),
    (ERA, 'items/crushed_ore.json'),
    (ERA, 'items/goggles.json'),
    (ERA, 'models/item/goggles.json'),
    (ERA, 'models/item/goggles_hidden.json'),
    (SHARED, 'textures/item/goggles.png'),
    (SHARED, 'models/item/ore_detector.json'),
    (SHARED, 'textures/item/ore_detector.png'),
    (SHARED, 'textures/gui/container/grinder.png'),
    (SHARED, 'sounds.json'),
    (SHARED, 'sounds/found.ogg'),
    (SHARED, 'sounds/not_found.ogg'),
]

# The dust and the bottle of each ore, those of other mods' ores included: the item files name them.
for folder in ('models/item', 'textures/item'):
    names = os.listdir(os.path.join(SHARED, *folder.split('/')))
    FILES += [(SHARED, folder + '/' + name) for name in sorted(names)
              if name.rsplit('.', 1)[0].endswith(('_dust', '_resonance')) and 'tome' not in name]

# The texts this edition uses so far: whole groups, then single keys.
TEXT_GROUPS = ('ore.', 'sounds.', 'item.ore_detector_reborn.crushed_ore', 'item.ore_detector_reborn.attunement_liquid')
TEXTS = {
    'container.ore_detector_reborn.grind',
    'item.ore_detector_reborn.goggles',
    'item.ore_detector_reborn.ore_detector',
    'itemGroup.ore_detector_reborn.ore_detector',
    'hud.ore_detector_reborn.found_multi',
    'hud.ore_detector_reborn.none_multi',
    'hud.ore_detector_reborn.ran_dry',
    'hud.ore_detector_reborn.no_liquid',
    'tooltip.ore_detector_reborn.tank',
    'tooltip.ore_detector_reborn.tank_empty',
    'tooltip.ore_detector_reborn.range',
    'tooltip.ore_detector_reborn.goggles',
    'tooltip.ore_detector_reborn.strain',
    'tooltip.ore_detector_reborn.strain_rested',
}


def write(name, data):
    """Write only a change, so an unchanged file does not trigger a rebuild."""
    path = os.path.join(ASSETS, *name.split('/'))
    if os.path.isfile(path):
        with open(path, 'rb') as f:
            if f.read() == data:
                return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    print('wrote', name)


def language():
    with open(LANG, encoding='utf-8') as f:
        java = json.load(f)
    missing = TEXTS - java.keys()
    if missing:
        raise SystemExit('the Java language file no longer has: %s' % ', '.join(sorted(missing)))
    texts = {k: v for k, v in java.items() if k in TEXTS or k.startswith(TEXT_GROUPS)}
    return (json.dumps(texts, ensure_ascii=False, indent=2) + '\n').encode()


def by_own_property(data):
    """An item file that picks its model by the ore component, by the mod's own property instead."""
    item = json.loads(data)
    model = item['model']
    if model.get('property') != 'minecraft:component':
        raise SystemExit('the Java item files no longer pick their models by component')
    model['property'] = model.pop('component')
    return (json.dumps(item, indent=2) + '\n').encode()


def sync():
    for folder, name in FILES:
        with open(os.path.join(folder, *name.split('/')), 'rb') as f:
            data = f.read()
        if name in ('items/attunement_liquid.json', 'items/crushed_ore.json'):
            data = by_own_property(data)
        # Git may check text out with either line ending; keep one.
        write(name, data.replace(b'\r\n', b'\n') if name.endswith('.json') else data)
    write('lang/en_us.json', language())


def mod_tool():
    """`cargo horizon-mod` when installed, else the one built in the Horizon clone."""
    if shutil.which('cargo-horizon-mod'):
        return ['cargo', 'horizon-mod']
    exe = 'cargo-horizon-mod' + ('.exe' if os.name == 'nt' else '')
    built = os.path.join(os.path.dirname(os.path.dirname(MOD)), 'Horizon', 'target', 'release', exe)
    if os.path.isfile(built):
        return [built, 'horizon-mod']
    raise SystemExit('no mod tool: run `cargo build --release --locked -p cargo-horizon-mod` in the Horizon clone')


def tool_env(tool):
    """On Windows the SDK is built with the gnu toolchain, so use the Horizon launcher's own copy:
    it brings the MinGW programs a rustup toolchain lacks."""
    env = dict(os.environ)
    if os.name != 'nt' or env.get('HORIZON_RUSTC'):
        return env
    index = os.path.join(MOD, '.horizon', 'sdk', 'sdk.json')
    if not os.path.isfile(index):
        # Fetch the pinned SDK first: it names its Rust. `check` prepares it on a fresh checkout.
        subprocess.call(tool + ['check'], cwd=MOD, stdout=subprocess.DEVNULL)
    with open(index, encoding='utf-8') as f:
        name = json.load(f)['toolchain']['rust'] + '-x86_64-pc-windows-gnu'
    rust = os.path.join(env['APPDATA'], 'horizon-launcher', 'rust', name)
    if not os.path.isdir(rust):
        raise SystemExit('no Rust %s: run `horizon-launcher rust install` first' % name)
    env['HORIZON_RUSTC'] = os.path.join(rust, 'bin', 'rustc.exe')
    env['CARGO'] = os.path.join(rust, 'bin', 'cargo.exe')
    env['PATH'] = os.path.join(rust, 'mingw64', 'bin') + os.pathsep + env['PATH']
    return env


if __name__ == '__main__':
    args = sys.argv[1:]
    sync()
    if args != ['--sync']:
        tool = mod_tool()
        sys.exit(subprocess.call(tool + (args or ['build']), cwd=MOD, env=tool_env(tool)))
