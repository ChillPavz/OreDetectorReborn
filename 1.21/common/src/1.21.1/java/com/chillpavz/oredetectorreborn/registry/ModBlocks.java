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
package com.chillpavz.oredetectorreborn.registry;

import java.util.LinkedHashMap;
import java.util.Map;

import com.chillpavz.oredetectorreborn.Constants;
import com.chillpavz.oredetectorreborn.block.NullifiedCauldronBlock;
import com.chillpavz.oredetectorreborn.block.ResonanceChamberBlock;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.SoundType;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.material.MapColor;

/**
 * The mod's blocks and their paired BlockItems. Each loader module registers these maps.
 */
public final class ModBlocks {

    public static final Map<ResourceLocation, Block> BLOCKS = new LinkedHashMap<>();
    public static final Map<ResourceLocation, Item> BLOCK_ITEMS = new LinkedHashMap<>();

    public static final Block RESONANCE_CHAMBER = register("resonance_chamber",
            BlockBehaviour.Properties.of()
                    .mapColor(MapColor.STONE)
                    .strength(0.5F)
                    .lightLevel(state -> 1)
                    .sound(SoundType.STONE)
                    .noOcclusion(),
            ResonanceChamberBlock::new);

    // Only ever created by draining a detector into a cauldron, so it has no BlockItem of its
    // own and never appears in the creative tab; breaking it returns the plain cauldron.
    public static final Block NULLIFIED_CAULDRON = registerNoItem("nullified_cauldron",
            BlockBehaviour.Properties.ofFullCopy(net.minecraft.world.level.block.Blocks.CAULDRON),
            NullifiedCauldronBlock::new);

    private ModBlocks() {
    }

    private static Block registerNoItem(String name, BlockBehaviour.Properties properties,
                                        java.util.function.Function<BlockBehaviour.Properties, Block> factory) {
        ResourceLocation id = ResourceLocation.fromNamespaceAndPath(Constants.MOD_ID, name);
        Block block = factory.apply(properties);
        BLOCKS.put(id, block);
        return block;
    }

    private static Block register(String name, BlockBehaviour.Properties properties,
                                  java.util.function.Function<BlockBehaviour.Properties, Block> factory) {
        ResourceLocation id = ResourceLocation.fromNamespaceAndPath(Constants.MOD_ID, name);
        // 1.21.1 has no Properties.setId; the id comes from registration alone.
        Block block = factory.apply(properties);
        BLOCKS.put(id, block);

        // A 1.21.1 BlockItem takes its name from the block (block.<ns>.<name>) by itself.
        BLOCK_ITEMS.put(id, new BlockItem(block, new Item.Properties()));
        return block;
    }

    /** Forces class initialization so the static fields populate the maps. */
    public static void bootstrap() {
    }
}
