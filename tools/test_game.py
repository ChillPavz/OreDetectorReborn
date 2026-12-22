"""Play the detector's rules in a running game and compare what it says with ores placed by hand.

Start the game first, with a control socket, then:
    py -3 tools/test_game.py <horizon-ctl> <socket> [floor|rest]

`floor` scans down in survival; `rest` is everything else. Both when neither is named.
"""
import json
import re
import subprocess
import sys

CTL, SOCKET = sys.argv[1:3]
PARTS = sys.argv[3:] or ['floor', 'rest']
DETECTOR = 'ore_detector_reborn:ore_detector'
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
run('tick rate 60', 'gamemode creative', 'fill -3 199 -3 3 199 3 stone', 'tp @s 0.5 202 0.5')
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

run('tick rate 20')
print('%d failed%s' % (len(failed), ': ' + ', '.join(failed) if failed else ''))
sys.exit(bool(failed))
