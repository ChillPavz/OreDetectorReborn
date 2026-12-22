// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! Ore Detector Reborn for Horizon: right-click a surface with the detector and it counts the
//! ores behind it that its tank holds liquid for. The server does the scan.
mod ores;
mod scan;
mod tank;
mod words;

use mod_api::{
    ClientHost, ComponentTypesEvent, EquipmentSlot, Hand, Hooks, Host, HostSide, InteractionResult,
    ItemPart, LevelRef, LivingRef, PlayerRef, Registrar, RegistrationContext, ServerHost,
    SoundSource, Text, TooltipEvent, UseOnEvent,
};
use tank::OreTank;

const DETECTOR: &str = "ore_detector_reborn:ore_detector";
const COOLDOWN_TICKS: i32 = 100;
const SOUND_VOLUME: f32 = 0.4;

#[derive(Default)]
struct OreDetector;

#[mod_api::horizon_mod]
impl Hooks for OreDetector {
    fn register(&self, registrar: &mut dyn Registrar, _: &RegistrationContext) {
        let detector = registrar.item_key(DETECTOR);
        registrar.item_part(detector, Detector);
    }

    fn component_types(&self, _: &RegistrationContext, event: &mut ComponentTypesEvent<'_>) {
        event.types.push(OreTank::ID.into());
    }
}

struct Detector;

#[mod_api::horizon_mod]
impl ItemPart for Detector {
    fn use_on(&self, host: HostSide<'_>, event: &mut UseOnEvent<'_>) -> Option<InteractionResult> {
        // The main hand only: from the off hand, using anything else would also scan.
        if event.hand != Hand::Main {
            return None;
        }
        match host {
            HostSide::Client(host) => {
                let (_, level) = place(host, event.player)?;
                (!is_cauldron(host, level, event.pos)).then_some(InteractionResult::Success)
            }
            HostSide::Server(host) => {
                let (player, level) = place(host, event.player)?;
                if is_cauldron(host, level, event.pos) {
                    return None;
                }
                use_detector(host, player, level, event);
                Some(InteractionResult::Success)
            }
        }
    }

    fn tooltip(&self, _: &dyn ClientHost, event: &mut TooltipEvent<'_>) {
        let tank = event.stack.get(&OreTank).unwrap_or_default();
        let lines = words::tooltip(&tank).into_iter();
        // The texts carry their own colours.
        event.lines.extend(lines.map(|line| (line, u32::MAX)));
    }
}

fn place(host: &dyn Host, player: u128) -> Option<(PlayerRef, LevelRef)> {
    let player = host.player(player)?;
    Some((player, player.level(host)?))
}

/// A cauldron is where the tank gets emptied, so it is never scanned.
fn is_cauldron(host: &dyn Host, level: LevelRef, pos: [i32; 3]) -> bool {
    let block = level.block(host, pos);
    block.is_some_and(|block| block.id(host).ends_with("cauldron"))
}

fn use_detector(
    host: &mut dyn ServerHost,
    player: PlayerRef,
    level: LevelRef,
    event: &UseOnEvent<'_>,
) {
    let mut tank = event.stack.get(&OreTank).unwrap_or_default();
    if tank.is_empty() {
        return say(host, player, words::no_liquid());
    }
    let report = {
        let host: &dyn Host = &*host;
        let ores = scan::column(event.pos, event.face, tank.types())
            .filter_map(|pos| ores::ore_of(&level.block(host, pos)?.id(host)));
        // Read the world first: paying changes the tank.
        let ores: Vec<_> = ores.collect();
        scan::scan(&mut tank, ores.into_iter())
    };

    // Pay first, then wear: a detector this scan breaks must stay broken.
    let mut held = event.stack.clone();
    let paid = if tank.is_empty() {
        held.remove(&OreTank);
        Ok(())
    } else {
        held.set(&OreTank, tank)
    };
    if let (Ok(()), Some(slot)) = (paid, player.selected_slot(host))
        && let Err(refusal) = player.update_inventory_slot(host, slot as u32, held)
    {
        eprintln!("ore_detector_reborn: the tank could not be written: {refusal:?}");
    }
    // One point for each scan, whatever it finds.
    LivingRef::new(player.entity()).hurt_and_break(host, EquipmentSlot::MainHand, 1);

    say(host, player, words::report(&report));
    let sound = match report.found.is_empty() {
        true => "ore_detector_reborn:not_found",
        false => "ore_detector_reborn:found",
    };
    if let Some(at) = player.entity().position(host) {
        level.play_sound(host, sound, at, SoundSource::Players, SOUND_VOLUME, 1.0);
    }
    player.set_item_cooldown(host, DETECTOR, COOLDOWN_TICKS);
}

fn say(host: &mut dyn ServerHost, player: PlayerRef, line: Text) {
    if let Err(refusal) = player.action_bar(host, line) {
        eprintln!("ore_detector_reborn: the action bar refused a line: {refusal:?}");
    }
}
