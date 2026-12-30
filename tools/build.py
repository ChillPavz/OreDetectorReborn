"""Copy the files the mod shares with the Java line, then run the mod tool.

Nothing under assets/ is edited by hand: the models, textures, sounds and texts live in the Java repo
(the `main` branch, checked out beside this folder) and are copied from there. So are the recipes,
advancements and loot tables under data/; only data/ore_detector_reborn/horizon/ and the files
named `wind_charge` belong to this edition. The goggles' model and icon come from the art library;
without it, the ones that are here stay.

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
GOGGLES = os.path.join(os.path.dirname(os.path.dirname(MOD)), 'Assets', 'Mods', 'Ore Detector', 'reborn', 'goggles 3d', 'latest')
# The dusts and liquids of vanilla ores are taken from the art library, where they are newest.
VANILLA_ART = os.path.join(os.path.dirname(os.path.dirname(MOD)), 'Assets', 'Mods', 'Ore Detector', 'reborn', 'ores', 'vanilla')
ASSETS = os.path.join(MOD, SPACE)
SHARED = os.path.join(JAVA, 'shared', 'resources', SPACE)
ERA = os.path.join(JAVA, 'shared', 'eras', '1.21.11+26.x+26.4', 'common', 'resources', SPACE)
BAND = os.path.join(JAVA, '26.x', 'common', 'src', 'main', 'resources')
LANG = os.path.join(BAND, SPACE, 'lang', 'en_us.json')
OWN_DATA = os.path.join('data', 'ore_detector_reborn')
DATA = os.path.join(MOD, OWN_DATA)
# Lowest first: a later folder's file replaces an earlier one's, as in the Java build for this game.
JAVA_DATA = [os.path.join(JAVA, 'shared', 'resources', OWN_DATA),
             os.path.join(JAVA, 'shared', 'eras', '1.21.11+26.x+26.4', 'common', 'resources', OWN_DATA),
             os.path.join(BAND, 'mc26.3', OWN_DATA)]

FILES = [
    (ERA, 'items/ore_detector.json'),
    (ERA, 'items/attunement_liquid.json'),
    (ERA, 'items/crushed_ore.json'),
    (ERA, 'models/item/goggles.json'),
    (SHARED, 'models/item/ore_detector.json'),
    (SHARED, 'textures/item/ore_detector.png'),
    (ERA, 'items/breeze_crystals.json'),
    (ERA, 'items/breeze_powder.json'),
    (ERA, 'items/breeze_shard.json'),
    (ERA, 'items/nullified_bucket.json'),
    (ERA, 'items/resonance_chamber.json'),
    (SHARED, 'blockstates/nullified_cauldron.json'),
    (SHARED, 'blockstates/resonance_chamber.json'),
    (SHARED, 'textures/block/nullified_fluid_still.png'),
    (SHARED, 'textures/block/nullified_fluid_still.png.mcmeta'),
    (SHARED, 'textures/block/resonance_chamber.png'),
    (SHARED, 'textures/block/resonance_chamber_base.png'),
    (SHARED, 'textures/gui/container/grinder.png'),
    (SHARED, 'textures/gui/sprites/container/resonance_chamber/fuel_length.png'),
    (SHARED, 'sounds.json'),
    (SHARED, 'sounds/found.ogg'),
    (SHARED, 'sounds/not_found.ogg'),
]

FILES += [(SHARED, 'models/block/nullified_cauldron_level%d.json' % n) for n in range(1, 5)]
FILES += [(SHARED, 'models/block/resonance_chamber%s.json' % part)
          for part in ('', '_bottle0', '_bottle1', '_bottle2', '_empty0', '_empty1', '_empty2')]
for item in ('breeze_crystals', 'breeze_powder', 'breeze_shard', 'nullified_bucket', 'resonance_chamber'):
    FILES += [(SHARED, 'models/item/%s.json' % item), (SHARED, 'textures/item/%s.png' % item)]

# The dust and the bottle of each ore, those of other mods' ores included: the item files name them.
for folder in ('models/item', 'textures/item'):
    names = os.listdir(os.path.join(SHARED, *folder.split('/')))
    FILES += [(SHARED, folder + '/' + name) for name in sorted(names)
              if name.rsplit('.', 1)[0].endswith(('_dust', '_resonance')) and 'tome' not in name]

# The texts this edition uses so far: whole groups, then single keys.
TEXT_GROUPS = ('ore.', 'sounds.', 'advancements.', 'block.', 'item.ore_detector_reborn.breeze_', 'tooltip.ore_detector_reborn.nullified',
               'item.ore_detector_reborn.crushed_ore', 'item.ore_detector_reborn.attunement_liquid')
TEXTS = {
    'container.ore_detector_reborn.grind',
    'container.ore_detector_reborn.resonance_chamber',
    'item.ore_detector_reborn.nullified_bucket',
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


# This edition's settings, by the Java option whose texts they use.
SETTINGS = {
    'reach_step': 'reachStep',
    'cooldown_ticks': 'cooldownTicks',
    'sound_volume_percent': 'soundVolumePercent',
    'bottle_yield_percent': 'bottleYieldPercent',
    'pour_speed_percent': 'pourSpeedPercent',
    'haste_seconds': 'hasteSeconds',
    'highlight_seconds': 'highlightSeconds',
    'volume_seconds': 'volumeSeconds',
    'nausea_seconds': 'nauseaSeconds',
    'strain_per_scan': 'strainPerScan',
    'strain_decay_ticks': 'strainDecayTicks',
}


OWN_SETTING_TEXTS = {
    'setting.ore_detector_reborn.goggles_height': 'Goggles Height',
    'setting.ore_detector_reborn.goggles_height.tooltip': 'Moves worn goggles up or down, in pixels of a skin, for skins with eyes higher '
                                                          'or lower than Steve\'s. Only changes what you see.',
}


def setting_texts(java):
    texts = {}
    for key, option in SETTINGS.items():
        name = 'text.autoconfig.ore_detector_reborn.option.' + option
        label = 'setting.ore_detector_reborn.' + key
        texts[label] = java[name]
        parts = [java[k] for k in (name + '.@Tooltip', name + '.@Tooltip[0]', name + '.@Tooltip[1]') if k in java]
        texts[label + '.tooltip'] = ' '.join(parts)
    texts.update(OWN_SETTING_TEXTS)
    return texts


def write(name, data, root=ASSETS):
    """Write only a change, so an unchanged file does not trigger a rebuild."""
    path = os.path.join(root, *name.split('/'))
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
    texts.update(setting_texts(java))
    return (json.dumps(texts, ensure_ascii=False, indent=2) + '\n').encode()


def by_own_property(data):
    """An item file that picks its model by the ore component, by the mod's own property instead."""
    item = json.loads(data)
    model = item['model']
    if model.get('property') != 'minecraft:component':
        raise SystemExit('the Java item files no longer pick their models by component')
    model['property'] = model.pop('component')
    return (json.dumps(item, indent=2) + '\n').encode()


