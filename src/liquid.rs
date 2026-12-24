// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! Crushed Ore and Attunement Liquid: one item each, whose ore is a component. Pouring a bottle
//! (main hand) into the detector (off hand) is a hold, as long as the liquid that goes in.
use mod_api::{
    ClientHost, Component, EquipmentSlot, Hand, Host, HostSide, Identifier, ItemNameEvent,
    ItemPart, ItemStack, LivingEntityUseItemFinishEvent, LivingEntityUseItemStartEvent, LivingRef,
    PlayerRef, SoundSource, Tag, UseAnimation, UseAnimationV2Event, UseDurationEvent,
};

use crate::tank::{OreTank, Tank};
use crate::{DETECTOR, ores, settings, words};

pub const DUST: &str = "ore_detector_reborn:crushed_ore";
pub const LIQUID: &str = "ore_detector_reborn:attunement_liquid";
/// The off hand's place among the inventory's slots.
const OFF_HAND_SLOT: u32 = 40;

/// Which ore a stack of dust or liquid carries: a bare name, `iron`.
pub struct OreType;

impl OreType {
    pub const ID: &str = "ore_detector_reborn:ore_type";
}

impl Component for OreType {
    type Value = String;

    fn id(&self) -> &str {
        Self::ID
    }

    fn decode(&self, value: &Tag) -> Option<String> {
        match value {
            Tag::String(ore) => Some(ore.to_string_lossy()),
            _ => None,
        }
    }

    fn encode(&self, ore: String) -> Tag {
        Tag::String(ore.as_str().into())
    }
}

/// `count` of `item`, dust or liquid, of one ore.
pub fn stack_of(host: &dyn Host, item: &str, ore: &str, count: u32) -> Option<ItemStack> {
    let mut stack = ItemStack::new(host.item_key(&Identifier::parse(item).ok()?)?, count)?;
    stack.set(&OreType, ore.into()).ok()?;
    Some(stack)
}

/// How long moving this much liquid takes, in or out. The smallest bottles still take a moment.
pub fn flow_ticks(millibuckets: u32) -> i32 {
    const LEAST: u32 = 6;
    const FULL_BOTTLE: u32 = 32;
    let ticks = LEAST + millibuckets * (FULL_BOTTLE - LEAST) / 165;
    settings::POUR_SPEED.at_speed(ticks as i32)
}

pub struct Dust;

#[mod_api::horizon_mod]
impl ItemPart for Dust {
    fn item_name(&self, _: &dyn Host, event: &mut ItemNameEvent<'_>) {
        if let Some(ore) = event.stack.get(&OreType) {
            *event.name = Some(words::stack_name("crushed_ore", &ore, "Dust"));
        }
    }
}

pub struct Liquid;

#[mod_api::horizon_mod]
impl ItemPart for Liquid {
    fn item_name(&self, _: &dyn Host, event: &mut ItemNameEvent<'_>) {
        if let Some(ore) = event.stack.get(&OreType) {
            *event.name = Some(words::stack_name("attunement_liquid", &ore, "Attunement Liquid"));
        }
    }

    /// Answered from the bottle alone. `start` sets the real time, or refuses.
    fn use_duration(&self, _: &dyn Host, event: &mut UseDurationEvent<'_>) {
        if let Some(ore) = event.stack.get(&OreType) {
            event.duration = flow_ticks(ores::bottle_of(&ore));
        }
    }

    fn use_animation_v2(&self, _: &dyn Host, event: &mut UseAnimationV2Event<'_>) {
        *event.animation = UseAnimation::Bow;
    }
}

/// A pour the player could make now: the detector in the off hand, its tank, the bottle's ore and
/// how much of the bottle would go in.
struct Pour {
    detector: ItemStack,
    tank: Tank,
    ore: String,
    amount: u32,
}

