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
package com.chillpavz.oredetectorreborn.menu;

import net.minecraft.world.Container;
import net.minecraft.world.inventory.Slot;

/** A menu slot. From 26.4 every slot names its section; ours match vanilla's brewing stand and grindstone. */
public class ModSlot extends Slot {
    public ModSlot(Container container, int index, int x, int y, SlotRole role) {
        super(container, index, x, y, section(role));
    }

    private static Slot.Section section(SlotRole role) {
        return switch (role) {
            case INPUT -> Slot.Section.INPUT;
            case RESULT -> Slot.Section.RESULT;
            case FUEL -> Slot.Section.FUEL;
            case INVENTORY -> Slot.Section.INVENTORY;
            case HOTBAR -> Slot.Section.HOTBAR;
        };
    }
}
