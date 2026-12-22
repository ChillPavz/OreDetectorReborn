// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! How hard the goggles have been pushed. Each highlight adds strain, which bleeds off by itself; at
//! the ceiling the goggles refuse until it has dropped below again.
use mod_api::{Component, Tag};

use crate::settings::{STRAIN_DECAY_TICKS, STRAIN_PER_SCAN};

pub const MAX: i32 = 100;

/// The value as it was at `updated_at`. The decay is worked out on reading, so nothing has to tick.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Strain {
    value: i32,
    updated_at: i64,
}

impl Strain {
    pub fn at(self, now: i64) -> i32 {
        let decayed = now.saturating_sub(self.updated_at).max(0) / i64::from(STRAIN_DECAY_TICKS.get());
        (i64::from(self.value) - decayed).max(0) as i32
    }

    pub fn blocked(self, now: i64) -> bool {
        self.at(now) >= MAX
    }

    /// With one more highlight added.
    pub fn plus_scan(self, now: i64) -> Self {
        Self { value: self.at(now) + STRAIN_PER_SCAN.get(), updated_at: now }
    }
}

/// The strain as the item carries it, as in the Java edition.
pub struct StrainComponent;

impl StrainComponent {
    pub const ID: &str = "ore_detector_reborn:strain";
}

impl Component for StrainComponent {
    type Value = Strain;

    fn id(&self) -> &str {
        Self::ID
    }

    fn decode(&self, value: &Tag) -> Option<Strain> {
        let number = |key| match value.get(key) {
            Some(Tag::Int(n)) => Some(i64::from(*n)),
            Some(Tag::Long(n)) => Some(*n),
            _ => None,
        };
        // A value written by hand is held to what scans can reach.
        let value = number("value")?.clamp(0, i64::from(MAX + STRAIN_PER_SCAN.get())) as i32;
        Some(Strain { value, updated_at: number("updated_at")? })
    }

    fn encode(&self, strain: Strain) -> Tag {
        let updated_at = Tag::Long(strain.updated_at);
        Tag::compound([("value", Tag::Int(strain.value)), ("updated_at", updated_at)])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bleeds_off_one_point_every_ten_ticks() {
        let strain = Strain { value: 30, updated_at: 1000 };
        let read = [1000, 1009, 1010, 1295, 1300, 9000].map(|now| strain.at(now));
        assert_eq!(read, [30, 30, 29, 1, 0, 0]);
        assert_eq!(strain.at(5), 30, "a clock that is behind must not add strain");
    }

    #[test]
    fn scanning_at_every_chance_reaches_the_ceiling_on_the_ninth() {
        let mut strain = Strain::default();
        let mut scans = 0;
        while !strain.blocked(scans * 100) {
            scans += 1;
            strain = strain.plus_scan(scans * 100);
        }
        assert_eq!((scans, strain.at(900)), (9, 100));
        assert!(!strain.blocked(910));
    }

    #[test]
    fn survives_the_item() {
        let strain = Strain { value: 40, updated_at: 5_000_000_000 };
        assert_eq!(StrainComponent.decode(&StrainComponent.encode(strain)), Some(strain));
        let high = Tag::compound([("value", Tag::Int(9999)), ("updated_at", Tag::Int(3))]);
        assert_eq!(StrainComponent.decode(&high), Some(Strain { value: 120, updated_at: 3 }));
        assert_eq!(StrainComponent.decode(&Tag::Int(3)), None);
    }
}
