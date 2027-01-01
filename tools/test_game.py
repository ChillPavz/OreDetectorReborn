"""Play the detector's rules in a running game and compare what it says with ores placed by hand.

Start the game first, with a control socket, then:
    py -3 tools/test_game.py <horizon-ctl> <socket> [part ...]

`floor` scans down in survival, `rest` is every other scan, `goggles` their rules, `visor` their look on a head, `drawing` counts
coloured pixels in screenshots (needs Pillow and a 1280x720 window), `liquid` pours, `grinder` grinds, `chamber` brews,
`cauldron` drains, `anvil` repairs, `data` rolls loot and reads recipes, `settings` moves the sliders. All when none is named. Parts can run
at the same time in clients of their own. `mods` only runs when named: it needs Vast Ores and blocks with the ids of
Create, Powah, Spelunkery, Deeper and Darker, Undergarden and Eternal Starlight.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

CTL, SOCKET = sys.argv[1:3]
PARTS = sys.argv[3:] or ['floor', 'rest', 'goggles', 'visor', 'drawing', 'liquid', 'textures', 'grinder', 'chamber', 'cauldron', 'anvil', 'data', 'settings']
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
run('difficulty peaceful', 'gamerule send_command_feedback false', 'tick rate 60', 'gamemode creative', 'tp @s 0.5 202 0.5')
ctl('wait-for', 'loaded', '--timeout', 30)  # Nothing can be placed in a chunk that is not there yet.
run('fill -3 199 -3 3 199 3 stone', 'tp @s 0.5 202 0.5')
ctl('wait', 30)
run('fill -9 170 -9 9 200 9 stone', 'fill -1 180 -1 1 180 1 iron_ore', 'setblock 0 177 0 iron_ore',
    'setblock 0 176 0 iron_ore', 'setblock 2 190 0 iron_ore', 'setblock 1 200 1 deepslate_coal_ore',
    'setblock 3 193 0 gold_ore', 'setblock 3 192 0 gold_ore', 'setblock -8 190 0 gold_ore',
    'setblock -9 190 0 gold_ore', 'setblock 11 188 0 stone', 'setblock 0 167 0 stone',
    'setblock 2 201 0 cauldron', 'gamemode survival')
TOP = (0, 200, 0, 'up')

if 'floor' in PARTS:
    run('tick rate 20')  # At 60 the cooldown can be over before a busy computer scans again.
    scan('one ore, 24 down, 3 wide', 'iron:100', TOP, 'Detected 10 Iron Ore nearby', (999, 'iron:90'))
    scan('again during the cooldown', '', TOP, 'Detected 10 Iron Ore nearby', (999, 'iron:90'), reset=False)
    run('tick rate 60')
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
    # The hotbar's first slot, against the fallback a stack without an ore shows. The sky shines through the slot, and it
    # still gets brighter for a while after the world opens: wait until it stands still.
    run('time set noon', 'gamerule advance_time false', 'clear @s')
    before = None
    for _ in range(40):
        ctl('wait', 20)
        now = pixels_of((373, 655, 427, 712))
        if now == before:
            break
        before = now
    else:
        check('textures: the light stands still', False, True)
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
    run('clear @s', 'gamerule advance_time true')

if 'visor' in PARTS:
    # On a head, from every side: what of the picture changes when a mannequin puts them on, and in which colours.
    run('time set noon', 'gamemode spectator', 'fill -3 199 -3 3 205 3 air', 'fill -1 199 -1 1 199 1 white_concrete',
        'kill @e[type=mannequin]', 'summon mannequin 0.5 200 0.5 {Rotation:[180f,0f],Tags:["visor"],immovable:true}')
    seen = {}
    for side, at in (('front', '0.5 200 -1.2 0 0'), ('back', '0.5 200 2.2 180 0'), ('left', '2.2 200 0.5 90 0'), ('right', '-1.2 200 0.5 -90 0')):
        run('tp @s ' + at, 'item replace entity @e[tag=visor,limit=1] armor.head with air')
        ctl('wait', 25)
        bare = pixels_of((440, 160, 840, 560))
        run('item replace entity @e[tag=visor,limit=1] armor.head with ' + GOGGLES)
        ctl('wait', 25)
        there = [p for b, p in zip(bare, pixels_of((440, 160, 840, 560))) if max(abs(x - y) for x, y in zip(b, p)) > 12]
        missing = sum(r > 150 and b > 150 and g < 40 for r, g, b in there)
        glass = sum(b - g > 15 and b > r > g - 12 for r, g, b in there)
        seen[side] = len(there) > 1500, missing
        print('     %s: %d pixels changed, %d in the pane\'s colours, %d as if a texture were missing' % (side, len(there), glass, missing))
        if side == 'front':
            check('visor: the pane is in front', glass > 1000, True)
    check('visor: seen from every side, with its texture', seen, {side: (True, 0) for side in ('front', 'back', 'left', 'right')})
    run('kill @e[type=mannequin]', 'clear @s')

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

BLOCK = (2, 201, 0)
AT = '2 201 0'
CHAMBER = 'ore_detector_reborn:resonance_chamber'
LIQUID_ITEM = 'ore_detector_reborn:attunement_liquid'
WATER = 'potion[potion_contents={potion:"minecraft:water"}]'
IRON = 'ore_detector_reborn:crushed_ore[ore_detector_reborn:ore_type="iron"]'


def world_wait(ticks):
    """Let this many world ticks pass, fast: `wait` counts twenty a second at any tick rate."""
    run('tick rate 100')
    ctl('wait', ticks // 5)
    run('tick rate 20')


def container(*pos):
    """The slots of a block as (item or item/ore, count). `container` leaves components out."""
    pos = pos or BLOCK
    run('gamerule send_command_feedback true', 'data get block %d %d %d' % pos)
    ctl('wait', 3)
    text = next(line for line in ctl('messages', 3)['chat'] if 'block data' in line)
    run('gamerule send_command_feedback false')
    ores = {}
    for part in re.split(r'(?=\{components)', text):
        ore, slot = re.search(r'ore_type\W+(\w+)', part), re.search(r'Slot: (\d+)b', part)
        if ore and slot:
            ores[int(slot.group(1))] = '/' + ore.group(1)
    slots = ctl('container', *pos)['slots']
    return [stack and (stack['item'].split(':')[1] + ores.get(n, ''), stack['count']) for n, stack in enumerate(slots)]


def state_of(*pos):
    return ctl('block', *(pos or BLOCK))['state'].split(':')[1]


def drops():
    """Pick up what lies around, as {item: count}."""
    run('tp @e[type=item,distance=..8] @s')
    ctl('wait', 50)
    return carried()[0]


def chamber(items, merge=''):
    """A new chamber with these in its slots, and the player's hands empty."""
    run('clear @s', 'setblock %s air' % AT, 'kill @e[type=item]', 'setblock %s %s' % (AT, CHAMBER))
    ctl('wait', 3)
    if merge:
        run('data merge block %s %s' % (AT, merge))
    run(*['item replace block %s container.%d with %s' % (AT, slot, item) for slot, item in items.items()])
    ctl('wait', 3)


