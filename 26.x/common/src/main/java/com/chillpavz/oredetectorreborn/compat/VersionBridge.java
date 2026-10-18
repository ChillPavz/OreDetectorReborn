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
package com.chillpavz.oredetectorreborn.compat;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.function.Function;

import com.chillpavz.oredetectorreborn.Constants;
import com.mojang.serialization.MapCodec;
import net.minecraft.core.Holder;
import net.minecraft.world.Containers;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.alchemy.Potion;
import net.minecraft.world.item.alchemy.Potions;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockBehaviour;

/**
 * The server-side calls whose shape changed somewhere between Minecraft 26.1 and 26.3.
 *
 * <p>One jar serves every 26.x version, and it is compiled against 26.1.2. A call compiled against
 * one version names that version's exact method or field type, so a member that changed type later
 * would fail to link the moment the class runs. The few that did change are looked up here at run
 * time instead, once, by what they do rather than by their exact descriptor:
 * <ul>
 *   <li>{@code Player.drop(ItemStack, boolean)} became {@code drop(ItemStack, boolean, Prediction)}
 *       at 26.3, declared on a superclass.</li>
 *   <li>{@code Potions.WATER} is a {@code Holder.Reference} at 26.1.x and a plain {@code Holder}
 *       from 26.2, which is a different field descriptor even though the source reads the same.</li>
 *   <li>Block codecs: up to 26.2 every block subclass must return one from {@code codec()}, built with
 *       {@code Block.simpleCodec}; 26.3 removed block codecs, {@code simpleCodec} with them.</li>
 * </ul>
 * If a lookup ever fails, the feature degrades (the item lands at the player's feet, the water
 * check says no) and one line is logged; the game carries on.
 */
public final class VersionBridge {

    private static Method drop;
    private static Object dropPrediction;
    private static boolean dropResolved;

    private static Potion water;
    private static boolean waterResolved;

    private VersionBridge() {
    }

    /**
     * Drops {@code stack} in front of the player, as vanilla does when a filled bucket or bottle does
     * not fit in the inventory. The thrown-by-hand flag is always false: the player did not throw it.
     */
    public static void drop(Player player, ItemStack stack) {
        if (!dropResolved) {
            resolveDrop(player.getClass());
        }
        if (drop != null) {
            try {
                if (dropPrediction == null) {
                    drop.invoke(player, stack, false);
                } else {
                    drop.invoke(player, stack, false, dropPrediction);
                }
                return;
            } catch (ReflectiveOperationException | RuntimeException failure) {
                Constants.LOG.error("Dropping an item for a player failed, so it is placed at their feet instead.",
                        failure);
                drop = null;
            }
        }
        Containers.dropItemStack(player.level(), player.getX(), player.getY(), player.getZ(), stack);
    }

    private static synchronized void resolveDrop(Class<?> playerClass) {
        if (dropResolved) {
            return;
        }
        for (Method method : playerClass.getMethods()) {
            Class<?>[] params = method.getParameterTypes();
            if (!method.getName().equals("drop") || Modifier.isStatic(method.getModifiers())
                    || params.length < 2 || params[0] != ItemStack.class || params[1] != boolean.class) {
                continue;
            }
            if (params.length == 2) {
                drop = method;
                dropPrediction = null;
                break;
            }
            // 26.3: the third argument says whether the client already predicted the drop. Vanilla
            // passes PREDICTED from the places this mod drops from (a block or item use).
            if (params.length == 3 && params[2].isEnum()) {
                Object predicted = enumConstant(params[2], "PREDICTED");
                if (predicted != null) {
                    drop = method;
                    dropPrediction = predicted;
                }
            }
        }
        if (drop == null) {
            Constants.LOG.warn("Found no Player.drop this mod knows how to call on this Minecraft version, so "
                    + "items that do not fit in the inventory are placed at the player's feet instead.");
        }
        dropResolved = true;
    }

    private static Object enumConstant(Class<?> type, String name) {
        for (Object constant : type.getEnumConstants()) {
            if (((Enum<?>) constant).name().equals(name)) {
                return constant;
            }
        }
        return null;
    }

    /** True when {@code potion} is vanilla's water, the base every Attunement Liquid is brewed from. */
    public static boolean isWater(Holder<Potion> potion) {
        if (!waterResolved) {
            resolveWater();
        }
        return water != null && potion.value() == water;
    }

    private static synchronized void resolveWater() {
        if (waterResolved) {
            return;
        }
        try {
            Object holder = Potions.class.getField("WATER").get(null);
            water = (Potion) ((Holder<?>) holder).value();
        } catch (ReflectiveOperationException | RuntimeException failure) {
            Constants.LOG.error("Could not find vanilla's water potion, so the Resonance Chamber will not "
                    + "accept water bottles on this Minecraft version.", failure);
        }
        waterResolved = true;
    }

    /**
     * {@code Block.simpleCodec(factory)}, called by name. Only 26.1 and 26.2 ask a block for its codec;
     * 26.3 has none, so this is never reached there. Returns null if the lookup fails.
     */
    @SuppressWarnings("unchecked")
    public static <B extends Block> MapCodec<B> blockCodec(Function<BlockBehaviour.Properties, B> factory) {
        try {
            return (MapCodec<B>) Block.class.getMethod("simpleCodec", Function.class).invoke(null, factory);
        } catch (ReflectiveOperationException | RuntimeException failure) {
            Constants.LOG.error("Could not build a block codec on this Minecraft version.", failure);
            return null;
        }
    }
}
