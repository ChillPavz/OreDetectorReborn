"""Play the detector's rules in a running game and compare what it says with ores placed by hand.

Start the game first, with a control socket, then:
    py -3 tools/test_game.py <horizon-ctl> <socket> [floor|rest|goggles|drawing|liquid|textures|grinder]

`floor` scans down in survival, `rest` is every other scan, `goggles` their rules, `drawing` counts
coloured pixels in screenshots (needs Pillow and a 1280x720 window), `liquid` pours, `grinder` grinds. All when none is named.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

CTL, SOCKET = sys.argv[1:3]
PARTS = sys.argv[3:] or ['floor', 'rest', 'goggles', 'drawing', 'liquid', 'textures', 'grinder']
DETECTOR = 'ore_detector_reborn:ore_detector'
GOGGLES = 'ore_detector_reborn:goggles'
TANK = 'ore_detector_reborn:ore_tank'
failed = []


def ctl(*words):
    done = subprocess.run([CTL, '--socket', SOCKET, *map(str, words)], capture_output=True, timeout=60)
    reply = json.loads(done.stdout or done.stderr)
    if 'error' in reply:
        raise SystemExit('%s: %s' % (' '.join(map(str, words)), reply['error']))
    return reply


def run(*lines):
    for line in lines:
        ctl('command', line)


def bar():
    return ctl('messages', 1)['actionbar']


def held():
    item = ctl('inventory')['held'] or {}
    if item.get('item') != DETECTOR:
        return None
    tank = re.search(r'ore_tank"?:\s*\{([^}]*)\}', item.get('components') or '')
    return item['durability_left'], tank.group(1) if tank else ''


def worn():
    """The goggles' durability, strain, and the player's effects as {name: amplifier}."""
    head = next(slot for slot in ctl('inventory')['armor'] if slot['part'] == 'head')
    strain = re.search(r'value"?:\s*(\d+)', head.get('components') or '')
    effects = {e['id'].split(':')[-1]: e['amplifier'] for e in ctl('effects')['effects']['active']}
    on = head.get('item') == GOGGLES
    return on and head['durability_left'], int(strain.group(1)) if strain else 0, effects


def look(name, tank, want, strain='', damage=0):
    """One scan from the top with the goggles on."""
    ctl('wait', 105)
    parts = ['minecraft:damage=%d' % damage]
    if strain:
        # A time still to come: no strain bleeds off.
        parts.append('ore_detector_reborn:strain={value:%s,updated_at:99999999L}' % strain)
    if ctl('effects')['effects']['active']:  # Clearing none prints a red line, which one test looks for.
        run('effect clear @s')
    run('item replace entity @s weapon.mainhand with %s[%s={%s}]' % (DETECTOR, TANK, tank),
        'item replace entity @s armor.head with %s[%s]' % (GOGGLES, ','.join(parts)))
    ctl('wait', 5)
    ctl('interact', *TOP)
    ctl('wait', 6)
    if name:
        check(name, worn(), want)


def pixels_of(box):
    from PIL import Image
    path = os.path.join(tempfile.gettempdir(), 'odr-test-%d.png' % os.getpid())
    ctl('screenshot', path)
    with Image.open(path) as image:
        pixels = list(zip(*[iter(image.convert('RGB').crop(box).tobytes())] * 3))
    os.remove(path)
    return pixels


def colours():
    """Whether ore boxes (gold) and the outline (pale cyan) are on the middle of the screen."""
    pixels = pixels_of((340, 120, 940, 500))
    gold = sum(r - b > 40 and g - b > 30 for r, g, b in pixels)
    cyan = sum(g - r > 30 and b - r > 25 for r, g, b in pixels)
    print('     pixels: gold %d, cyan %d' % (gold, cyan))
    return gold > 300, cyan > 100


def message_colours():
    """The colours of the message over the hotbar, over a second and a half."""
    names = {(0xFF, 0x55, 0x55): 'red', (0xFC, 0xEE, 0x4B): 'gold'}
    seen = {}
    for _ in range(5):
        for pixel in pixels_of((200, 495, 1080, 530)):
            if pixel in names:
                seen[pixel] = seen.get(pixel, 0) + 1
        ctl('wait', 4)
    return {names[pixel] for pixel, count in seen.items() if count > 200}


def carried():
    """Everything the player has, as {item or item/ore: count}, the off hand's tank, and the cursor."""
    bag = ctl('inventory')
    stacks = [s for s in bag['hotbar'] + bag['main'] if s.get('item')]
    off = bag.get('offhand') or {}
    counts = {}
    for stack in stacks:
        ore = re.search(r'ore_type"?:\s*"?(\w+)', stack.get('components') or '')
        name = stack['item'].split(':')[1] + ('/' + ore.group(1) if ore else '')
        counts[name] = counts.get(name, 0) + stack['count']
    tank = re.search(r'ore_tank"?:\s*\{([^}]*)\}', off.get('components') or '')
    return counts, tank.group(1) if tank else ''