if 'chamber' in PARTS:
    run('gamemode survival', 'tp @s 0.5 201 0.5', 'tick rate 20')
    chamber({})
    run('give @s ore_detector_reborn:breeze_powder 2', 'give @s ' + IRON + ' 4', *['give @s ' + WATER] * 2, 'give @s stick')
    ctl('wait', 5)
    ctl('interact', *BLOCK, 'west')
    ctl('wait', 5)
    for slot in range(5):
        ctl('click-slot', slot, 'shift')
    ctl('wait', 5)
    check('chamber: shift-clicks go where they belong', container(),
          [('potion', 1), ('potion', 1), None, ('crushed_ore/iron', 4), ('breeze_powder', 1)])
    check('chamber: a stick stays out', carried()[0], {'stick': 1})
    check('chamber: its stand shows the bottles', state_of(), 'resonance_chamber[has_bottle_0=true,has_bottle_1=true,has_bottle_2=false]')
    world_wait(300)
    check('chamber: a batch takes its time', container()[0], ('potion', 1))
    world_wait(150)
    liquid = ('attunement_liquid/iron', 1)
    check('chamber: a batch', container(), [liquid, liquid, None, ('crushed_ore/iron', 3), ('breeze_powder', 1)])
    ctl('click-slot', 300, 'shift')
    ctl('wait', 5)
    check('chamber: a finished bottle goes out', (container()[0], carried()[0].get('attunement_liquid/iron')), (None, 1))
    place = next(s['slot'] for s in ctl('screen')['slots'] if s['slot'] < 36 and (s.get('item') or '') == LIQUID_ITEM)
    ctl('click-slot', place, 'shift')
    ctl('wait', 5)
    check('chamber: and not back in', container()[0], None)
    ctl('close')

    chamber({0: WATER, 3: 'redstone 2'}, '{Fuel:1}')
    world_wait(450)
    check('chamber: redstone, on the last of the fuel', container(), [('attunement_liquid/redstone', 1), None, None, ('redstone', 1), None])
    chamber({0: WATER, 3: IRON, 4: 'ore_detector_reborn:breeze_powder'})
    world_wait(200)
    run('item replace block %s container.3 with redstone' % AT)
    world_wait(250)
    check('chamber: another ore starts again', container()[0], ('potion', 1))
    world_wait(200)
    check('chamber: and ends as that ore', container()[0], ('attunement_liquid/redstone', 1))
    chamber({0: 'glass_bottle', 1: 'potion[potion_contents={potion:"minecraft:healing"}]', 3: IRON, 4: 'ore_detector_reborn:breeze_powder'})
    world_wait(450)
    check('chamber: only water brews', container()[:2], [('glass_bottle', 1), ('potion', 1)])

    # A hopper on top may put in what belongs in a slot; one below takes everything, as in Java.
    chamber({})
    run('setblock 2 202 0 hopper', 'item replace block 2 202 0 container.0 with ore_detector_reborn:breeze_powder',
        'item replace block 2 202 0 container.1 with stick', 'item replace block 2 202 0 container.2 with ' + WATER)
    ctl('wait', 40)
    check('chamber: a hopper fills it', (container(), container(2, 202, 0)[1]), ([('potion', 1), None, None, None, None], ('stick', 1)))
    run('setblock 2 202 0 air', 'clear @s', 'kill @e[type=item]')
    chamber({0: WATER, 3: IRON + ' 2'})
    ctl('break', *BLOCK)
    check('chamber: broken, everything drops', drops(), {'potion': 1, 'crushed_ore/iron': 2, 'resonance_chamber': 1})
    run('setblock %s air' % AT, 'clear @s')