def game_data():
    """The Java edition's recipes, advancements and loot tables, as {name: bytes}. The guide book and
    its recipe are not part of this edition."""
    found = {}
    for root in JAVA_DATA:
        for kind in ('recipe', 'advancement', 'loot_table'):
            for folder, _, names in os.walk(os.path.join(root, kind)):
                for name in names:
                    path = os.path.join(folder, name)
                    with open(path, 'rb') as f:
                        found[os.path.relpath(path, root).replace(os.sep, '/')] = f.read().replace(b'\r\n', b'\n')
    if not found:
        raise SystemExit('the Java repo has no recipes: is it checked out beside this folder?')
    # The Java edition's background is polished tuff: here the player's own is named instead.
    root = 'advancement/root.json'
    found[root] = found[root].replace(b'"ore_detector_reborn:gui/advancements/backgrounds/trial_chamber"', b'"minecraft:block/polished_tuff"')
    if b'polished_tuff' not in found[root]:
        raise SystemExit('advancement/root.json has another background now: look at it')
    return found


# How far a player can move the goggles for their skin, in pixels. At 0 they sit on Steve's eyes, as in the
# project. The same as in src/settings.rs.
HEIGHTS = range(-3, 3)


def worn_model(height):
    return 'goggles_worn' + ('' if height == 0 else '_%s%d' % ('down' if height < 0 else 'up', abs(height)))