def pour(name, bottle, count, tank, hold, want):
    run('clear @s',
        'item replace entity @s weapon.mainhand with ore_detector_reborn:attunement_liquid[ore_detector_reborn:ore_type="%s"] %d' % (bottle, count),
        'item replace entity @s weapon.offhand with %s[%s={%s}]' % (DETECTOR, TANK, tank))
    ctl('look', 0, -80)
    ctl('wait', 5)
    ctl('use-item', '--hold', hold)
    ctl('wait', 5)
    check(name, carried(), want)


def grinder(item):
    """Open the grinder with this in the main hand; its slots as [input, result]."""
    run('clear @s', *(['item replace entity @s weapon.mainhand with ' + item] if item else []))
    ctl('wait', 5)
    ctl('interact', 2, 201, 0, 'west', '--sneak')
    ctl('wait', 5)


def slots():
    shown = {s['slot']: s for s in ctl('screen')['slots'] if s.get('item')}
    return [(shown[n]['item'].split(':')[1], shown[n]['count']) if n in shown else None for n in (300, 301)]


def check(name, got, want):
    if got != want:
        failed.append(name)
    print('%-4s %s: %s%s' % ('ok' if got == want else 'FAIL', name, got, '' if got == want else '  WANTED %s' % (want,)))


def scan(name, tank, click, want_bar, want_held, extra='', reset=True):
    if reset:
        ctl('wait', 105)  # the cooldown, and the last message fades
        components = ','.join(filter(None, ['%s={%s}' % (TANK, tank) if tank else '', extra]))
        run('clear @s', 'item replace entity @s weapon.mainhand with %s[%s]' % (DETECTOR, components))
        ctl('wait', 5)
    ctl('interact', *click)
    ctl('wait', 6)
    check(name, (bar(), held()), (want_bar, want_held))


ctl('wait-ready', 60)
ctl('select', 1)
# Chat lines would lie over the detector's message in the screenshots.
run('gamerule send_command_feedback false', 'tick rate 60', 'gamemode creative', 'fill -3 199 -3 3 199 3 stone', 'tp @s 0.5 202 0.5')
ctl('wait', 30)
run('fill -9 170 -9 9 200 9 stone', 'fill -1 180 -1 1 180 1 iron_ore', 'setblock 0 177 0 iron_ore',
    'setblock 0 176 0 iron_ore', 'setblock 2 190 0 iron_ore', 'setblock 1 200 1 deepslate_coal_ore',
    'setblock 3 193 0 gold_ore', 'setblock 3 192 0 gold_ore', 'setblock -8 190 0 gold_ore',
    'setblock -9 190 0 gold_ore', 'setblock 11 188 0 stone', 'setblock 0 167 0 stone',
    'setblock 2 201 0 cauldron', 'gamemode survival')
TOP = (0, 200, 0, 'up')

