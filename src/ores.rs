// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! The ores the mod knows: the blocks that count as each, what grinds into its dust, and its colour.
//! Other mods' blocks count through the tags `ore_detector_reborn:ores/<ore>`, which a data pack may add to.
use mod_api::{BlockKey, Host, Identifier};

use crate::settings::BOTTLE_YIELD;

pub struct Ore {
    pub name: &'static str,
    pub colour: u32,
    /// The items that grind into its dust: whichever of them the game has. Redstone ore already
    /// drops a dust, so there is nothing to grind.
    pub inputs: &'static [&'static str],
    /// How much dust one gives.
    dust: u32,
    /// How many millibuckets a bottle of its liquid holds: this is where rarity lives.
    bottle: u32,
    blocks: &'static [&'static str],
}

const fn ore(
    name: &'static str,
    colour: u32,
    inputs: &'static [&'static str],
    dust: u32,
    bottle: u32,
    blocks: &'static [&'static str],
) -> Ore {
    Ore { name, colour, inputs, dust, bottle, blocks }
}

/// A bottle of an ore this table does not know.
const OTHER_BOTTLE: u32 = 45;

#[rustfmt::skip]
pub const ORES: &[Ore] = &[
    ore("coal", 0x6E6E6E, &["minecraft:coal"], 4, 165, &["minecraft:coal_ore", "minecraft:deepslate_coal_ore"]),
    ore("copper", 0xE77C56, &["minecraft:copper_ingot"], 4, 165, &["minecraft:copper_ore", "minecraft:deepslate_copper_ore"]),
    ore("lapis", 0x3F63D0, &["minecraft:lapis_lazuli"], 3, 90, &["minecraft:lapis_ore", "minecraft:deepslate_lapis_ore"]),
    ore("iron", 0xD8D8D8, &["minecraft:iron_ingot"], 2, 45, &["minecraft:iron_ore", "minecraft:deepslate_iron_ore"]),
    ore("gold", 0xFCEE4B, &["minecraft:gold_ingot"], 2, 45, &["minecraft:gold_ore", "minecraft:deepslate_gold_ore", "minecraft:nether_gold_ore"]),
    ore("quartz", 0xEDE6DD, &["minecraft:quartz"], 2, 45, &["minecraft:nether_quartz_ore"]),
    // Amethyst has no ore block; the geode's blocks are what the detector looks for.
    ore("amethyst", 0xB57EDC, &["minecraft:amethyst_shard"], 2, 45, &["minecraft:amethyst_block", "minecraft:budding_amethyst"]),
    ore("diamond", 0x4AEDD9, &["minecraft:diamond"], 1, 25, &["minecraft:diamond_ore", "minecraft:deepslate_diamond_ore"]),
    ore("emerald", 0x3BE37A, &["minecraft:emerald"], 1, 25, &["minecraft:emerald_ore", "minecraft:deepslate_emerald_ore"]),
    ore("netherite", 0x9A6B54, &["minecraft:netherite_ingot"], 1, 12, &["minecraft:ancient_debris"]),
    ore("redstone", 0xE23D2E, &[], 0, OTHER_BOTTLE, &["minecraft:redstone_ore", "minecraft:deepslate_redstone_ore"]),
    // Create's, and the same metal of Vast Ores.
    ore("zinc", 0xB8CFCC, &["create:zinc_ingot", "vastores:zinc_ingot"], 4, 165, &[]),
    ore("uraninite", 0x00E512, &["powah:uraninite"], 2, 45, &[]),
];

fn named(name: &str) -> Option<&'static Ore> {
    ORES.iter().find(|ore| ore.name == name)
}

/// The ore a vanilla block `id` counts as.
fn ore_of(id: &str) -> Option<&'static str> {
    let ore = ORES.iter().find(|ore| ore.blocks.contains(&id))?;
    Some(ore.name)
}

/// The ores blocks count as, each kind of block looked up once: a scan meets few kinds.
#[derive(Default)]
pub struct Lookup(Vec<(BlockKey, Option<&'static str>)>);

impl Lookup {
    pub fn ore_of(&mut self, host: &dyn Host, block: BlockKey) -> Option<&'static str> {
        if let Some((_, ore)) = self.0.iter().find(|(known, _)| *known == block) {
            return *ore;
        }
        let tagged = |ore: &&Ore| {
            let tag = format!("ore_detector_reborn:ores/{}", ore.name);
            host.block_in_tag(block, &tag) == Some(true)
        };
        let ore = ore_of(&block.id(host)).or_else(|| Some(ORES.iter().find(tagged)?.name));
        self.0.push((block, ore));
        ore
    }
}

/// Whether the game has what this ore's dust is ground from. Redstone needs no grinding.
pub fn is_present(host: &dyn Host, ore: &Ore) -> bool {
    let exists = |id: &&str| Identifier::parse(id).is_ok_and(|id| host.item_key(&id).is_some());
    ore.inputs.is_empty() || ore.inputs.iter().any(|id| exists(&id))
}

/// The dust one of the item `id` grinds into, and how much.
pub fn ground(id: &str) -> Option<(&'static str, u32)> {
    let ore = ORES.iter().find(|ore| ore.inputs.contains(&id))?;
    Some((ore.name, ore.dust))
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
        assert_eq!(colour_of("tin"), 0xFFFFFF);
    }

    #[test]
    fn grinds_everything_but_redstone() {
        assert_eq!(ORES.iter().filter(|ore| ore.inputs.is_empty()).count(), 1);
        assert_eq!(ground("minecraft:coal"), Some(("coal", 4)));
        assert_eq!(ground("minecraft:netherite_ingot"), Some(("netherite", 1)));
        assert_eq!(ground("create:zinc_ingot"), ground("vastores:zinc_ingot"));
        assert_eq!(ground("powah:uraninite"), Some(("uraninite", 2)));
        assert_eq!(ground("minecraft:redstone"), None);
        assert_eq!(ground(""), None);
        assert_eq!(["coal", "redstone", "zinc", "tin"].map(bottle_of), [165, 45, 165, 45]);
    }
}
