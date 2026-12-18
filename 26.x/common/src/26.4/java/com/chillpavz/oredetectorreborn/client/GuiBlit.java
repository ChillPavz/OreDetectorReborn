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
package com.chillpavz.oredetectorreborn.client;

import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.GuiPipeline;
import net.minecraft.resources.Identifier;

/**
 * The two textured draws the mod's screens make, on 26.4: plain calls with
 * {@link GuiPipeline#TEXTURED}, the successor of {@code RenderPipelines.GUI_TEXTURED}. The 26.1 to
 * 26.3 version of this class finds the pipeline at run time instead, because its type moved inside
 * that span.
 */
public final class GuiBlit {

    private GuiBlit() {
    }

    /** {@code blit(TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight)}. */
    public static void blit(GuiGraphicsExtractor extractor, Identifier texture, int x, int y, float u, float v,
                            int width, int height, int textureWidth, int textureHeight) {
        extractor.blit(GuiPipeline.TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight);
    }

    /** {@code blitSprite(TEXTURED, sprite, spriteWidth, spriteHeight, u, v, x, y, width, height)}. */
    public static void blitSprite(GuiGraphicsExtractor extractor, Identifier sprite, int spriteWidth,
                                  int spriteHeight, int u, int v, int x, int y, int width, int height) {
        extractor.blitSprite(GuiPipeline.TEXTURED, sprite, spriteWidth, spriteHeight, u, v, x, y, width, height);
    }
}
