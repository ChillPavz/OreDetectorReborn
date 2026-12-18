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

import com.chillpavz.oredetectorreborn.client.ClientClock;
import com.chillpavz.oredetectorreborn.client.OreModelIndex;
import com.chillpavz.oredetectorreborn.client.ResonanceChamberScreen;
import com.chillpavz.oredetectorreborn.client.ScanHighlight;
import com.chillpavz.oredetectorreborn.client.ShaderCompat;
import com.chillpavz.oredetectorreborn.network.ScanHighlightPayload;
import com.chillpavz.oredetectorreborn.network.ScanVolumePayload;
import com.chillpavz.oredetectorreborn.client.GrindScreen;
import com.chillpavz.oredetectorreborn.client.XRayRenderer;
import com.chillpavz.oredetectorreborn.registry.ModBlocks;
import com.chillpavz.oredetectorreborn.registry.ModItems;
import com.chillpavz.oredetectorreborn.registry.ModMenus;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.blockrenderlayer.v1.BlockRenderLayerMap;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents;
import net.fabricmc.fabric.api.object.builder.v1.client.model.FabricModelPredicateProviderRegistry;
import net.minecraft.client.gui.screens.MenuScreens;
import net.minecraft.client.renderer.RenderType;

/**
 * Client-only setup: the Resonance Chamber's screen, and the scan highlight the goggles draw.
 */
public class OreDetectorFabricClient implements ClientModInitializer {

    @Override
    public void onInitializeClient() {
        MenuScreens.register(ModMenus.RESONANCE_CHAMBER, ResonanceChamberScreen::new);
        MenuScreens.register(ModMenus.GRIND, GrindScreen::new);

        // The chamber's stand is half transparent, and on 1.21.1 a block draws in the solid layer
        // unless declared otherwise, painting those pixels opaque. Fabric ignores the model's
        // render_type (NeoForge's key), so the layer is declared here.
        BlockRenderLayerMap.INSTANCE.putBlock(ModBlocks.RESONANCE_CHAMBER, RenderType.cutout());

        // Per-ore textures: 1.21.1 has no item model definitions, so the models pick an override
        // by this predicate instead of selecting on the ore_type component.
        FabricModelPredicateProviderRegistry.register(ModItems.CRUSHED_ORE, OreModelIndex.PROPERTY,
                (stack, level, entity, seed) -> OreModelIndex.valueOf(stack));
        FabricModelPredicateProviderRegistry.register(ModItems.ATTUNEMENT_LIQUID, OreModelIndex.PROPERTY,
                (stack, level, entity, seed) -> OreModelIndex.valueOf(stack));

        // The x-ray. LAST runs after everything else in the world, and after vanilla has taken the
        // camera rotation back off the model-view stack, so the renderer is handed the view matrix.
        WorldRenderEvents.LAST.register(context -> XRayRenderer.render(
                context.positionMatrix(), context.camera().getPosition()));

        ClientPlayNetworking.registerGlobalReceiver(ScanHighlightPayload.TYPE,
                (payload, context) -> ScanHighlight.accept(payload,
                        context.player().level().getGameTime(), context.player().level().dimension()));

        ClientPlayNetworking.registerGlobalReceiver(ScanVolumePayload.TYPE,
                (payload, context) -> ScanHighlight.acceptVolume(payload,
                        context.player().level().getGameTime(), context.player().level().dimension()));

        // Once per tick: works out what the highlight should show; the render hook above draws it.
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            if (client.level == null || client.player == null) {
                return;
            }
            ClientClock.set(client.level.getGameTime());
            ShaderCompat.refresh();
            ScanHighlight.tick(client.level.getGameTime(), client.player,
                    client.level.dimension());
        });

        // Leaving a world must drop the highlight, or it would reappear over unrelated terrain in
        // the next one.
        ClientPlayConnectionEvents.DISCONNECT.register((handler, client) -> ScanHighlight.clearAll());
    }
}
