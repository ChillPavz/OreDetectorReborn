/*
 * This file is part of Ore Detector Reborn.
 * Copyright (c) 2026 chillpavz
 *
 * SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
 *
 * Licensed under the PolyForm Shield License 1.0.0. You may use, modify and
 * redistribute this file for any purpose EXCEPT providing a product that competes
 * with Ore Detector Reborn. See LICENSE, or
 * <https://polyformproject.org/licenses/shield/1.0.0>.
 *
 * Required Notice: Copyright chillpavz (https://github.com/ChillPavz/OreDetectorReborn)
 *
 * Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
 */
package com.chillpavz.oredetectorreborn.block;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * A block entity block that hides nothing behind it.
 *
 * <p>{@code noOcclusion()} already tells vanilla the block covers none of its neighbours' faces, but
 * vanilla's occlusion SHAPE still defaults to the outline, a full cube here. Culling mods that build
 * their own per-face shapes from it (More Culling, read from its 1.21.1 jar) then hide the top face of the
 * block underneath, and the ground under the Resonance Chamber goes see-through. An empty occlusion
 * shape says the same thing noOcclusion does, in the form those mods read. The outline and the
 * collision box are unchanged.
 */
public abstract class NonOccludingEntityBlock extends BaseEntityBlock {

    protected NonOccludingEntityBlock(Properties properties) {
        super(properties);
    }

    @Override
    protected VoxelShape getOcclusionShape(BlockState state, BlockGetter level, BlockPos pos) {
        return Shapes.empty();
    }
}
