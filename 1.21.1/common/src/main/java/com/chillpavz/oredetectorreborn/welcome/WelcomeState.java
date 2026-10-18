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
package com.chillpavz.oredetectorreborn.welcome;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import com.chillpavz.oredetectorreborn.Constants;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.util.datafix.DataFixTypes;
import net.minecraft.world.level.saveddata.SavedData;

/**
 * Which players have already been shown the welcome message, and for which version of it.
 *
 * <p>Kept as world saved data rather than on the player, because there is no cross-loader way to
 * attach persistent data to a player without a mixin or a loader-specific attachment API. It also
 * gives the right behaviour for free: the notice explains what changed in THIS world.
 *
 * <p>The stored value is a message version, not a boolean, so bumping
 * {@link WelcomeMessage#VERSION} shows the notice again to everyone. That is what makes it an
 * update notice and not only a first-install one.
 */
public class WelcomeState extends SavedData {

    /** The saved data file name. Same name as on 1.21.11, so an upgraded world keeps it. */
    public static final String NAME = Constants.MOD_ID + "_welcome";

    public static final SavedData.Factory<WelcomeState> FACTORY =
            new SavedData.Factory<>(WelcomeState::new, WelcomeState::load, DataFixTypes.LEVEL);

    private final Map<UUID, Integer> seen = new HashMap<>();

    // The map is written straight into the data tag, one "<uuid>": version entry each. That is
    // exactly what 1.21.11's codec (an unbounded map of UUID strings to ints) reads, so a world
    // carried up from 1.21.1 does not show the notice again to everyone who has seen it.
    private static WelcomeState load(CompoundTag tag, HolderLookup.Provider registries) {
        WelcomeState state = new WelcomeState();
        for (String key : tag.getAllKeys()) {
            if (!tag.contains(key, Tag.TAG_INT)) {
                continue;
            }
            try {
                state.seen.put(UUID.fromString(key), tag.getInt(key));
            } catch (IllegalArgumentException ignored) {
                // Not a UUID, so nothing this class wrote. Skip it rather than fail the whole load.
            }
        }
        return state;
    }

    @Override
    public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
        seen.forEach((player, version) -> tag.putInt(player.toString(), version));
        return tag;
    }

    /**
     * Records that this player has now seen the current message.
     *
     * @return true if they had NOT seen this version before, i.e. the message should be shown
     */
    public boolean markSeen(UUID player, int version) {
        Integer previous = seen.get(player);
        if (previous != null && previous >= version) {
            return false;
        }
        seen.put(player, version);
        setDirty();
        return true;
    }
}
