// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! The ores the mod knows: the blocks that count as each, what grinds into its dust, and its colour.

use crate::settings::BOTTLE_YIELD;

pub struct Ore {
    pub name: &'static str,
    pub colour: u32,
    /// The item that grinds into its dust, and how much dust one gives. Redstone ore already
    /// drops a dust, so there is nothing to grind.
    pub input: Option<(&'static str, u32)>,
    /// How many millibuckets a bottle of its liquid holds: this is where rarity lives.
    bottle: u32,
    blocks: &'static [&'static str],
}

const fn ore(
    name: &'static str,
    colour: u32,
    input: &'static str,
    dust: u32,
    bottle: u32,
    blocks: &'static [&'static str],
) -> Ore {
    let input = if dust > 0 { Some((input, dust)) } else { None };
    Ore { name, colour, input, bottle, blocks }
}

/// A bottle of an ore this table does not know.
const OTHER_BOTTLE: u32 = 45;

#[rustfmt::skip]
pub const ORES: &[Ore] = &[
    ore("coal", 0x6E6E6E, "minecraft:coal", 4, 165, &["minecraft:coal_ore", "minecraft:deepslate_coal_ore"]),
    ore("copper", 0xE77C56, "minecraft:copper_ingot", 4, 165, &["minecraft:copper_ore", "minecraft:deepslate_copper_ore"]),
    ore("lapis", 0x3F63D0, "minecraft:lapis_lazuli", 3, 90, &["minecraft:lapis_ore", "minecraft:deepslate_lapis_ore"]),
    ore("iron", 0xD8D8D8, "minecraft:iron_ingot", 2, 45, &["minecraft:iron_ore", "minecraft:deepslate_iron_ore"]),
    ore("gold", 0xFCEE4B, "minecraft:gold_ingot", 2, 45, &["minecraft:gold_ore", "minecraft:deepslate_gold_ore", "minecraft:nether_gold_ore"]),
    ore("quartz", 0xEDE6DD, "minecraft:quartz", 2, 45, &["minecraft:nether_quartz_ore"]),
    // Amethyst has no ore block; the geode's blocks are what the detector looks for.
    ore("amethyst", 0xB57EDC, "minecraft:amethyst_shard", 2, 45, &["minecraft:amethyst_block", "minecraft:budding_amethyst"]),
    ore("diamond", 0x4AEDD9, "minecraft:diamond", 1, 25, &["minecraft:diamond_ore", "minecraft:deepslate_diamond_ore"]),
    ore("emerald", 0x3BE37A, "minecraft:emerald", 1, 25, &["minecraft:emerald_ore", "minecraft:deepslate_emerald_ore"]),
    ore("netherite", 0x9A6B54, "minecraft:netherite_ingot", 1, 12, &["minecraft:ancient_debris"]),
    ore("redstone", 0xE23D2E, "", 0, OTHER_BOTTLE, &["minecraft:redstone_ore", "minecraft:deepslate_redstone_ore"]),
];

fn named(name: &str) -> Option<&'static Ore> {
    ORES.iter().find(|ore| ore.name == name)
}

/// The ore the block `id` counts as.
pub fn ore_of(id: &str) -> Option<&'static str> {
    let ore = ORES.iter().find(|ore| ore.blocks.contains(&id))?;
    Some(ore.name)
}

/// The dust one of the item `id` grinds into, and how much.
pub fn ground(id: &str) -> Option<(&'static str, u32)> {
    ORES.iter().find_map(|ore| {
        let (input, dust) = ore.input?;
        (input == id).then_some((ore.name, dust))
    })
}

/// The colour an ore is written in, `0xRRGGBB`; white for one this table does not know.
pub fn colour_of(name: &str) -> u32 {
    named(name).map_or(0xFFFFFF, |ore| ore.colour)
}

pub fn bottle_of(name: &str) -> u32 {
    BOTTLE_YIELD.percent_of(named(name).map_or(OTHER_BOTTLE, |ore| ore.bottle))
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

    #[test]
    fn grinds_everything_but_redstone() {
        assert_eq!(ORES.iter().filter(|ore| ore.input.is_none()).count(), 1);
        assert_eq!(ground("minecraft:coal"), Some(("coal", 4)));
        assert_eq!(ground("minecraft:netherite_ingot"), Some(("netherite", 1)));
        assert_eq!(ground("minecraft:redstone"), None);
        assert_eq!(ground(""), None);
        assert_eq!(["coal", "redstone", "zinc"].map(bottle_of), [165, 45, 45]);
    }
}
