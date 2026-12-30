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
import glob
import io
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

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
    (SHARED, 'sounds.json'),
    (SHARED, 'sounds/found.ogg'),
    (SHARED, 'sounds/not_found.ogg'),
]

# Pictures of the Java edition that are pictures of the game in other colours. This edition ships none of the game's
# pictures, recoloured ones included: it ships the colours, and the game puts them on the player's own picture
# (`paletted_permutations`, as for armour trims). A name of ours, and the game's picture it is made from.
RECOLOURED = {
    'item/breeze_crystals': 'item/prismarine_crystals',
    'item/breeze_powder': 'item/blaze_powder',
    'item/breeze_shard': 'item/prismarine_shard',
    'item/nullified_bucket': 'item/water_bucket',
    'item/resonance_chamber': 'item/brewing_stand',
}
# The dust and the bottle of each ore, those of other mods' ores included: the item files name them.
RECOLOURED.update((('item/' + name[:-len('.png')], 'item/redstone' if name.endswith('_dust.png') else 'item/potion_overlay')
                   for name in sorted(os.listdir(os.path.join(SHARED, 'textures', 'item')))
                   if name.endswith(('_dust.png', '_resonance.png')) and 'tome' not in name))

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


def game_textures():
    """The game's own pictures, as the Horizon launcher prepared them on this computer."""
    versions = os.path.join(os.environ.get('APPDATA', ''), 'horizon-launcher', 'versions')
    found = glob.glob(os.path.join(versions, 'nightly-*', '.local', 'horizon-client', '26.4.1', 'assets', 'minecraft', 'textures'))
    if not found:
        raise SystemExit('no prepared game of 26.4.1: play it once in the Horizon launcher')
    return max(found)


def picture(*path):
    with Image.open(os.path.join(*path)) as image:
        return image.convert('RGBA')


def png(image):
    out = io.BytesIO()
    image.save(out, 'PNG', optimize=True)
    return out.getvalue()


def java_picture(name):
    newer = os.path.join(VANILLA_ART, os.path.basename(name) + '.png')
    if name.startswith('item/') and os.path.isfile(newer):
        return picture(newer)
    return picture(SHARED, 'textures', *(name + '.png').split('/'))


def colours(name, base):
    """Which colour of the game's picture becomes which of ours. It has to explain every pixel."""
    ours, game = java_picture(name), picture(game_textures(), *(base + '.png').split('/'))
    table = {}
    for old, new in zip(game.getdata(), ours.getdata(), strict=True):
        if old[3] == 0 and new[3] == 0:
            continue
        if old[3] != new[3] or table.setdefault(old[:3], new[:3]) != new[:3]:
            raise SystemExit('%s is more than %s in other colours' % (name, base))
    return table


def sprite(name):
    """What the game calls a picture of `RECOLOURED` once it is made."""
    return 'minecraft:%s_%s' % (RECOLOURED[name], suffix(name))


def suffix(name):
    return 'ore_detector_reborn_' + name.split('/')[1]


def recoloured():
    """The colour tables, and the atlas files that name them."""
    tables = {name: colours(name, base) for name, base in RECOLOURED.items()}
    sources = []
    for base in sorted(set(RECOLOURED.values())):
        names = [name for name, of in RECOLOURED.items() if of == base]
        # Colours that never change are left out: the game keeps what no table names.
        key = sorted({old for name in names for old, new in tables[name].items() if old != new})
        folder = 'recolour/' + base.replace('/', '_')

        def row(line):
            image = Image.new('RGB', (len(line), 1))
            image.putdata(line)
            return png(image)

        write('textures/palettes/%s/from.png' % folder, row(key))
        for name in names:
            write('textures/palettes/%s/%s.png' % (folder, name.split('/')[1]), row([tables[name][old] for old in key]))
        sources.append({
            'type': 'minecraft:paletted_permutations',
            'textures': ['minecraft:' + base],
            'palette_key': 'ore_detector_reborn:%s/from' % folder,
            'permutations': {suffix(name): 'ore_detector_reborn:%s/%s' % (folder, name.split('/')[1]) for name in names},
        })
    write('atlases/items.json', as_json({'sources': sources}), os.path.join(MOD, 'assets', 'minecraft'))


def as_json(value):
    return (json.dumps(value, indent=2) + '\n').encode()


def models():
    for name in RECOLOURED:
        if name.startswith('item/'):
            layers = {'layer0': sprite(name)}
            if name.endswith('_resonance'):
                layers['layer1'] = 'minecraft:item/potion'
            write('models/%s.json' % name, as_json({'parent': 'minecraft:item/generated', 'textures': layers}))
    chamber()
    # The game's own cauldron, and in it a surface of ours for each level: the game's water, tinted by src/tints.rs.
    parts = [{'apply': {'model': 'minecraft:block/cauldron'}}]
    for level in range(1, 5):
        with open(os.path.join(SHARED, 'models', 'block', 'nullified_cauldron_level%d.json' % level), encoding='utf-8') as f:
            surface = [e for e in json.load(f)['elements'] if any(face['texture'] == '#content' for face in e['faces'].values())]
        name = 'block/nullified_cauldron_level%d' % level
        write('models/%s.json' % name, as_json({
            'ambientocclusion': False,
            'textures': {'particle': 'minecraft:block/cauldron_side', 'content': 'minecraft:block/water_still'},
            'elements': surface}))
        parts.append({'when': {'level': str(level)}, 'apply': {'model': 'ore_detector_reborn:' + name}})
    write('blockstates/nullified_cauldron.json', as_json({'multipart': parts}))


