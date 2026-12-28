# Ore Detector Reborn

One ore detector that you attune to the ore you are looking for. Its parts come from Trial Chambers.
For Minecraft **1.21 to 1.21.1**, **1.21.11**, **26.1 to 26.3** and **26.4**, on Fabric and NeoForge.

Instead of carrying a separate detector for every ore, you brew an **Attunement Liquid** from that
ore and pour it in. The detector then finds that ore.

## How it works

1. **Raid a Trial Chamber.** Breeze Rods, Breeze Shards, Breeze Crystals and Heavy Cores come from there.
2. **Grind ore into dust.** Sneak and right-click a Grindstone. It takes the ingot where one exists,
   otherwise whatever the ore drops.
3. **Brew Attunement Liquid** from the dust in a **Resonance Chamber**, which burns Breeze Powder.
4. **Attune the detector** by pouring a bottle in.
5. **Scan.** Right-click a surface, and the action bar says what lies behind it.

An eleven step advancement tree leads through all of it.

## Range

The range depends on how many different liquids are loaded, not on how full the tank is.

| Distinct liquids | Down | Sideways | Column |
|---|---|---|---|
| 1 | 24 | 18 | 3x3 |
| 2 | 16 | 12 | 5x5 |
| 3 or more | 8 | 6 | 7x7 |

The tank holds **500 mB**, across at most five ores, and each ore block found costs 1 mB of its own liquid.
A held right-click on a cauldron takes a liquid out again. A scan costs 1 of the detector's 1000
durability, and a Breeze Shard repairs 250 in an anvil.

## Goggles

Wear the goggles and a scan draws what it found through the rock, for twelve seconds by default. They
show only what the detector has already reported. Each use adds **Strain**, which fades on its own. With
too much of it the goggles give you Nausea and stop drawing until it has settled. The strain settings are
in the config, and it can be switched off.

## Guide book

With [Modonomicon](https://modrinth.com/mod/modonomicon) installed you get the **Tome of Resonance** the
first time you enter a world. It covers every step, with the recipes drawn in.

## Modded ores

| Mod | What you get |
|---|---|
| Create | Zinc grinds and is detected |
| Energized Power | Tin ore is detected, and its ingot grinds into its own Tin Dust |
| Powah | Uraninite ore grinds and is detected |
| Seamless Ores, Universal Ores | Their ore variants count as the ore they are made of |

All of them are optional.

## Versions

| Minecraft | Fabric | NeoForge |
|---|:---:|:---:|
| 26.4 | yes | yes |
| 26.1, 26.1.1, 26.1.2, 26.2, 26.3 | yes | yes |
| 1.21.11 | yes | yes |
| 1.21, 1.21.1 | yes | yes |

One file per loader covers every version that loader runs on.

Forge on 1.21 to 1.21.1 and 1.21.11 gets no further updates: its last release is 3.0.0, which stays
available.

## Dependencies

| Mod | Fabric | NeoForge | Notes |
|-----|:---:|:---:|-------|
| Fabric API | required | not applicable | |
| Cloth Config | required | required on 1.21.x, optional on 26.x | powers the config screen. Without it on NeoForge 26.x the mod runs on its defaults and has no config screen |
| Mod Menu | optional | not applicable | adds the config button on Fabric |
| Modonomicon | optional | optional | renders the Tome of Resonance |
| Create | optional | optional | its zinc is supported |
| Energized Power | optional | optional | its tin is supported |
| Powah | not applicable | optional | its uraninite is supported |
| Seamless Ores | optional | optional | its ore variants are detected too |
| Universal Ores | optional | not applicable | its ore variants are detected too |

## Relationship to Ore Detector Legacy

[Ore Detector Legacy](https://modrinth.com/mod/ore-detector-legacy) is a separate mod with one plain
detector for each ore, also for versions below 1.21. The two install side by side.

## Building

Each folder is a Gradle build of its own. Jars land in each loader's `build/libs`.

| Folder | JDK | Command |
|---|---|---|
| `26.x` | 25 | `./gradlew build` and `./gradlew build -Pmc=26.4` |
| `1.21` | 24 | `./gradlew build -Pmc=1.21.1` and `./gradlew build -Pmc=1.21.11` |

## Licence and credits

Licensed under the **[PolyForm Shield License 1.0.0](https://polyformproject.org/licenses/shield/1.0.0)**
(see `LICENSE`).

This project began as an unofficial port of [Ore Detector](https://github.com/restonic4/OreDetector)
by **restonic4** (MIT). The detector's two sounds are from that mod, and its texture is a recolour of the
original. `NOTICE` lists everything that comes from somewhere else.
