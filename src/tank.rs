// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! The detector's tank: millibuckets of liquid for each ore. One millibucket reports one ore block.
use std::collections::BTreeMap;

use mod_api::{Component, Compound, Tag};

pub const CAPACITY: u32 = 500;
/// The most different ores one tank holds.
const MAX_TYPES: usize = 5;

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Tank(BTreeMap<String, u32>);

impl Tank {
    pub fn is_empty(&self) -> bool {
        self.0.is_empty()
    }

    pub fn total(&self) -> u32 {
        self.0.values().fold(0, |sum, amount| sum.saturating_add(*amount))
    }

    /// How many different ores are loaded: this decides the detector's range.
    pub fn types(&self) -> usize {
        self.0.len()
    }

    pub fn amount(&self, ore: &str) -> u32 {
        self.0.get(ore).copied().unwrap_or(0)
    }

    /// How much of a bottle of `bottle` millibuckets would go in: none when the tank is full, or
    /// the ore would be one too many.
    pub fn accepts(&self, ore: &str, bottle: u32) -> u32 {
        if self.amount(ore) == 0 && self.types() >= MAX_TYPES {
            return 0;
        }
        bottle.min(CAPACITY.saturating_sub(self.total()))
    }

    pub fn pour(&mut self, ore: &str, amount: u32) {
        if amount > 0 {
            *self.0.entry(ore.into()).or_default() += amount;
        }
    }

    /// Spend up to `amount`; an ore with nothing left leaves the tank.
    pub fn drain(&mut self, ore: &str, amount: u32) {
        if let Some(left) = self.0.get_mut(ore) {
            *left = left.saturating_sub(amount);
            if *left == 0 {
                self.0.remove(ore);
            }
        }
    }

    /// The charge that is drained first: the least liquid, then by name.
    pub fn smallest(&self) -> Option<(&str, u32)> {
        let least = self.0.iter().min_by_key(|(_, amount)| **amount)?;
        Some((least.0, *least.1))
    }

    /// Most liquid first, then by name.
    pub fn sorted(&self) -> Vec<(&str, u32)> {
        let mut rows: Vec<_> = self.0.iter().map(|(ore, mb)| (ore.as_str(), *mb)).collect();
        rows.sort_by_key(|(_, amount)| std::cmp::Reverse(*amount));
        rows
    }
}

/// The tank as the item carries it: `{iron: 100, coal: 20}`, as in the Java edition.
pub struct OreTank;

impl OreTank {
    pub const ID: &str = "ore_detector_reborn:ore_tank";
}

impl Component for OreTank {
    type Value = Tank;

    fn id(&self) -> &str {
        Self::ID
    }

    fn decode(&self, value: &Tag) -> Option<Tank> {
        let Tag::Compound(charges) = value else {
            return None;
        };
        let amount = |tag: &Tag| match *tag {
            Tag::Byte(n) => u32::try_from(n).ok(),
            Tag::Short(n) => u32::try_from(n).ok(),
            Tag::Int(n) => u32::try_from(n).ok(),
            Tag::Long(n) => u32::try_from(n).ok(),
            _ => None,
        };
        let charges = charges
            .iter()
            .filter_map(|(ore, tag)| Some((ore.to_string_lossy(), amount(tag)?)))
            .filter(|(_, amount)| *amount > 0);
        Some(Tank(charges.collect()))
    }

    fn encode(&self, tank: Tank) -> Tag {
        let int = |amount| Tag::Int(i32::try_from(amount).unwrap_or(i32::MAX));
        let charges = tank.0.iter().map(|(ore, mb)| (ore.as_str().into(), int(*mb)));
        Tag::Compound(charges.collect::<Compound>())
    }
}

#[cfg(test)]
pub fn tank(charges: &[(&str, u32)]) -> Tank {
    Tank(charges.iter().map(|(ore, mb)| (ore.to_string(), *mb)).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn draining_the_last_of_an_ore_removes_it() {
        let mut t = tank(&[("iron", 5), ("coal", 2)]);
        t.drain("iron", 3);
        t.drain("coal", 2);
        t.drain("gold", 1);
        assert_eq!(t, tank(&[("iron", 2)]));
        assert_eq!((t.types(), t.total(), t.amount("coal")), (1, 2, 0));
        t.drain("iron", 9);
        assert!(t.is_empty());
    }

    #[test]
    fn a_bottle_fills_what_room_there_is() {
        let mut t = tank(&[("iron", 490)]);
        assert_eq!((t.accepts("iron", 45), t.accepts("coal", 165)), (10, 10));
        t.pour("coal", 10);
        assert_eq!((t.accepts("iron", 45), t.total()), (0, 500));
        let five = tank(&[("a", 1), ("b", 1), ("c", 1), ("d", 1), ("e", 1)]);
        assert_eq!((five.accepts("f", 45), five.accepts("e", 45)), (0, 45));
    }

    #[test]
    fn sorts_by_amount_then_name() {
        let t = tank(&[("iron", 5), ("coal", 5), ("gold", 9)]);
        assert_eq!(t.sorted(), [("gold", 9), ("coal", 5), ("iron", 5)]);
        assert_eq!((t.smallest(), tank(&[]).smallest()), (Some(("coal", 5)), None));
    }

    #[test]
    fn survives_the_item() {
        let t = tank(&[("iron", 100), ("netherite", 12)]);
        assert_eq!(OreTank.decode(&OreTank.encode(t.clone())), Some(t));
    }

    #[test]
    fn a_hand_written_tank_keeps_only_real_charges() {
        let tag = Tag::compound([
            ("iron", Tag::Byte(3)),
            ("coal", Tag::Int(0)),
            ("gold", Tag::Int(-4)),
            ("lapis", Tag::String("many".into())),
        ]);
        assert_eq!(OreTank.decode(&tag), Some(tank(&[("iron", 3)])));
        assert_eq!(OreTank.decode(&Tag::Int(3)), None);
    }
}
