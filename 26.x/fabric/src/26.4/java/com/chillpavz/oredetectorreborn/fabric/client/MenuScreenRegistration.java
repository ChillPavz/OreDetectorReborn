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

import com.chillpavz.oredetectorreborn.client.GrindScreen;
import com.chillpavz.oredetectorreborn.client.ResonanceChamberScreen;
import com.chillpavz.oredetectorreborn.registry.ModMenus;
import net.minecraft.client.core.registries.BuiltInClientRegistries;
import net.minecraft.client.gui.screens.MenuScreens;
import net.minecraft.core.WritableRegistry;

/**
 * The mod's menu screens, 26.4: menu screens are a client registry now, keyed by the menu type's id.
 * Fabric keeps the client registries open until every client initializer has run.
 */
final class MenuScreenRegistration {
    private MenuScreenRegistration() {
    }

    @SuppressWarnings("unchecked")
    static void register() {
        WritableRegistry<MenuScreens.ScreenConstructor<?, ?>> registry =
                (WritableRegistry<MenuScreens.ScreenConstructor<?, ?>>) BuiltInClientRegistries.MENU_SCREEN;
        MenuScreens.register(registry, ModMenus.RESONANCE_CHAMBER, ResonanceChamberScreen::new);
        MenuScreens.register(registry, ModMenus.GRIND, GrindScreen::new);
    }
}
