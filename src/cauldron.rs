// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! Draining the detector into a cauldron: a hold, one ore at a time, the smallest charge first. The
//! liquid forgets its ore on the way out, so one block holds any mix. A bucket empties that block,
//! and the full bucket is emptied into water or lava.
use std::sync::OnceLock;

use mod_api::{
    BlockEntityPart, BlockEntityUpdateTagEvent, BlockKey, BlockMetadata, BlockPart,
    BlockUpdateFlags, ClientHost, ClipBlock, ClipFluid, Compound, EquipmentSlot, Hand, Host,
    HostBlockStates, HostSide, Identifier, InteractionResult, ItemPart, ItemStack, LevelRef,
    LivingEntityUseItemFinishEvent, LivingEntityUseItemStartEvent, LivingRef, PlayerRef, Registrar,
    ServerHost, SoundSource, StateConstraint, Tag, TooltipEvent, UseItemEvent, UseItemOnEvent,
};

use crate::liquid::flow_ticks;
use crate::tank::{OreTank, Tank};
use crate::{DETECTOR, words};

const HOLDING: &str = "ore_detector_reborn:nullified_cauldron";
const EMPTY: &str = "minecraft:cauldron";
const FULL_BUCKET: &str = "ore_detector_reborn:nullified_bucket";
const BUCKET: &str = "minecraft:bucket";
const AMOUNT: &str = "Millibuckets";
/// A bucket.
const CAPACITY: u32 = 1000;
/// The block shows its contents in quarters.
const QUARTER: u32 = 250;

struct Blocks {
    empty: BlockKey,
    holding: BlockKey,
}

static BLOCKS: OnceLock<Blocks> = OnceLock::new();

pub fn register(registrar: &mut dyn Registrar) {
    let empty = registrar.block_key(EMPTY);
    let holding = registrar.block_key(HOLDING);
    let _ = BLOCKS.set(Blocks { empty, holding });
    let kind = registrar.block_entity_type(HOLDING).blocks(&[HOLDING]).build();
    if let Err(refusal) = registrar.block_entity_part(&kind, Cauldron) {
        eprintln!("ore_detector_reborn: cauldrons will not count exactly: {refusal:?}");
    }
    let bucket = registrar.item_key(FULL_BUCKET);
    registrar.item_part(bucket, FullBucket);
}

/// The quarter shown, 1 to 4. It rounds up, so a little shows, and a cauldron that looks full is
/// about to refuse.
fn quarter_of(amount: u32) -> u32 {
    amount.div_ceil(QUARTER).clamp(1, CAPACITY / QUARTER)
}

/// What the cauldron at `pos` holds, or None when there is none that takes the liquid.
fn amount_in(host: &dyn Host, level: LevelRef, pos: [i32; 3]) -> Option<u32> {
    let block = level.block(host, pos)?;
    match block.id(host).as_str() {
        EMPTY => return Some(0),
        HOLDING => {}
        _ => return None,
    }
    let saved = host.block_entity(level, pos).and_then(|entity| entity.data(host));
    if let Some(Tag::Int(amount)) = saved.as_ref().and_then(|data| data.get(&AMOUNT.into())) {
        return Some(u32::try_from(*amount).unwrap_or(0));
    }
    // One placed by a command has only its state.
    let state = level.block_state(host, pos)?;
    let states = host.block_states();
    let quarters = states.property((&state).into(), "level").ok()??.parse::<u32>().ok()?;
    Some(quarters * QUARTER)
}

fn fill(host: &mut dyn ServerHost, level: LevelRef, pos: [i32; 3], amount: u32) -> Option<()> {
    let quarter = StateConstraint::new("level", quarter_of(amount).to_string());
    let state = host.block_states().of(BLOCKS.get()?.holding, &[quarter]).ok()?;
    level.set_block(host, pos, state.into(), everybody()).ok()?;
    let data = Compound::from([(AMOUNT.into(), Tag::Int(amount as i32))]);
    host.block_entity(level, pos)?.merge_data(host, data).ok()?;
    Some(())
}

