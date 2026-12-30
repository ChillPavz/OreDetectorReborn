# Ore Detector Reborn for Horizon

One ore detector that you attune to the ore you are looking for. This is the edition for
[Horizon](https://gitlab.com/horizon-rust/horizon), written in Rust as a native mod. The Java edition
is on the `main` branch.

| | |
|---|---|
| Horizon | Made for the 29 December 2026 nightly (`fbf1ec3`), which plays Minecraft 26.4.1 |
| Environment | Client and server |
| Dependencies | None |
| Licence | All Rights Reserved, with a written permission for Horizon, see [GRANT.md](GRANT.md) and [NOTICE](NOTICE) |

## What it does

- **The detector** counts the ores behind the surface you right click. It finds the ores whose liquid
  is in its tank, up to five at once. The fewer liquids are loaded, the deeper it reaches.
- **The liquid** is brewed from ore dust in a Resonance Chamber, and a grindstone makes the dust. A
  cauldron takes a liquid out of the detector again.
- **The X-Ray Goggles** draw what a scan found, for a few seconds. Using them too often causes Nausea.
- **The parts** come from Trial Chambers. An advancement tree leads through every step.
- **Other mods' ores:** zinc and uraninite, and other mods' versions of the vanilla ores.

The server does the scanning, so the mod does nothing on a server that does not have it. Some servers
do not allow mods that show ores: check their rules first.

## Settings

Twelve settings in **Options > Mods > Ore Detector Reborn > Config**, one of them to move the goggles up or
down on your skin. In multiplayer the server's own
values count.

## Not in this edition

The guide book of the Java edition, and tin.

## What was tested

On Windows, in single player, on Minecraft 26.4.1: the detector, the goggles, the liquids, the
grindstone, the Resonance Chamber and cauldron, repairs, loot, recipes and the settings. Also scanning
with Create 0.1.9 and Vast Ores 0.4.1 installed. Ores of other mods were tested with stand-ins that
use the same ids.

Multiplayer servers, shaders, Linux and macOS have not been tested.

## Building

`py -3 tools/build.py`, with the Java edition checked out beside this folder as
`ore_detector_reborn-monolith` and Horizon's mod tool installed.

## Credits

Inspired by [Ore Detector](https://github.com/restonic4/OreDetector) by **restonic4**. The detector's
two sounds are from that mod, and its texture is a recolour of the original, both used under the MIT
License. The code of this edition was written from scratch. [NOTICE](NOTICE) lists everything that comes from somewhere else.
