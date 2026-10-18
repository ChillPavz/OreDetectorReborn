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
package com.chillpavz.oredetectorreborn.forge;

import com.chillpavz.oredetectorreborn.Constants;
import com.chillpavz.oredetectorreborn.forge.config.OreDetectorConfigData;
import com.chillpavz.oredetectorreborn.forge.loot.AddTableModifier;
import com.chillpavz.oredetectorreborn.item.OreGrindingInteraction;
import com.chillpavz.oredetectorreborn.network.ModNetworking;
import com.chillpavz.oredetectorreborn.network.ScanHighlightPayload;
import com.chillpavz.oredetectorreborn.network.ScanVolumePayload;
import com.chillpavz.oredetectorreborn.registry.ModBlockEntities;
import com.chillpavz.oredetectorreborn.registry.ModBlocks;
import com.chillpavz.oredetectorreborn.registry.ModCreativeTabs;
import com.chillpavz.oredetectorreborn.registry.ModDataComponents;
import com.chillpavz.oredetectorreborn.registry.ModItems;
import com.chillpavz.oredetectorreborn.registry.ModMenus;
import com.chillpavz.oredetectorreborn.registry.ModSounds;
import com.chillpavz.oredetectorreborn.welcome.WelcomeMessage;
import me.shedaniel.autoconfig.AutoConfig;
import me.shedaniel.autoconfig.ConfigHolder;
import me.shedaniel.autoconfig.serializer.GsonConfigSerializer;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.ItemStack;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.event.BuildCreativeModeTabContentsEvent;
import net.minecraftforge.event.entity.player.PlayerEvent;
import net.minecraftforge.event.entity.player.PlayerInteractEvent;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;
import net.minecraftforge.fml.loading.FMLEnvironment;
import net.minecraftforge.network.Channel;
import net.minecraftforge.network.ChannelBuilder;
import net.minecraftforge.network.PacketDistributor;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegisterEvent;

/**
 * Forge entrypoint.
 *
 * <p>Forge 52 (1.21.1) is on EventBus 6: the mod bus is an {@link IEventBus} from
 * {@link FMLJavaModLoadingContext}, game events go on {@link MinecraftForge#EVENT_BUS}, and a
 * listener cancels with {@code setCanceled}. Tell the two buses apart by whether the event
 * implements {@code IModBusEvent}; the wrong bus fails silently. Note that
 * {@code BuildCreativeModeTabContentsEvent} is a MOD bus event here (it moved to the game bus
 * later). Listeners are method references: EventBus 6 reads the event type off the listener.
 */
@Mod(Constants.MOD_ID)
public class OreDetectorForge {

    /** The one channel both payloads ride on. Clientbound only; nothing is sent to the server. */
    private static final Channel<net.minecraft.network.protocol.common.custom.CustomPacketPayload> CHANNEL =
            ChannelBuilder.named(ResourceLocation.fromNamespaceAndPath(Constants.MOD_ID, "main"))
                    .networkProtocolVersion(1)
                    // The payloads are only ever sent to a client that has the mod, so a client
                    // without it can still join (and simply gets no highlight).
                    .optional()
                    .payloadChannel()
                    .play()
                    .clientbound()
                    .add(ScanHighlightPayload.TYPE, ScanHighlightPayload.STREAM_CODEC, (payload, context) -> {
                        context.enqueueWork(() -> {
                            if (FMLEnvironment.dist == Dist.CLIENT) {
                                com.chillpavz.oredetectorreborn.forge.client.OreDetectorForgeClient.onHighlight(payload);
                            }
                        });
                        context.setPacketHandled(true);
                    })
                    .add(ScanVolumePayload.TYPE, ScanVolumePayload.STREAM_CODEC, (payload, context) -> {
                        context.enqueueWork(() -> {
                            if (FMLEnvironment.dist == Dist.CLIENT) {
                                com.chillpavz.oredetectorreborn.forge.client.OreDetectorForgeClient.onVolume(payload);
                            }
                        });
                        context.setPacketHandled(true);
                    })
                    .build();