def drain(name, tank, want_tank, want_state, hold=1.2, block=None):
    if block:
        run('setblock %s air' % AT, 'setblock %s %s' % (AT, block))
    run('clear @s', 'item replace entity @s weapon.mainhand with %s[%s={%s}]' % (DETECTOR, TANK, tank))
    ctl('look-at', 2.5, 201.6, 0.5)
    ctl('wait', 5)
    ctl('use-item', '--hold', hold)
    ctl('wait', 5)
    check('cauldron: ' + name, (held()[1], state_of()), (want_tank, want_state))


def use_on_block(item, sight=(2.5, 201.6, 0.5)):
    run('clear @s', 'item replace entity @s weapon.mainhand with ' + item)
    ctl('look-at', *sight)
    ctl('wait', 5)
    ctl('use-item')
    ctl('wait', 6)
    return carried()[0]


if 'cauldron' in PARTS:
    run('gamemode survival', 'tp @s 0.5 201 0.5', 'tick rate 20', 'fill 1 201 0 3 203 0 air')
    ours = 'nullified_cauldron[level=%d]'
    drain('the smallest charge goes first', 'coal:100,iron:45', 'coal:100', ours % 1, 0.8, 'cauldron')
    drain('a second ore joins it', 'coal:210', '', ours % 2, 2.4)
    drain('let go too soon', 'coal:300', 'coal:300', ours % 2, 0.4)
    drain('not into a full one', 'iron:5', 'iron:5', ours % 4, 0.8, 'ore_detector_reborn:nullified_cauldron[level=4]')
    drain('exactly full', 'iron:250', '', ours % 4, 3, 'ore_detector_reborn:nullified_cauldron[level=3]')
    drain('one more is refused', 'iron:1', 'iron:1', ours % 4, 0.8)
    drain('not into water', 'iron:5', 'iron:5', 'water_cauldron[level=1]', 0.8, 'water_cauldron[level=1]')
    drain('not onto stone', 'iron:5', 'iron:5', 'stone', 0.8, 'stone')
    run('setblock %s ore_detector_reborn:nullified_cauldron[level=2]' % AT)
    check('cauldron: water is poured beside it, not in', (use_on_block('water_bucket'), state_of()), ({'bucket': 1}, ours % 2))
    run('fill 1 201 -1 1 201 1 air')
    check('cauldron: a bucket empties it', (use_on_block('bucket 3'), state_of()), ({'bucket': 2, 'nullified_bucket': 1}, 'cauldron'))
    run('setblock %s ore_detector_reborn:nullified_cauldron[level=4]' % AT)
    run('clear @s', 'item replace entity @s weapon.mainhand with iron_pickaxe')
    ctl('break', *BLOCK)
    got = drops()
    check('cauldron: broken, it drops a cauldron', got, {'cauldron': 1, 'iron_pickaxe': 1})
    full = 'ore_detector_reborn:nullified_bucket'
    run('fill 1 201 -1 3 201 1 glass', 'setblock %s water' % AT)
    down = (2.5, 201.9, 0.5)
    run('tp @s 0.5 202 0.5', 'setblock 0 201 0 stone')
    ctl('wait', 10)
    check('cauldron: the bucket empties into water', (use_on_block(full, down), state_of()), ({'bucket': 1}, 'water[level=0]'))
    run('setblock %s lava' % AT)
    check('cauldron: and into lava', use_on_block(full, down), {'bucket': 1})
    run('setblock %s stone' % AT)
    check('cauldron: but not onto stone', use_on_block(full, down), {'nullified_bucket': 1})
    run('fill -1 201 -1 3 203 1 air', 'clear @s')