if 'floor' in PARTS:
    scan('one ore, 24 down, 3 wide', 'iron:100', TOP, 'Detected 10 Iron Ore nearby', (999, 'iron:90'))
    scan('again during the cooldown', '', TOP, 'Detected 10 Iron Ore nearby', (999, 'iron:90'), reset=False)
    scan('two ores, 16 down, 5 wide', 'iron:100,coal:9', TOP, 'Detected 1 Coal Ore, 1 Iron Ore nearby', (999, 'coal:8,iron:99'))
    scan('three ores, 8 down, 7 wide', 'iron:5,coal:9,gold:7', TOP, 'Detected 1 Coal Ore, 1 Gold Ore nearby', (999, 'coal:8,gold:6,iron:5'))
    scan('nothing found still wears', 'diamond:3', TOP, 'Nothing detected', (999, 'diamond:3'))
    scan('a charge that is too small', 'iron:4', TOP, 'Detected 4 Iron Ore nearby (Iron Ore ran dry)', (999, ''))
    scan('an empty tank', '', TOP, 'The tank is empty', (1000, ''))
    scan('the last point of durability', 'iron:100', TOP, 'Detected 10 Iron Ore nearby', None, 'minecraft:damage=999')
if 'rest' in PARTS:
    ctl('wait', 80)
    scan('a cauldron is not scanned', 'iron:100', (2, 201, 0, 'west'), None, (1000, 'iron:100'))
    run('gamemode creative')
    scan('creative spends liquid, not durability', 'iron:100', TOP, 'Detected 10 Iron Ore nearby', (1000, 'iron:90'))
    run('gamemode survival', 'tp @s 11.5 189 0.5')
    scan('a wall, 18 in', 'gold:50', (9, 190, 0, 'east'), 'Detected 1 Gold Ore nearby', (999, 'gold:49'))
    run('tp @s 0.5 168 0.5')
    scan('a ceiling, 18 up', 'iron:100', (0, 170, 0, 'down'), 'Detected 11 Iron Ore nearby', (999, 'iron:89'))
    run('tp @s 0.5 201 0.5', 'clear @s')
    ctl('wait', 105)
    run('item replace entity @s weapon.offhand with %s[%s={iron:100}]' % (DETECTOR, TANK))
    ctl('wait', 5)
    ctl('interact', *TOP)
    ctl('wait', 6)
    check('the off hand does not scan', bar(), None)

if 'goggles' in PARTS:
    run('gamemode survival', 'tp @s 0.5 201 0.5', 'clear @s')
    look('goggles: a point for each block, strain, Haste II', 'iron:100', (490, 20, {'haste': 1}))
    look('goggles: two ores give Haste I', 'iron:100,coal:9', (498, 20, {'haste': 0}))
    look('goggles: nothing found costs nothing', 'diamond:3', (500, 0, {}))
    look('goggles: crossing the ceiling', 'iron:100', (490, 105, {'nausea': 0}), strain='85')
    look('goggles: refusing', 'iron:100', (490, 100, {}), strain='100')
    look('goggles: breaking', 'iron:100', (False, 0, {}), damage=495)
    run('clear @s', 'item replace entity @s weapon.mainhand with ' + GOGGLES)
    ctl('look', 0, -80)
    ctl('wait', 5)
    ctl('use-item')
    ctl('wait', 6)
    check('goggles: put on with a right click', worn(), (500, 0, {}))