fn pour_into(host: &dyn Host, player: PlayerRef, bottle: &ItemStack) -> Option<Pour> {
    let ore = bottle.get(&OreType)?;
    let detector = LivingRef::new(player.entity()).equipment(host, EquipmentSlot::OffHand)?;
    if detector.item().id(host) != DETECTOR {
        return None;
    }
    let tank = detector.get(&OreTank).unwrap_or_default();
    let amount = tank.accepts(&ore, ores::bottle_of(&ore));
    (amount > 0).then_some(Pour { detector, tank, ore, amount })
}

fn is_bottle(host: &dyn Host, stack: &ItemStack, user: Option<i32>, hand: Hand) -> bool {
    user.is_none() && hand == Hand::Main && stack.item().id(host) == LIQUID
}

fn own_player(host: &dyn ClientHost) -> Option<PlayerRef> {
    host.local_player()
}

/// Set how long this pour takes, or don't start one that would put nothing in.
pub fn start(host: HostSide<'_>, event: &mut LivingEntityUseItemStartEvent<'_>) {
    let (host, player): (&dyn Host, _) = match &host {
        HostSide::Server(host) => (&**host, host.players().acting_player()),
        HostSide::Client(host) => (&**host, own_player(&**host)),
    };
    if event.entity.is_some() || event.stack.item().id(host) != LIQUID {
        return;
    }
    let pour = player.filter(|_| event.hand == Hand::Main);
    match pour.and_then(|player| pour_into(host, player, event.stack)) {
        Some(pour) => event.duration = flow_ticks(pour.amount),
        None => event.cancelled = true,
    }
}

/// The whole bottle is used even when only part of it fits.
pub fn finish(host: HostSide<'_>, event: &mut LivingEntityUseItemFinishEvent<'_>) {
    let empty = |host: &dyn Host| {
        let bottle = Identifier::parse("minecraft:glass_bottle").ok()?;
        Some(ItemStack::of(host.item_key(&bottle)?))
    };
    match host {
        HostSide::Client(host) => {
            let host: &dyn ClientHost = host;
            if is_bottle(host, event.stack, event.entity, event.hand)
                && own_player(host).is_some_and(|p| pour_into(host, p, event.stack).is_some())
            {
                *event.result = event.stack.clone().shrink(1).or_else(|| empty(host));
            }
        }
        HostSide::Server(host) => {
            if !is_bottle(host, event.stack, event.entity, event.hand) {
                return;
            }
            let Some(player) = host.players().acting_player() else {
                return;
            };
            let Some(mut pour) = pour_into(host, player, event.stack) else {
                return;
            };
            pour.tank.pour(&pour.ore, pour.amount);
            // The bottle is only used up once the tank has taken it.
            if pour.detector.set(&OreTank, pour.tank).is_err()
                || player.update_inventory_slot(host, OFF_HAND_SLOT, pour.detector).is_err()
            {
                eprintln!("ore_detector_reborn: the liquid could not be poured");
                return;
            }
            let glass = empty(host);
            *event.result = match event.stack.clone().shrink(1) {
                Some(left) => {
                    if let Some(glass) = glass
                        && let Err(refusal) = player.give_stack(host, glass)
                    {
                        eprintln!("ore_detector_reborn: no bottle given back: {refusal:?}");
                    }
                    Some(left)
                }
                None => glass,
            };
            if let (Some(level), Some(at)) = (player.level(host), player.entity().position(host)) {
                let sound = "minecraft:item.bottle.empty";
                level.play_sound(host, sound, at, SoundSource::Players, 0.8, 1.0);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_pour_takes_as_long_as_its_liquid() {
        assert_eq!([165, 90, 45, 25, 12, 1].map(flow_ticks), [32, 20, 13, 9, 7, 6]);
    }

    #[test]
    fn the_ore_survives_the_item() {
        assert_eq!(OreType.decode(&OreType.encode("iron".into())).as_deref(), Some("iron"));
        assert_eq!(OreType.decode(&Tag::Int(1)), None);
    }
}