/// Tell the neighbours and the players.
fn everybody() -> BlockUpdateFlags {
    BlockUpdateFlags::NEIGHBORS | BlockUpdateFlags::CLIENTS
}

/// What the player looks at within reach.
fn aimed_at(host: &dyn Host, player: PlayerRef, fluids: ClipFluid) -> Option<(LevelRef, [i32; 3])> {
    let living = LivingRef::new(player.entity());
    let reach = living.attribute_value(host, "minecraft:block_interaction_range").unwrap_or(4.5);
    let eye = player.entity().eye_position(host)?;
    let look = player.entity().view_vector(host)?;
    let end = std::array::from_fn(|i| eye[i] + look[i] * reach);
    let level = player.level(host)?;
    let hit = level.clip(host, eye, end, ClipBlock::Outline, fluids)?;
    (!hit.miss).then_some((level, hit.block))
}

/// A drain the player could make now.
struct Drain {
    tank: Tank,
    ore: String,
    amount: u32,
    level: LevelRef,
    pos: [i32; 3],
    total: u32,
}

fn drain_from(host: &dyn Host, player: PlayerRef, detector: &ItemStack) -> Option<Drain> {
    let tank = detector.get(&OreTank)?;
    let (ore, amount) = tank.smallest()?;
    let ore = ore.to_string();
    let (level, pos) = aimed_at(host, player, ClipFluid::None)?;
    // More than fits is refused, not cut: nothing disappears unseen.
    let total = amount_in(host, level, pos)? + amount;
    (total <= CAPACITY).then_some(Drain { tank, ore, amount, level, pos, total })
}

/// Set how long this drain takes, or don't start one with nowhere to go.
pub fn start(host: HostSide<'_>, event: &mut LivingEntityUseItemStartEvent<'_>) {
    let (host, player): (&dyn Host, _) = match &host {
        HostSide::Server(host) => (&**host, host.players().acting_player()),
        HostSide::Client(host) => (&**host, host.local_player()),
    };
    if event.entity.is_some() || event.stack.item().id(host) != DETECTOR {
        return;
    }
    match player.and_then(|player| drain_from(host, player, event.stack)) {
        Some(drain) => event.duration = flow_ticks(drain.amount),
        None => event.cancelled = true,
    }
}

pub fn finish(host: HostSide<'_>, event: &mut LivingEntityUseItemFinishEvent<'_>) {
    let HostSide::Server(host) = host else {
        return;
    };
    if event.entity.is_some() || event.stack.item().id(&*host) != DETECTOR {
        return;
    }
    let Some(player) = host.players().acting_player() else {
        return;
    };
    let Some(mut drain) = drain_from(&*host, player, event.stack) else {
        return;
    };
    drain.tank.drain(&drain.ore, drain.amount);
    let mut detector = event.stack.clone();
    if drain.tank.is_empty() {
        detector.remove(&OreTank);
    } else if detector.set(&OreTank, drain.tank).is_err() {
        return;
    }
    // The tank is only emptied once the cauldron has taken the liquid.
    if fill(host, drain.level, drain.pos, drain.total).is_none() {
        eprintln!("ore_detector_reborn: the cauldron did not take the liquid");
        return;
    }
    *event.result = Some(detector);
    play(host, drain.level, drain.pos, "minecraft:item.bucket.empty", SoundSource::Blocks, 0.8);
}

fn play(host: &mut dyn ServerHost, level: LevelRef, pos: [i32; 3], sound: &str, source: SoundSource, pitch: f32) {
    level.play_sound(host, sound, pos.map(|v| f64::from(v) + 0.5), source, 1.0, pitch);
}

fn stack(host: &dyn Host, item: &str) -> Option<ItemStack> {
    Some(ItemStack::of(host.item_key(&Identifier::parse(item).ok()?)?))
}