if 'drawing' in PARTS:
    # Gold five blocks down in solid stone, seen from above. At normal speed, or the outline is over
    # before the screenshot.
    run('tick rate 20', 'gamemode survival', 'clear @s', 'effect clear @s', 'tp @s 0.5 201 0.5', 'time set noon',
        'fill -1 195 -1 1 195 1 gold_ore')
    ctl('wait', 45)
    ctl('look', 0, 89)
    ctl('wait', 5)
    check('drawing: bare stone', colours(), (False, False))
    look(None, 'gold:50', None)
    ctl('look', 0, 89)
    ctl('wait', 3)
    check('drawing: ore and outline through the stone', colours(), (True, True))
    ctl('wait', 45)
    check('drawing: the outline ends first', colours(), (True, False))
    run('item replace entity @s armor.head with air')
    ctl('wait', 5)
    check('drawing: goggles off', colours(), (False, False))
    scan('drawing: without goggles', 'gold:50', TOP, 'Detected 9 Gold Ore nearby', (999, 'gold:41'))
    ctl('look', 0, 89)
    ctl('wait', 3)
    check('drawing: without goggles, the outline alone', colours(), (False, True))
    look(None, 'gold:50', None)
    ctl('look', 0, 89)
    ctl('wait', 245)
    check('drawing: over after twelve seconds', colours(), (False, False))
    run('fill -1 195 -1 1 195 1 stone')

if 'liquid' in PARTS:
    run('tick rate 20', 'gamemode survival', 'tp @s 0.5 201 0.5')
    pour('pour: a coal bottle', 'coal', 2, '', 2.2, ({'attunement_liquid/coal': 1, 'glass_bottle': 1}, 'coal:165'))
    pour('pour: let go too soon', 'coal', 2, '', 0.8, ({'attunement_liquid/coal': 2}, ''))
    pour('pour: the last bottle', 'netherite', 1, 'iron:3', 1, ({'glass_bottle': 1}, 'iron:3,netherite:12'))
    pour('pour: only part fits, all is used', 'iron', 1, 'gold:490', 1, ({'glass_bottle': 1}, 'gold:490,iron:10'))
    pour('pour: a full tank', 'iron', 1, 'iron:500', 1.5, ({'attunement_liquid/iron': 1}, 'iron:500'))
    five = 'coal:1,copper:1,gold:1,iron:1,lapis:1'
    pour('pour: a sixth ore', 'diamond', 1, five, 1.5, ({'attunement_liquid/diamond': 1}, five))
    pour('pour: more of the fifth', 'iron', 1, five, 1, ({'glass_bottle': 1}, five.replace('iron:1', 'iron:46')))
    run('fill -1 199 -1 1 200 1 stone', 'fill -1 198 -1 1 198 1 gold_ore', 'tp @s 0.5 201 0.5')
    ctl('look', 0, -80)
    look(None, 'gold:50', None, strain='100')
    check('strained goggles: the scan still counts', bar(), 'Detected 9 Gold Ore nearby')
    strained = message_colours()
    ctl('wait', 80)
    look(None, 'gold:50', None)
    rested = message_colours()
    check('strained goggles turn the message red', (strained, rested), ({'red'}, {'gold'}))