# The Resonance Chamber in the world. Its arms, struts and bottles are the game's own models, by name; the stones
# below are the game's picture, tinted by src/tints.rs. Ours are the rod and the glass, which are drawn here.
COLOURS = {'c': '3c3c3c', 'd': '4d4d4d', 'e': '2f527f', 'g': '3e5e87', 'i': '576c9d', 'j': '6c76ab', 'k': '7a82c4', 'l': '958dd3',
           'm': 'b5a5ca', 'n': 'bfafc9'}
ROD = 'nm cc dc nm mn nl lm ml lk kl kj jk ij ji'
# Laid over a bottle, and over the hook of an arm without one.
GLASS = '...e. ...g. ..... .m.i. .nkj. ..k.. .l.k. .lk.. .gjg.'
HOOK = 'e. g. i. i.'


def drawn(name, art):
    rows = art.split()
    image = Image.new('RGBA', (16, 16))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != '.':
                image.putpixel((x, y), (*bytes.fromhex(COLOURS[c]), 255))
    write('textures/block/%s.png' % name, png(image))
    return 'ore_detector_reborn:block/' + name


def chamber():
    rod, glass, hook = drawn('chamber_rod', ROD), drawn('chamber_glass', GLASS), drawn('chamber_hook', HOOK)
    stone = 'minecraft:block/brewing_stand_base'
    sides = ('north', 'south', 'east', 'west')
    end = {'uv': [0, 3, 2, 5], 'texture': '#rod'}
    boxes = [{'from': [7, 0, 7], 'to': [9, 14, 9],
              'faces': {**{side: {'uv': [0, 0, 2, 14], 'texture': '#rod'} for side in sides}, 'up': end, 'down': end}}]
    for x, z in ((9.25, 5.25), (1.25, 1.25), (1.25, 9.25)):
        flat = {'uv': [x, z, x + 5.5, z + 5.5], 'texture': '#stone', 'tintindex': 0}
        edge = {'uv': [x, 14, x + 5.5, 16], 'texture': '#stone', 'tintindex': 0}
        boxes.append({'from': [x, 0, z], 'to': [x + 5.5, 2, z + 5.5],
                      'faces': {**{side: edge for side in sides}, 'up': flat, 'down': {**flat, 'cullface': 'down'}}})
    write('models/block/resonance_chamber.json', as_json({
        'render_type': 'minecraft:cutout', 'textures': {'particle': rod, 'rod': rod, 'stone': stone}, 'elements': boxes}))
    parts = [{'apply': {'model': 'ore_detector_reborn:block/resonance_chamber'}}]
    # A hair in front of the game's arm on both sides. The first arm looks east, the others are turned as the game turns them.
    near, far = 7.99, 8.01
    turned = [None, {'origin': [8, 8, 8], 'axis': 'y', 'angle': -45}, {'origin': [8, 8, 8], 'axis': 'y', 'angle': 45}]
    for arm, turn in enumerate(turned):
        for full, texture, size, places in (('true', glass, (5, 9), (11, -0.41)), ('false', hook, (2, 4), (12, 1.59))):
            x, (w, h) = places[turn is not None], size
            there, back = [0, 0, w, h], [w, 0, 0, h]
            mirrored = (full == 'true') == (turn is not None)
            box = {'from': [x, 12 - h, near], 'to': [x + w, 12, far],
                   'faces': {'north': {'uv': back if mirrored else there, 'texture': '#glass'},
                             'south': {'uv': there if mirrored else back, 'texture': '#glass'}}}
            if full == 'false':
                box['faces']['north']['uv'], box['faces']['south']['uv'] = (back, there) if turn is None else (there, back)
            if turn:
                box['rotation'] = turn
            name = 'block/resonance_chamber_%s%d' % ('glass' if full == 'true' else 'hook', arm)
            write('models/%s.json' % name, as_json({
                'ambientocclusion': False, 'render_type': 'minecraft:cutout', 'textures': {'particle': rod, 'glass': texture}, 'elements': [box]}))
            when = {'has_bottle_%d' % arm: full}
            parts.append({'when': when, 'apply': {'model': 'minecraft:block/brewing_stand_%s%d' % ('bottle' if full == 'true' else 'empty', arm)}})
            parts.append({'when': when, 'apply': {'model': 'ore_detector_reborn:' + name}})
    write('blockstates/resonance_chamber.json', as_json({'multipart': parts}))


def grinder():
    """Our part of the grinder's screen, to lie over the game's grindstone: our two slots, and plain grey over what is
    not needed."""
    ours, game = java_picture('gui/container/grinder'), picture(game_textures(), 'gui', 'container', 'grindstone.png')
    only = [new if new != old else (0, 0, 0, 0) for old, new in zip(game.getdata(), ours.getdata(), strict=True)]
    if sum(1 for pixel in only if pixel[3]) > 1200:
        raise SystemExit("the grinder's screen is no longer the game's grindstone with a few things changed")
    ours.putdata(only)
    write('textures/gui/container/grinder_slots.png', png(ours))


def sync():
    for name, data in sorted(game_data().items()):
        write(name, data, DATA)
    recoloured()
    models()
    grinder()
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