/// Put `made` in place of one of what `hand` holds. In creative the held stack stays.
fn swap_one(host: &mut dyn ServerHost, player: PlayerRef, hand: Hand, held: &ItemStack, made: &str) {
    let Some(made) = stack(&*host, made) else {
        return;
    };
    let slot = match hand {
        Hand::Main => EquipmentSlot::MainHand,
        _ => EquipmentSlot::OffHand,
    };
    let given = if player.has_infinite_materials(&*host) == Some(true) {
        Some(made)
    } else {
        let (now, given) = match held.clone().shrink(1) {
            Some(left) => (left, Some(made)),
            None => (made, None),
        };
        if LivingRef::new(player.entity()).set_equipment(host, slot, Some(now)).is_err() {
            return;
        }
        given
    };
    if let Some(given) = given
        && let Err(refusal) = player.give_stack(host, given)
    {
        eprintln!("ore_detector_reborn: no bucket given: {refusal:?}");
    }
}

struct Cauldron;

#[mod_api::horizon_mod]
impl BlockPart for Cauldron {
    /// A bucket takes everything, however little: that is how a player makes room.
    fn use_item_on(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseItemOnEvent<'_>,
    ) -> Option<InteractionResult> {
        let click = event.click;
        // None of a cauldron's own uses: they would mix water, dye or lava in.
        let Some(held) = click.stack.filter(|stack| stack.item().id(&*host) == BUCKET) else {
            return Some(InteractionResult::TryWithEmptyHand);
        };
        let player = host.player(click.player)?;
        let level = player.level(&*host)?;
        let empty = host.block_states().of(BLOCKS.get()?.empty, &[]).ok()?;
        level.set_block(host, click.pos, empty.into(), everybody()).ok()?;
        swap_one(host, player, click.hand, held, FULL_BUCKET);
        play(host, level, click.pos, "minecraft:item.bucket.fill", SoundSource::Blocks, 1.0);
        Some(InteractionResult::SuccessServer)
    }
}

#[mod_api::horizon_mod]
impl BlockEntityPart for Cauldron {
    /// Clients time a drain by the exact amount, of which the block shows only quarters.
    fn block_entity_update_tag(&self, event: &mut BlockEntityUpdateTagEvent<'_>) -> Option<Compound> {
        let amount = event.entity.nbt.get(&AMOUNT.into())?.clone();
        Some(Compound::from([(AMOUNT.into(), amount)]))
    }
}

struct FullBucket;

#[mod_api::horizon_mod]
impl ItemPart for FullBucket {
    /// Emptied into a water or lava source, which stays as it is.
    fn use_item(&self, host: HostSide<'_>, event: &mut UseItemEvent<'_>) -> Option<InteractionResult> {
        let read: &dyn Host = match &host {
            HostSide::Server(host) => &**host,
            HostSide::Client(host) => &**host,
        };
        let player = read.player(event.player)?;
        let level = player.level(read)?;
        let source = |pos: [i32; 3]| {
            let fluid = level.fluid_state(read, pos)?;
            let id = fluid.fluid.id(read);
            (fluid.source && (id == "minecraft:water" || id == "minecraft:lava")).then_some((pos, id == "minecraft:lava"))
        };
        // A look that starts under water meets none, so also try where the player stands.
        let aimed = aimed_at(read, player, ClipFluid::SourceOnly).and_then(|(_, pos)| source(pos));
        let feet = || source(player.entity().block_position(read)?);
        let (pos, lava) = aimed.or_else(feet)?;
        let HostSide::Server(host) = host else {
            return Some(InteractionResult::Success);
        };
        swap_one(host, player, event.hand, event.stack, BUCKET);
        let sound = match lava {
            true => "minecraft:block.fire.extinguish",
            false => "minecraft:item.bucket.empty",
        };
        play(host, level, pos, sound, SoundSource::Players, 1.0);
        Some(InteractionResult::Success)
    }

    fn tooltip(&self, _: &dyn ClientHost, event: &mut TooltipEvent<'_>) {
        event.lines.extend(words::full_bucket().into_iter().map(|line| (line, u32::MAX)));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_picture_rounds_up() {
        assert_eq!([0, 1, 250, 251, 750, 751, 1000].map(quarter_of), [1, 1, 1, 2, 3, 4, 4]);
    }
}
