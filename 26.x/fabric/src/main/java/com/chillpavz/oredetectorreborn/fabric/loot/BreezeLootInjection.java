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
package com.chillpavz.oredetectorreborn.fabric.loot;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

import com.chillpavz.oredetectorreborn.Constants;
import com.chillpavz.oredetectorreborn.loot.LootInjections;
import net.fabricmc.fabric.api.loot.v3.LootTableEvents;
import net.minecraft.core.Holder;
import net.minecraft.core.HolderLookup;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.storage.loot.LootPool;
import net.minecraft.world.level.storage.loot.LootTable;
import net.minecraft.world.level.storage.loot.entries.LootPoolEntryContainer;
import net.minecraft.world.level.storage.loot.entries.NestedLootTable;

/**
 * Adds the mod's Trial Chamber materials to vanilla loot, the Fabric way.
 *
 * <p>Each injection is a single extra pool holding one reference to one of our own loot tables, so
 * the drop chance and the stack size live in that table's JSON rather than in this file. NeoForge
 * rolls the very same tables through {@code neoforge:add_table}, which is what keeps the two
 * loaders honest with each other. See {@link LootInjections}.
 *
 * <p>{@code NestedLootTable.lootTableReference} takes the table's key up to 26.2 and a holder from
 * 26.3, and its return type changed with it, so one jar for every 26.x version cannot name it
 * directly. It is found once by its one parameter, and the holder (when wanted) comes from the
 * lookup the table itself is being decoded with, so it binds to our table once the loot registry
 * finishes loading, exactly as a JSON reference would. If it cannot be found, nothing is injected
 * and one line is logged.
 */
public final class BreezeLootInjection {

    private static Method reference;
    private static boolean resolved;

    private BreezeLootInjection() {
    }

    public static void register() {
        LootTableEvents.MODIFY.register((key, tableBuilder, source, registries) -> {
            ResourceKey<LootTable> ours = LootInjections.TABLES.get(key);
            if (ours != null) {
                LootPoolEntryContainer.Builder<?> entry = reference(ours, registries);
                if (entry != null) {
                    tableBuilder.withPool(LootPool.lootPool().add(entry));
                }
            }
        });
    }

    private static LootPoolEntryContainer.Builder<?> reference(ResourceKey<LootTable> ours,
                                                              HolderLookup.Provider registries) {
        if (!resolved) {
            resolve();
        }
        if (reference == null) {
            return null;
        }
        try {
            Class<?> param = reference.getParameterTypes()[0];
            Object argument = param == ResourceKey.class ? ours : registries.getOrThrow(ours);
            return (LootPoolEntryContainer.Builder<?>) reference.invoke(null, argument);
        } catch (ReflectiveOperationException | RuntimeException failure) {
            Constants.LOG.error("Could not add {} to vanilla loot, so it will not drop there.", ours, failure);
            return null;
        }
    }

    private static synchronized void resolve() {
        if (resolved) {
            return;
        }
        for (Method method : NestedLootTable.class.getMethods()) {
            Class<?>[] params = method.getParameterTypes();
            if (method.getName().equals("lootTableReference") && Modifier.isStatic(method.getModifiers())
                    && params.length == 1 && (params[0] == ResourceKey.class || params[0] == Holder.class)
                    && LootPoolEntryContainer.Builder.class.isAssignableFrom(method.getReturnType())) {
                reference = method;
                break;
            }
        }
        if (reference == null) {
            Constants.LOG.error("Found no loot table reference this mod knows how to build on this Minecraft "
                    + "version, so the Trial Chamber materials will not be added to vanilla loot.");
        }
        resolved = true;
    }
}
