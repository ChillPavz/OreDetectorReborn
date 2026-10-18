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

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Field;

import com.chillpavz.oredetectorreborn.Constants;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.resources.Identifier;

/**
 * The two textured draws the mod's screens make, in a form that runs on every 26.x version.
 *
 * <p>Both take vanilla's {@code GUI_TEXTURED} render pipeline as their first argument, and the
 * pipeline's TYPE moved package at 26.3 ({@code com.mojang.blaze3d.pipeline} to
 * {@code com.mojang.renderpearl.api.pipeline}). A screen compiled against 26.1.2 therefore names a
 * {@code blit} that 26.3 does not have, and fails to link there. So the pipeline is read off the
 * field and the method found by that field's type, once; the handle then has the pipeline bound in
 * and costs no more per frame than a direct call.
 *
 * <p>If either lookup fails the screen still opens, without its background art, and one line is
 * logged. The slots and their items still draw, so the chamber stays usable.
 */
public final class GuiBlit {

    private static final MethodHandles.Lookup LOOKUP = MethodHandles.publicLookup();

    private static MethodHandle blit;
    private static MethodHandle blitSprite;
    private static boolean resolved;

    private GuiBlit() {
    }

    /** {@code blit(GUI_TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight)}. */
    public static void blit(GuiGraphicsExtractor extractor, Identifier texture, int x, int y, float u, float v,
                            int width, int height, int textureWidth, int textureHeight) {
        resolve();
        if (blit == null) {
            return;
        }
        try {
            blit.invoke(extractor, texture, x, y, u, v, width, height, textureWidth, textureHeight);
        } catch (Throwable failure) {
            disable(failure);
        }
    }

    /** {@code blitSprite(GUI_TEXTURED, sprite, spriteWidth, spriteHeight, u, v, x, y, width, height)}. */
    public static void blitSprite(GuiGraphicsExtractor extractor, Identifier sprite, int spriteWidth,
                                  int spriteHeight, int u, int v, int x, int y, int width, int height) {
        resolve();
        if (blitSprite == null) {
            return;
        }
        try {
            blitSprite.invoke(extractor, sprite, spriteWidth, spriteHeight, u, v, x, y, width, height);
        } catch (Throwable failure) {
            disable(failure);
        }
    }

    private static void resolve() {
        if (resolved) {
            return;
        }
        resolved = true;
        try {
            Field field = Class.forName("net.minecraft.client.renderer.RenderPipelines").getField("GUI_TEXTURED");
            Class<?> pipelineType = field.getType();
            Object pipeline = field.get(null);
            MethodHandle rawBlit = LOOKUP.findVirtual(GuiGraphicsExtractor.class, "blit",
                    MethodType.methodType(void.class, pipelineType, Identifier.class, int.class, int.class,
                            float.class, float.class, int.class, int.class, int.class, int.class));
            MethodHandle rawSprite = LOOKUP.findVirtual(GuiGraphicsExtractor.class, "blitSprite",
                    MethodType.methodType(void.class, pipelineType, Identifier.class, int.class, int.class,
                            int.class, int.class, int.class, int.class, int.class, int.class));
            blit = MethodHandles.insertArguments(rawBlit, 1, pipeline);
            blitSprite = MethodHandles.insertArguments(rawSprite, 1, pipeline);
        } catch (Throwable failure) {
            disable(failure);
        }
    }

    private static void disable(Throwable failure) {
        blit = null;
        blitSprite = null;
        Constants.LOG.error("Could not draw this mod's screen backgrounds on this Minecraft version; the screens "
                + "still work, without their art.", failure);
    }
}
