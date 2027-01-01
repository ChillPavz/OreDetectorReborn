// Copyright (c) 2026 ChillPavz. All rights reserved. See LICENSE.
//! The colour laid over the game's own water, which is the Attunement Liquid in a cauldron.
use std::sync::Arc;

use mod_api::{BlockMetadata, BlockState, BlockTintSource, RegisterBlockTintSourcesEvent, TintLayer};

const LIQUID: u32 = 0xFF7A_81A8;

struct Always(u32);

impl BlockTintSource for Always {
    fn color(&self, _: &BlockState, _: &dyn BlockMetadata) -> u32 {
        self.0
    }
}

pub fn register(event: &mut RegisterBlockTintSourcesEvent<'_>) {
    let layer = TintLayer::Source(Arc::new(Always(LIQUID)));
    event.sources.register(vec![layer], vec!["ore_detector_reborn:nullified_cauldron".to_owned()]);
}