if 'textures' in PARTS:
    # The hotbar's first slot, against the fallback a stack without an ore shows.
    seen = {}
    for ore in ('', 'coal', 'iron', 'gold', 'netherite'):
        for item in ('crushed_ore', 'attunement_liquid'):
            run('clear @s', 'item replace entity @s hotbar.0 with ore_detector_reborn:%s%s' % (item, '[ore_detector_reborn:ore_type="%s"]' % ore if ore else ''))
            ctl('select', 5)
            ctl('wait', 8)
            icon = pixels_of((373, 655, 427, 712))
            seen[item, ore] = tuple(sum(p[i] for p in icon) // len(icon) for i in range(3))
    print('     icons:', {'%s/%s' % (i[:4], o or 'none'): c for (i, o), c in seen.items()})
    own = {c for (_, ore), c in seen.items() if ore}
    check('textures: every dust and bottle looks different', len(own), 8)
    # The item files fall back to iron.
    check('textures: no ore', [seen[i, ''] == seen[i, 'iron'] for i in ('crushed_ore', 'attunement_liquid')], [True, True])
    ctl('select', 1)
    run('clear @s')

if 'grinder' in PARTS:
    run('tick rate 20', 'gamemode survival', 'tp @s 0.5 201 0.5', 'setblock 2 201 0 grindstone[face=floor]')
    ctl('wait', 40)
    grinder('coal 5')
    check('grinder: opens with a material', slots(), [None, None])
    ctl('click-slot', 0, 'shift')
    ctl('wait', 12)
    check('grinder: a shift-click fills the input', slots(), [('coal', 5), ('crushed_ore', 4)])
    ctl('click-slot', 301)
    ctl('wait', 5)
    check('grinder: taking uses one', slots(), [('coal', 4), ('crushed_ore', 4)])
    ctl('click-slot', 1)
    ctl('wait', 5)
    check('grinder: the dust is in the inventory', carried()[0], {'crushed_ore/coal': 4})
    ctl('click-slot', 301, 'right')
    ctl('wait', 5)
    ctl('click-slot', 2)
    ctl('wait', 5)
    check('grinder: a right click takes half, and leaves half', (slots(), carried()[0]), ([('coal', 3), ('crushed_ore', 2)], {'crushed_ore/coal': 6}))
    ctl('close')
    ctl('wait', 8)
    check('grinder: closing gives the rest back', carried()[0], {'crushed_ore/coal': 8, 'coal': 3})
    ctl('wait', 10)
    check('grinder: and only once', carried()[0], {'crushed_ore/coal': 8, 'coal': 3})
    grinder('netherite_ingot 3')
    ctl('click-slot', 0, 'shift')
    ctl('wait', 5)
    ctl('click-slot', 301, 'shift')
    ctl('wait', 5)
    check('grinder: a shift-click grinds all', (slots(), carried()[0]), ([None, None], {'crushed_ore/netherite': 3}))
    ctl('close')
    grinder('diamond 2')
    ctl('click-slot', 0, 'shift')
    ctl('wait', 5)
    run('setblock 2 201 0 stone')
    ctl('wait', 8)
    check('grinder: breaking the grindstone closes it', (ctl('screen')['screen'], carried()[0]), ('playing', {'diamond': 2}))
    run('setblock 2 201 0 grindstone[face=floor]')
    grinder('stick 1')
    check('grinder: not for a stick', ctl('screen')['screen'], 'playing')
    grinder('')
    check('grinder: an empty hand opens it', slots(), [None, None])
    ctl('close')
    run('item replace entity @s weapon.mainhand with coal')
    ctl('wait', 5)
    ctl('interact', 2, 201, 0, 'west')
    ctl('wait', 5)
    check('grinder: a plain click opens the grindstone', ctl('screen')['screen'], 'station')
    ctl('close')
    # 57 dust and room for 7 more: one coal's dust fits, the next one's does not.
    run('clear @s', *['item replace entity @s hotbar.%d with dirt 64' % n for n in range(1, 9)],
        *['item replace entity @s inventory.%d with dirt 64' % n for n in range(26)],
        'item replace entity @s inventory.26 with ore_detector_reborn:crushed_ore[ore_detector_reborn:ore_type="coal"] 57',
        'item replace entity @s weapon.mainhand with coal 5')
    ctl('wait', 5)
    ctl('interact', 2, 201, 0, 'west', '--sneak')
    ctl('wait', 5)
    ctl('click-slot', 0, 'shift')
    ctl('wait', 5)
    run('item replace entity @s hotbar.0 with dirt 64')
    ctl('wait', 5)
    ctl('click-slot', 301, 'shift')
    ctl('wait', 8)
    check('grinder: a full inventory stops it', (slots(), carried()[0]['crushed_ore/coal']), ([('coal', 4), ('crushed_ore', 4)], 61))
    ctl('close')
    run('clear @s', 'kill @e[type=item]', 'setblock 2 201 0 air')

run('tick rate 20')
print('%d failed%s' % (len(failed), ': ' + ', '.join(failed) if failed else ''))
sys.exit(bool(failed))
