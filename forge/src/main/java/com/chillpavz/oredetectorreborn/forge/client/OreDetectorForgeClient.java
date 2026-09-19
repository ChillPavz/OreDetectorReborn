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
import com.chillpavz.oredetectorreborn.client.ResonanceChamberScreen;
import com.chillpavz.oredetectorreborn.client.ScanHighlight;
import com.chillpavz.oredetectorreborn.client.ShaderCompat;
import com.chillpavz.oredetectorreborn.forge.config.OreDetectorConfigData;
import com.chillpavz.oredetectorreborn.network.ScanHighlightPayload;
import com.chillpavz.oredetectorreborn.network.ScanVolumePayload;
import com.chillpavz.oredetectorreborn.registry.ModMenus;
import me.shedaniel.autoconfig.AutoConfigClient;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.MenuScreens;
import net.minecraftforge.client.ConfigScreenHandler;
import net.minecraftforge.client.event.ClientPlayerNetworkEvent;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.eventbus.api.bus.BusGroup;
import net.minecraftforge.fml.ModLoadingContext;
import net.minecraftforge.fml.event.lifecycle.FMLClientSetupEvent;

/** Client-only hooks for Forge. Never loaded on a dedicated server (see the Dist guard). */
public final class OreDetectorForgeClient {

    private OreDetectorForgeClient() {
    }

    public static void register(BusGroup modBus) {
        ModLoadingContext.get().registerExtensionPoint(ConfigScreenHandler.ConfigScreenFactory.class,
                () -> new ConfigScreenHandler.ConfigScreenFactory(
                        parent -> AutoConfigClient.getConfigScreen(OreDetectorConfigData.class, parent).get()));

        // MenuScreens.register is private in vanilla; Forge's own access transformer opens it. It
        // must run on the main thread, hence enqueueWork.
        FMLClientSetupEvent.getBus(modBus).addListener(event -> event.enqueueWork(() -> {
            MenuScreens.register(ModMenus.RESONANCE_CHAMBER, ResonanceChamberScreen::new);
            MenuScreens.register(ModMenus.GRIND, GrindScreen::new);
            // Iris leaves the filled box pipeline unmapped, so without this the highlight loses its
            // fill the moment a shaderpack is on.
            ShaderCompat.registerFilledBoxPipeline();
        }));

        // ClientTickEvent.Post fires at the tail of Minecraft.tick(), which vanilla already runs
        // inside a gizmo collector, so the highlight can be emitted from here.
        TickEvent.ClientTickEvent.Post.BUS.addListener(event -> {
            Minecraft client = Minecraft.getInstance();
            if (client.level == null || client.player == null) {
                ScanHighlight.clearAll();
                return;
            }
            ClientClock.set(client.level.getGameTime());
            ShaderCompat.refresh();
            ScanHighlight.tick(client.level.getGameTime(), client.player, client.level.dimension());
        });

        // Leaving a world must drop the highlight, or it would reappear over the next one.
        ClientPlayerNetworkEvent.LoggingOut.BUS.addListener(event -> ScanHighlight.clearAll());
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
