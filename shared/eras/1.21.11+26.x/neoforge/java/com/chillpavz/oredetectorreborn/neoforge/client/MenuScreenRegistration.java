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
import com.chillpavz.oredetectorreborn.registry.ModMenus;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.client.event.RegisterMenuScreensEvent;

/** The mod's menu screens, up to 26.3: NeoForge's RegisterMenuScreensEvent, a MOD bus event. */
public final class MenuScreenRegistration {
    private MenuScreenRegistration() {
    }

    public static void listen(IEventBus modBus) {
        modBus.addListener(MenuScreenRegistration::onRegisterScreens);
    }

    private static void onRegisterScreens(RegisterMenuScreensEvent event) {
        event.register(ModMenus.RESONANCE_CHAMBER, ResonanceChamberScreen::new);
        event.register(ModMenus.GRIND, GrindScreen::new);

        // Iris leaves the filled box pipeline unmapped, so without this the highlight loses its
        // fill the moment a shaderpack is on. Its own loader modules use this same API.
        ShaderCompat.registerFilledBoxPipeline();
    }
}
