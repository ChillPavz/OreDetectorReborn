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
package com.chillpavz.oredetectorreborn.fabric.client;

import com.chillpavz.oredetectorreborn.registry.ModBlocks;
import net.fabricmc.fabric.api.client.rendering.v1.BlockRenderLayerMap;
import net.minecraft.client.renderer.chunk.ChunkSectionLayer;

/**
 * The Resonance Chamber's stand is half transparent. Up to 1.21.11 a block draws in the solid layer
 * unless it is declared otherwise, which paints its transparent pixels as opaque. Fabric ignores the
 * model's render_type (that key is NeoForge's), so the layer is declared here.
 */
final class ChamberRenderLayer {
    private ChamberRenderLayer() {
    }

    static void declare() {
        BlockRenderLayerMap.putBlock(ModBlocks.RESONANCE_CHAMBER, ChunkSectionLayer.CUTOUT);
    }
}