if 'anvil' in PARTS:
    run('gamemode survival', 'tp @s 0.5 201 0.5', 'setblock %s anvil' % AT)
    for name, top in (('ore_detector', 1000), ('goggles', 500)):
        run('clear @s', 'xp set @s 30 levels',
            'item replace entity @s hotbar.0 with ore_detector_reborn:%s[minecraft:damage=%d,minecraft:repair_cost=31]' % (name, top - 10),
            'item replace entity @s hotbar.1 with ore_detector_reborn:breeze_shard 5')
        ctl('wait', 5)
        ctl('interact', *BLOCK, 'west')
        ctl('wait', 5)
        ctl('click-slot', 0, 'shift')
        ctl('click-slot', 1, 'shift')
        ctl('wait', 5)
        stacks = [s for s in ctl('menu')['slots'] if s.get('stack') and s['stack']['item'].endswith(name)]
        out = [(s['stack']['damage'], s['stack']['repair_cost']) for s in stacks if s['stack']['damage'] != top - 10]
        check('anvil: four shards repair the %s, and the next repair costs no more' % name, out, [(0, 0)])
        ctl('close')
    run('setblock %s air' % AT, 'clear @s')

if 'data' in PARTS:
    run('gamemode survival', 'tp @s 0.5 201 0.5', 'advancement revoke @s everything', 'recipe take @s *')
    for item, table, low, high in (('breeze_shard', 'chests/trial_chambers/supply', 100, 180), ('breeze_shard', 'pots/trial_chambers/corridor', 30, 90),
                                   ('breeze_crystals', 'chests/trial_chambers/reward', 10, 43), ('breeze_crystals', 'chests/trial_chambers/reward_ominous', 0, 0)):
        run('clear @s')
        total = 0
        for _ in range(10):
            run(*['loot give @s loot minecraft:' + table] * 10)
            ctl('wait', 2)
            total += carried()[0].get(item, 0)
            run('clear @s', 'kill @e[type=item]')
        print('     %s: %d %s in 100' % (table, total, item))
        check('data: %s in %s' % (item, table), low <= total <= high, True)
    run('gamerule send_command_feedback true')
    for recipe, known in (('minecraft:wind_charge', False), *[('ore_detector_reborn:' + name, True) for name in
                          ('wind_charge', 'breeze_powder', 'goggles', 'ore_detector', 'resonance_chamber')]):
        run('recipe take @s *', 'recipe give @s ' + recipe)
        ctl('wait', 3)
        check('data: recipe ' + recipe, 'Unlocked' in ctl('messages', 1)['chat'][0], known)
    run('gamerule send_command_feedback false', 'clear @s', 'advancement revoke @s everything',
        'give @s minecraft:gunpowder', 'give @s ore_detector_reborn:breeze_powder', 'give @s clay_ball')
    ctl('open-inventory')
    ctl('wait', 5)
    for slot in range(3):
        ctl('click-slot', slot)
        ctl('click-slot', 100 + slot)
    ctl('wait', 5)
    ctl('click-slot', 200, 'shift')
    ctl('wait', 5)
    check('data: three wind charges are crafted', carried()[0], {'wind_charge': 3})
    ctl('close')
    run('gamerule send_command_feedback true', 'advancement grant @s only ore_detector_reborn:breeze_powder')
    ctl('wait', 3)
    check('data: the powder advancement was already earned', "Couldn't grant" in ctl('messages', 1)['chat'][0], True)
    run('gamerule send_command_feedback false')

