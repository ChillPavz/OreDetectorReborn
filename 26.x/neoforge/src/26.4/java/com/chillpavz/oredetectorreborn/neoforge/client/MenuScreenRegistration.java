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
package com.chillpavz.oredetectorreborn.neoforge.client;

import com.chillpavz.oredetectorreborn.client.GrindScreen;
import com.chillpavz.oredetectorreborn.client.ResonanceChamberScreen;
import com.chillpavz.oredetectorreborn.client.ShaderCompat;
import com.chillpavz.oredetectorreborn.menu.GrindMenu;
import com.chillpavz.oredetectorreborn.menu.ResonanceChamberMenu;
import com.chillpavz.oredetectorreborn.registry.ModMenus;
import net.minecraft.client.core.registries.ClientRegistries;
import net.minecraft.client.gui.screens.MenuScreens;
import net.minecraft.core.registries.BuiltInRegistries;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.RegisterEvent;

/**
 * The mod's menu screens, 26.4: menu screens are a client registry, filled through the ordinary
 * RegisterEvent and keyed by the menu type's id, as vanilla's own MenuScreens.register keys them.
 * NeoForge's 26.4 betas renamed their helper for this (DeferredClientRegister, then
 * DependentDeferredRegister); RegisterEvent is the layer both sit on.
 */
public final class MenuScreenRegistration {
    private MenuScreenRegistration() {
    }

    public static void listen(IEventBus modBus) {
        modBus.addListener(MenuScreenRegistration::onRegister);
    }

    private static void onRegister(RegisterEvent event) {
        if (!event.getRegistryKey().equals(ClientRegistries.MENU_SCREEN)) {
            return;
        }
        event.register(ClientRegistries.MENU_SCREEN, helper -> {
            helper.register(BuiltInRegistries.MENU.getKey(ModMenus.RESONANCE_CHAMBER),
                    (MenuScreens.ScreenConstructor<ResonanceChamberMenu, ResonanceChamberScreen>) ResonanceChamberScreen::new);
            helper.register(BuiltInRegistries.MENU.getKey(ModMenus.GRIND),
                    (MenuScreens.ScreenConstructor<GrindMenu, GrindScreen>) GrindScreen::new);
        });

        // On 26.4 Iris's pipeline is not a named field any more, so this logs once and the
        // highlight keeps its outline under a shaderpack.
        ShaderCompat.registerFilledBoxPipeline();
    }
}
