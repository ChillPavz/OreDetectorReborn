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
package com.chillpavz.oredetectorreborn.forge.client;

import com.chillpavz.oredetectorreborn.client.ClientClock;
import com.chillpavz.oredetectorreborn.client.GrindScreen;
import com.chillpavz.oredetectorreborn.client.OreModelIndex;
import com.chillpavz.oredetectorreborn.client.ResonanceChamberScreen;
import com.chillpavz.oredetectorreborn.client.ScanHighlight;
import com.chillpavz.oredetectorreborn.client.ShaderCompat;
import com.chillpavz.oredetectorreborn.client.XRayRenderer;
import com.chillpavz.oredetectorreborn.forge.config.OreDetectorConfigData;
import com.chillpavz.oredetectorreborn.network.ScanHighlightPayload;
import com.chillpavz.oredetectorreborn.network.ScanVolumePayload;
import com.chillpavz.oredetectorreborn.registry.ModItems;
import com.chillpavz.oredetectorreborn.registry.ModMenus;
import com.mojang.blaze3d.systems.RenderSystem;
import me.shedaniel.autoconfig.AutoConfig;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.MenuScreens;
import net.minecraft.client.renderer.item.ItemProperties;
import net.minecraft.client.renderer.item.ItemPropertyFunction;
import net.minecraftforge.client.ConfigScreenHandler;
import net.minecraftforge.client.event.ClientPlayerNetworkEvent;
import net.minecraftforge.client.event.RenderLevelStageEvent;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.fml.ModLoadingContext;
import net.minecraftforge.fml.event.lifecycle.FMLClientSetupEvent;
import org.joml.Matrix4f;

/** Client-only hooks for Forge. Never loaded on a dedicated server (see the Dist guard). */
public final class OreDetectorForgeClient {

    private OreDetectorForgeClient() {
    }

    public static void register(IEventBus modBus) {
        ModLoadingContext.get().registerExtensionPoint(ConfigScreenHandler.ConfigScreenFactory.class,
                () -> new ConfigScreenHandler.ConfigScreenFactory(
                        parent -> AutoConfig.getConfigScreen(OreDetectorConfigData.class, parent).get()));

        // MOD bus.
        modBus.addListener(OreDetectorForgeClient::onClientSetup);
        // GAME bus.
        MinecraftForge.EVENT_BUS.addListener(OreDetectorForgeClient::onClientTick);
        MinecraftForge.EVENT_BUS.addListener(OreDetectorForgeClient::onRenderLevel);
        MinecraftForge.EVENT_BUS.addListener(OreDetectorForgeClient::onLoggingOut);
    }

    private static void onClientSetup(FMLClientSetupEvent event) {
        // Both must run on the main thread, hence enqueueWork.
        event.enqueueWork(() -> {
            MenuScreens.register(ModMenus.RESONANCE_CHAMBER, ResonanceChamberScreen::new);
            MenuScreens.register(ModMenus.GRIND, GrindScreen::new);
            // Per-ore textures. 1.21.1 has no item model definitions, so the models pick an
            // override by this predicate. Forge patches in the public register overload.
            ItemPropertyFunction ore = (stack, level, entity, seed) -> OreModelIndex.valueOf(stack);
            ItemProperties.register(ModItems.CRUSHED_ORE, OreModelIndex.PROPERTY, ore);
            ItemProperties.register(ModItems.ATTUNEMENT_LIQUID, OreModelIndex.PROPERTY, ore);
        });
    }

    /** Works out this tick's highlight; {@link #onRenderLevel} draws it every frame. */
    private static void onClientTick(TickEvent.ClientTickEvent.Post event) {
        Minecraft client = Minecraft.getInstance();
        if (client.level == null || client.player == null) {
            ScanHighlight.clearAll();
            return;
        }
        ClientClock.set(client.level.getGameTime());
        ShaderCompat.refresh();
        ScanHighlight.tick(client.level.getGameTime(), client.player, client.level.dimension());
    }

    /**
     * The x-ray, drawn after the weather, the last stage inside the level render.
     *
     * <p>NOT {@code AFTER_LEVEL} and NOT the event's matrices, both read from Forge 52's bytecode.
     * {@code AFTER_LEVEL} is dispatched from GameRenderer with GameRenderer's own pose (the view
     * bobbing, near identity), so boxes drawn with it land unrotated, off screen: nothing shows.
     * The LevelRenderer stages pass the level's identity pose as {@code getPoseStack()} and the
     * view rotation in the PROJECTION slot. What is guaranteed at a LevelRenderer stage is what
     * vanilla's own debug renderers rely on: the model-view already holds the camera rotation.
     */
    private static void onRenderLevel(RenderLevelStageEvent event) {
        if (event.getStage() == RenderLevelStageEvent.Stage.AFTER_WEATHER) {
            XRayRenderer.render(new Matrix4f(RenderSystem.getModelViewMatrix()),
                    event.getCamera().getPosition());
        }
    }

    /** Leaving a world must drop the highlight, or it would reappear over the next one. */
    private static void onLoggingOut(ClientPlayerNetworkEvent.LoggingOut event) {
        ScanHighlight.clearAll();
    }

    public static void onHighlight(ScanHighlightPayload payload) {
        Minecraft client = Minecraft.getInstance();
        if (client.level != null) {
            ScanHighlight.accept(payload, client.level.getGameTime(), client.level.dimension());
        }
    }

    public static void onVolume(ScanVolumePayload payload) {
        Minecraft client = Minecraft.getInstance();
        if (client.level != null) {
            ScanHighlight.acceptVolume(payload, client.level.getGameTime(), client.level.dimension());
        }
    }
}