def widgets():
    time.sleep(0.3)  # `wait` counts ticks, and there are none while the options are open.
    return {w['id']: w for w in ctl('ui')['widgets'] if w['kind'] == 'slider'}


def settings(**wanted):
    """Move the sliders whose ids start with these names, as a player would, to these numbers."""
    ctl('options', 'mods')
    time.sleep(0.3)
    ctl('click', 'ore-detector-reborn')
    time.sleep(0.3)
    ctl('click', 'config')
    shown = {}
    for scroll in range(4):
        page = widgets()
        shown.update({name: w['label'] for name, w in page.items()})
        for name, (number, share) in list(wanted.items()):
            for slider, w in page.items():
                same = slider == name.replace('_', '-') or name != 'goggle_strain' and slider.startswith(name.replace('_', '-'))
                if same and w['bounds'][1] < 190 and name in wanted:
                    ctl('set', slider, share)
                    time.sleep(0.15)
                    label = widgets()[slider]['label']
                    if not label.endswith(': %d' % number):
                        raise SystemExit('%s: wanted %d' % (label, number))
                    wanted.pop(name, None)
        ctl('scroll-at', 200, 120, -3)
    ctl('click', 'done')
    for _ in range(4):
        if ctl('screen')['screen'] == 'playing':
            break
        ctl('key', 'esc', 'tap')
        time.sleep(0.3)
    if wanted:
        raise SystemExit('no slider for %s' % ', '.join(wanted))
    return shown


