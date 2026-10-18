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

import java.util.List;

import com.chillpavz.oredetectorreborn.Constants;
import com.chillpavz.oredetectorreborn.registry.ModDataComponents;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;

/**
 * Which texture a Crushed Ore or Attunement Liquid stack shows, as an item model predicate.
 *
 * <p>1.21.1 has no item model definitions, so the per-ore texture cannot be a select on the
 * {@code ore_type} component. Instead each loader registers {@link #PROPERTY} for both items,
 * returning {@link #valueOf}, and the item models list one override per ore at the matching
 * threshold. Vanilla clamps a predicate to 0..1, so the steps are 1/64: exact in a float, and in
 * the JSON.
 *
 * <p>{@link #ORDER} is the one place the ore order lives. The item model JSON is generated from it
 * and an audit checks the two agree; an ore added here without its override, or the other way
 * round, silently shows the fallback texture.
 */
public final class OreModelIndex {

    /** The predicate both items register. */
    public static final ResourceLocation PROPERTY =
            ResourceLocation.fromNamespaceAndPath(Constants.MOD_ID, "ore");

    /** Every ore with a texture, in override order. Append only: the index is the threshold. */
    public static final List<String> ORDER = List.of(
            "coal", "copper", "lapis", "iron", "gold", "quartz", "amethyst", "diamond", "emerald",
            "netherite", "redstone", "zinc", "tin", "uraninite");

    public static final float STEP = 1.0F / 64.0F;

    private OreModelIndex() {
    }

    /** The predicate value for a stack: (index + 1) steps, or 0 for no or an unknown ore. */
    public static float valueOf(ItemStack stack) {
        String ore = stack.get(ModDataComponents.ORE_TYPE);
        int index = ore == null ? -1 : ORDER.indexOf(ore);
        return index < 0 ? 0.0F : (index + 1) * STEP;
    }
}
