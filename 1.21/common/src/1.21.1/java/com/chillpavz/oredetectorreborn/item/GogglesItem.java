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
package com.chillpavz.oredetectorreborn.item;

import java.util.List;

import com.chillpavz.oredetectorreborn.Constants;
import com.chillpavz.oredetectorreborn.client.ClientClock;
import com.chillpavz.oredetectorreborn.client.ShaderCompat;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.core.Holder;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Equipable;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.level.Level;

/**
 * The goggles. Worn on the head, and the thing that turns a scan's numbers into something you can
 * look at.
 *
 * <p>The item itself holds no behaviour beyond its tooltip: the detector wears them down and
 * stamps their strain, and the client draws the highlight. This class exists so the wearer can
 * see the strain bleeding off rather than having to guess when the goggles will work again.
 *
 * <p>1.21.1 has no equippable component, so the head slot comes from {@link Equipable}: it puts
 * the goggles in the helmet slot on use, on shift-click and from a dispenser. Worn, a non-armour
 * item is drawn by the head layer through its model's {@code head} display.
 */
public class GogglesItem extends Item implements Equipable {

    public GogglesItem(Properties properties) {
        super(properties);
    }

    /**
     * Keeps the anvil's prior-work penalty off this item; see {@link RepairCosts}. Without it the
     * Breeze Shard repair loop this item is designed around dies at the seventh anvil visit.
     */
    @Override
    public void inventoryTick(ItemStack stack, Level level, net.minecraft.world.entity.Entity entity,
                              int slotId, boolean isSelected) {
        super.inventoryTick(stack, level, entity, slotId, isSelected);
        // Server only, as on later versions where this hook is server-side by signature.
        if (!level.isClientSide()) {
            RepairCosts.clear(stack);
        }
    }

    @Override
    public EquipmentSlot getEquipmentSlot() {
        return EquipmentSlot.HEAD;
    }

    @Override
    public Holder<SoundEvent> getEquipSound() {
        return SoundEvents.ARMOR_EQUIP_LEATHER;
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        return swapWithEquipmentSlot(this, level, player, hand);
    }

    /** The Breeze Shard repairs the goggles in an anvil. */
    @Override
    public boolean isValidRepairItem(ItemStack stack, ItemStack repairCandidate) {
        return repairCandidate.is(com.chillpavz.oredetectorreborn.registry.ModItems.BREEZE_SHARD);
    }

    @Override
    public void appendHoverText(ItemStack stack, TooltipContext context, List<Component> tooltip,
                                TooltipFlag flag) {
        java.util.function.Consumer<Component> adder = tooltip::add;
        adder.accept(Component.translatable("tooltip." + Constants.MOD_ID + ".goggles")
                .withStyle(ChatFormatting.GRAY));

        // A shaderpack stops the highlight drawing through terrain, and there is no way to tell
        // from in game that this is the reason rather than the goggles being broken.
        if (ShaderCompat.shaderPackInUse()) {
            adder.accept(Component.translatable("tooltip." + Constants.MOD_ID + ".goggles_shaders")
                    .withStyle(ChatFormatting.GOLD));
        }

        long now = ClientClock.gameTime();
        Strain strain = Strain.of(stack);
        int current = strain.currentAt(now);
        if (current <= 0) {
            adder.accept(Component.translatable("tooltip." + Constants.MOD_ID + ".strain_rested")
                    .withStyle(ChatFormatting.DARK_GRAY));
            return;
        }
        // Amber while it only degrades the picture, red once the goggles will refuse to fire.
        ChatFormatting colour = current >= Strain.MAX ? ChatFormatting.RED : ChatFormatting.GOLD;
        adder.accept(Component.translatable("tooltip." + Constants.MOD_ID + ".strain",
                current, Strain.MAX).withStyle(colour));
    }
}