def worn_goggles(project, height):
    """The model on the head, out of the Blockbench project: its exported boxes, UV in sixteenths of the texture."""
    project = json.loads(project)
    size = project['resolution']
    unit = (16 / size['width'], 16 / size['height']) * 2
    boxes = []
    for e in project['elements']:
        if e.get('export') is False:
            continue
        if any(e.get('rotation') or ()) or e.get('inflate'):
            raise SystemExit('goggles: "%s" is turned or inflated, which is not read yet' % e['name'])
        faces = {side: {'uv': [round(v * u, 4) for v, u in zip(f['uv'], unit)], 'texture': '#0', **({'rotation': f['rotation']} if f.get('rotation') else {})}
                 for side, f in e['faces'].items() if f.get('texture') is not None}
        low, high = ([x, round(y + height, 4), z] for x, y, z in (e['from'], e['to']))
        boxes.append({'name': e['name'], 'from': low, 'to': high, 'faces': faces})
    texture = 'ore_detector_reborn:item/goggles_worn'
    model = {'textures': {'0': texture, 'particle': texture}, 'elements': boxes, 'display': project['display']}
    return (json.dumps(model, indent=2) + '\n').encode()


def goggles():
    with open(os.path.join(ERA, 'items', 'goggles.json'), encoding='utf-8') as f:
        item = json.load(f)
    head = item['model']['cases'][0]
    if head['when'] != 'head' or not head['model']['model'].endswith('item/goggles_hidden'):
        raise SystemExit('the Java item file no longer hides the goggles on the head')
    model = lambda height: {'type': 'minecraft:model', 'model': 'ore_detector_reborn:item/' + worn_model(height)}
    head['model'] = {'type': 'minecraft:select', 'property': 'ore_detector_reborn:goggles_height',
                     'cases': [{'when': str(height), 'model': model(height)} for height in HEIGHTS if height], 'fallback': model(0)}
    write('items/goggles.json', (json.dumps(item, indent=2) + '\n').encode())
    if not os.path.isdir(GOGGLES):
        print('no art library: the goggles stay as they are')
        return
    read = lambda name: open(os.path.join(GOGGLES, name), 'rb').read()
    for height in HEIGHTS:
        write('models/item/%s.json' % worn_model(height), worn_goggles(read('visor.bbmodel'), height))
    write('textures/item/goggles_worn.png', read('visor.png'))
    write('textures/item/goggles.png', read('visor_icon.png'))


def sync():
    for name, data in sorted(game_data().items()):
        write(name, data, DATA)
    for folder, name in FILES:
        path = os.path.join(folder, *name.split('/'))
        newer = os.path.join(VANILLA_ART, os.path.basename(name))
        if name.startswith('textures/item/') and os.path.isfile(newer):
            path = newer
        with open(path, 'rb') as f:
            data = f.read()
        if name in ('items/attunement_liquid.json', 'items/crushed_ore.json'):
            data = by_own_property(data)
        # Git may check text out with either line ending; keep one.
        write(name, data.replace(b'\r\n', b'\n') if name.endswith('.json') else data)
    goggles()
    write('lang/en_us.json', language())
    with open(os.path.join(JAVA, 'shared', 'resources', 'ore_detector_reborn.png'), 'rb') as f:
        write('icon.png', f.read(), MOD)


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