if 'settings' in PARTS:
    run('tick rate 20', 'gamemode survival', 'tp @s 0.5 201 0.5', 'clear @s')
    labels = settings(scan_reach=(4, 0), scan_cooldown=(0, 0), haste=(0, 0), attunement=(200, 175 / 375),
                      pour_and_drain=(400, 1), scan_area=(0, 0), goggle_strain_2=(25, 1), goggle_strain=(0, 0))
    check('settings: twelve, all with a text', (len(labels), [t for t in labels.values() if 'setting.' in t]), (12, []))
    run('clear @s', 'item replace entity @s weapon.mainhand with %s[%s={iron:100}]' % (DETECTOR, TANK),
        'item replace entity @s armor.head with ' + GOGGLES)
    ctl('wait', 5)
    ctl('interact', *TOP)
    ctl('wait', 5)
    # The iron lies 20 blocks down and more: out of a shorter reach.
    check('settings: a shorter reach', (bar(), held()), ('Nothing detected', (999, 'iron:100')))
    run('setblock 0 195 0 iron_ore')
    ctl('wait', 3)
    ctl('interact', *TOP)
    ctl('wait', 5)
    check('settings: no cooldown', (bar(), held()), ('Detected 1 Iron Ore nearby', (998, 'iron:99')))
    check('settings: more strain, no Haste', worn(), (499, 25, {}))
    run('item replace entity @s armor.head with %s[ore_detector_reborn:strain={value:90,updated_at:99999999L}]' % GOGGLES)
    ctl('wait', 3)
    ctl('interact', *TOP)
    ctl('wait', 5)
    check('settings: no Nausea', worn()[1:], (115, {}))
    run('setblock 0 195 0 stone')
    pour('settings: a bottle holds twice as much, and pours fast', 'coal', 1, '', 1, ({'glass_bottle': 1}, 'coal:330'))
    settings(scan_reach=(8, 1), scan_cooldown=(100, 0.5), haste=(12, 0.4), attunement=(100, 0.2), pour_and_drain=(100, 0.2),
             scan_area=(2, 0.2), goggle_strain_2=(20, 0.75), goggle_strain=(10, 2 / 3))
    look('settings: back to the defaults', 'iron:100', (490, 20, {'haste': 1}))
    run('clear @s')

if 'mods' in PARTS:
    run('tick rate 20', 'gamemode survival', 'tp @s 0.5 201 0.5', 'fill -1 199 -1 1 199 1 stone')
    for tank, blocks in {
        'iron': ('spelunkery:tuff_iron_ore', 'deeperdarker:sculk_stone_iron_ore', 'undergarden:depthrock_iron_ore'),
        'redstone': ('eternal_starlight:grimstone_redstone_ore', 'spelunkery:calcite_redstone_ore'),
        'diamond': ('undergarden:shiverstone_diamond_ore', 'eternal_starlight:grimstone_starlit_diamond_ore'),
        'zinc': ('create:zinc_ore', 'vastores:deepslate_zinc_ore', 'spelunkery:granite_zinc_ore', 'vastores:tin_ore'),
        'uraninite': ('powah:uraninite_ore', 'powah:deepslate_uraninite_ore_poor', 'powah:uraninite_ore_dense'),
    }.items():
        for n, block in enumerate(blocks):
            run('setblock %d 199 %d %s' % (n % 3 - 1, n // 3, block))
        want = len(blocks) - (tank in ('diamond', 'zinc'))  # Starlit diamond and tin are materials of their own.
        # The table's own blocks lie deeper: a tank of three ores reaches 8 down.
        scan('mods: ' + tank, tank + ':50,copper:1,lapis:1', TOP, 'Detected %d %s Ore nearby' % (want, tank.capitalize()),
             (999, ','.join(sorted(['copper:1', 'lapis:1', '%s:%d' % (tank, 50 - want)]))))
        run('fill -1 199 -1 1 199 1 stone')
    run('setblock 2 201 0 grindstone[face=floor]')
    for item, dust in (('create:zinc_ingot', 'zinc'), ('vastores:zinc_ingot', 'zinc'), ('powah:uraninite', 'uraninite')):
        grinder(item)
        ctl('click-slot', 0, 'shift')
        ctl('wait', 5)
        ctl('click-slot', 301, 'shift')
        ctl('wait', 5)
        check('mods: grinding ' + item, carried()[0], {'crushed_ore/' + dust: 4 if dust == 'zinc' else 2})
        ctl('close')
    run('setblock 2 201 0 air', 'clear @s')

run('tick rate 20')
print('%d failed%s' % (len(failed), ': ' + ', '.join(failed) if failed else ''))
sys.exit(bool(failed))