    public OreDetectorForge() {
        // Load config first so items pick up the durability multiplier when they are created.
        AutoConfig.register(OreDetectorConfigData.class, GsonConfigSerializer::new);
        ConfigHolder<OreDetectorConfigData> config = AutoConfig.getConfigHolder(OreDetectorConfigData.class);
        config.getConfig().applyToRuntime();
        config.registerSaveListener((holder, data) -> {
            data.applyToRuntime();
            return InteractionResult.SUCCESS;
        });

        IEventBus modBus = FMLJavaModLoadingContext.get().getModEventBus();
        modBus.addListener(OreDetectorForge::onRegister);
        // A MOD bus event at Forge 52.
        modBus.addListener(OreDetectorForge::onBuildTabContents);

        // Game-bus events.
        MinecraftForge.EVENT_BUS.addListener(OreDetectorForge::onPlayerLoggedIn);
        MinecraftForge.EVENT_BUS.addListener(OreDetectorForge::onRightClickBlock);

        ModNetworking.setSender((player, payload) -> CHANNEL.send(payload, PacketDistributor.PLAYER.with(player)));

        // Client-only: the screen and render classes must never be loaded on a dedicated server,
        // so the references live behind this guard in their own class. FMLEnvironment.dist is a
        // FIELD on classic Forge.
        if (FMLEnvironment.dist == Dist.CLIENT) {
            com.chillpavz.oredetectorreborn.forge.client.OreDetectorForgeClient.register(modBus);
        }
    }

    private static void onRegister(RegisterEvent event) {
        event.register(Registries.DATA_COMPONENT_TYPE,
                helper -> ModDataComponents.COMPONENTS.forEach(helper::register));
        event.register(Registries.SOUND_EVENT, helper -> ModSounds.SOUND_EVENTS.forEach(helper::register));
        event.register(Registries.BLOCK, helper -> ModBlocks.BLOCKS.forEach(helper::register));
        event.register(Registries.BLOCK_ENTITY_TYPE,
                helper -> ModBlockEntities.BLOCK_ENTITIES.forEach(helper::register));
        event.register(Registries.MENU, helper -> ModMenus.MENUS.forEach(helper::register));
        event.register(Registries.ITEM, helper -> {
            ModItems.ITEMS.forEach(helper::register);
            ModBlocks.BLOCK_ITEMS.forEach(helper::register);
        });
        event.register(Registries.CREATIVE_MODE_TAB, helper -> helper.register(ModCreativeTabs.KEY, ModCreativeTabs.MAIN));
        // Forge has no built-in add_table modifier (NeoForge does), so the mod carries its own.
        event.register(ForgeRegistries.Keys.GLOBAL_LOOT_MODIFIER_SERIALIZERS,
                helper -> helper.register(ResourceLocation.fromNamespaceAndPath(Constants.MOD_ID, "add_table"), AddTableModifier.CODEC));
    }

    private static void onPlayerLoggedIn(PlayerEvent.PlayerLoggedInEvent event) {
        if (event.getEntity() instanceof net.minecraft.server.level.ServerPlayer player) {
            WelcomeMessage.showIfNew(player);
        }
    }

    /** Cancels only on a real grind, and hands its result back through setCancellationResult. */
    private static void onRightClickBlock(PlayerInteractEvent.RightClickBlock event) {
        InteractionResult result = OreGrindingInteraction.tryOpenGrinder(
                event.getLevel(), event.getEntity(), event.getHand(), event.getPos());
        if (result != InteractionResult.PASS) {
            event.setCancellationResult(result);
            event.setCanceled(true);
        }
    }

    private static void onBuildTabContents(BuildCreativeModeTabContentsEvent event) {
        if (event.getTabKey() == ModCreativeTabs.KEY) {
            ModItems.ITEMS.values().forEach(item -> ModItems.creativeStacks(item).forEach(stack ->
                    event.accept(stack, CreativeModeTab.TabVisibility.PARENT_AND_SEARCH_TABS)));
            ModBlocks.BLOCK_ITEMS.values().forEach(item ->
                    event.accept(new ItemStack(item), CreativeModeTab.TabVisibility.PARENT_AND_SEARCH_TABS));
        }
    }
}
