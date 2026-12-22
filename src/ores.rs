// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! Which ore a block counts as, and the colour it is written in.

/// One ore: its name in the tank, its colour and the blocks that count as it.
struct Ore {
    name: &'static str,
    colour: u32,
    blocks: &'static [&'static str],
}

const fn ore(name: &'static str, colour: u32, blocks: &'static [&'static str]) -> Ore {
    Ore { name, colour, blocks }
}

#[rustfmt::skip]
const ORES: &[Ore] = &[
    ore("coal", 0x6E6E6E, &["minecraft:coal_ore", "minecraft:deepslate_coal_ore"]),
    ore("copper", 0xE77C56, &["minecraft:copper_ore", "minecraft:deepslate_copper_ore"]),
    ore("iron", 0xD8D8D8, &["minecraft:iron_ore", "minecraft:deepslate_iron_ore"]),
    ore("gold", 0xFCEE4B, &["minecraft:gold_ore", "minecraft:deepslate_gold_ore", "minecraft:nether_gold_ore"]),
    ore("lapis", 0x3F63D0, &["minecraft:lapis_ore", "minecraft:deepslate_lapis_ore"]),
    ore("redstone", 0xE23D2E, &["minecraft:redstone_ore", "minecraft:deepslate_redstone_ore"]),
    ore("diamond", 0x4AEDD9, &["minecraft:diamond_ore", "minecraft:deepslate_diamond_ore"]),
    ore("emerald", 0x3BE37A, &["minecraft:emerald_ore", "minecraft:deepslate_emerald_ore"]),
    ore("quartz", 0xEDE6DD, &["minecraft:nether_quartz_ore"]),
    // Amethyst has no ore block; the geode's blocks are what the detector looks for.
    ore("amethyst", 0xB57EDC, &["minecraft:amethyst_block", "minecraft:budding_amethyst"]),
    ore("netherite", 0x9A6B54, &["minecraft:ancient_debris"]),
];

/// The ore the block `id` counts as.
pub fn ore_of(id: &str) -> Option<&'static str> {
    let ore = ORES.iter().find(|ore| ore.blocks.contains(&id))?;
    Some(ore.name)
}

/// The colour an ore is written in, `0xRRGGBB`; white for one this table does not know.
pub fn colour_of(name: &str) -> u32 {
    let ore = ORES.iter().find(|ore| ore.name == name);
    ore.map_or(0xFFFFFF, |ore| ore.colour)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn each_block_belongs_to_one_ore() {
        let mut blocks: Vec<_> = ORES.iter().flat_map(|ore| ore.blocks).collect();
        assert_eq!(blocks.len(), 21);
        blocks.sort();
        blocks.dedup();
        assert_eq!(blocks.len(), 21);
    }

    #[test]
    fn finds_the_ore_and_its_colour() {
        assert_eq!(ore_of("minecraft:nether_gold_ore"), Some("gold"));
        assert_eq!(ore_of("minecraft:ancient_debris"), Some("netherite"));
        assert_eq!(ore_of("minecraft:stone"), None);
        assert_eq!(colour_of("gold"), 0xFCEE4B);
        assert_eq!(colour_of("zinc"), 0xFFFFFF);
    }
}
