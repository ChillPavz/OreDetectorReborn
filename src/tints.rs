// Copyright (c) 2026 ChillPavz. All rights reserved. See LICENSE.
//! The colours laid over the game's own pictures: the stones under the Resonance Chamber, and the water that is
//! the Attunement Liquid in a cauldron.
use std::sync::Arc;

use mod_api::{BlockMetadata, BlockState, BlockTintSource, RegisterBlockTintSourcesEvent, TintLayer};

const STONES: u32 = 0xFFCC_EDFF;
const LIQUID: u32 = 0xFF7A_81A8;

struct Always(u32);

impl BlockTintSource for Always {
    fn color(&self, _: &BlockState, _: &dyn BlockMetadata) -> u32 {
        self.0
    }
}

pub fn register(event: &mut RegisterBlockTintSourcesEvent<'_>) {
    for (block, color) in [("resonance_chamber", STONES), ("nullified_cauldron", LIQUID)] {
        let layer = TintLayer::Source(Arc::new(Always(color)));
        event.sources.register(vec![layer], vec![format!("ore_detector_reborn:{block}")]);
    }
}
