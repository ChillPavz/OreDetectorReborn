// Copyright (c) 2026 ChillPavz. All rights reserved. See LICENSE.
//! Ore Detector Reborn for Horizon: right-click a surface with the detector and it counts the
//! ores behind it that its tank holds liquid for. With the goggles on, those blocks show through the
//! rock. The tank is filled with liquid, brewed from dust that a grindstone makes. The server does the scan and sends the client what to draw.
mod cauldron;
mod chamber;
mod grinder;
mod highlight;
mod liquid;
mod loot;
mod ores;
mod scan;
mod settings;
mod strain;
mod tank;
mod tints;
mod words;

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, MutexGuard, OnceLock};

use highlight::{Found, Highlight, Searched, Wearer};
use mod_api::{
    ActiveEffect, AnvilUpdateEvent, ClientHost, Component, ClientPlayerLoggingOutEvent, ClientTickPostEvent,
    ComponentTypesEvent, CreativeTabEdit, DataLoadContext, EditCreativeModeTabContentsEvent, EffectKey,
    EquipmentSlot, Flow, Hand, Hooks, Host, HostSide, InteractionResult, ItemModelSelectPropertyEvent, ItemPart, ItemStack,
    LevelRef, LivingEntityUseItemFinishEvent, LivingEntityUseItemStartEvent, LivingRef,
    LootTableLoadEvent, MenuClosedEvent, PayloadId, PlayerLoggedInEvent, PlayerRef, RegisterSelectItemModelPropertyEvent, Registrar, RegistrationContext,
    RightClickBlockEvent, ServerHost, ServerTickEvent, SettingChangedEvent, SoundSource, SubmitCustomGeometryEvent,
    Tag, Text, ToClient, TooltipEvent, UseAnimation, UseAnimationV2Event, UseDurationEvent, UseOnEvent,
};
use liquid::{DUST, LIQUID, OreType};
use scan::Pos;
use strain::StrainComponent;
use tank::OreTank;

const DETECTOR: &str = "ore_detector_reborn:ore_detector";
const TAB: &str = "ore_detector_reborn:ore_detector";
const GOGGLES: &str = "ore_detector_reborn:goggles";
/// What the goggles' item file picks the worn model by.
const GOGGLES_HEIGHT: &str = "ore_detector_reborn:goggles_height";
/// The head's place among the inventory's slots.
const HEAD_SLOT: u32 = 39;
const SECOND: i32 = 20;
/// How far past the beam's reach the player may go before the highlight drops.
const LEAVE_MARGIN: i32 = 12;

/// What registration hands out for the server's half.
struct Tokens {
    searched: ToClient<Searched>,
    found: ToClient<Found>,
    haste: EffectKey,
    nausea: EffectKey,
}

static TOKENS: OnceLock<Tokens> = OnceLock::new();
static HIGHLIGHT: Mutex<Highlight> = Mutex::new(Highlight::new());

fn highlight() -> MutexGuard<'static, Highlight> {
    HIGHLIGHT.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
}

#[derive(Default)]
struct OreDetector;

#[mod_api::horizon_mod]
impl Hooks for OreDetector {
    fn register_block_tint_sources(&self, _: &RegistrationContext, event: &mut mod_api::RegisterBlockTintSourcesEvent<'_>) {
        tints::register(event);
    }

    fn register(&self, registrar: &mut dyn Registrar, _: &RegistrationContext) {
        settings::register(registrar);
        let detector = registrar.item_key(DETECTOR);
        registrar.item_part(detector, Detector);
        let goggles = registrar.item_key(GOGGLES);
        registrar.item_part(goggles, Goggles);
        let dust = registrar.item_key(DUST);
        registrar.item_part(dust, liquid::Dust);
        let bottle = registrar.item_key(LIQUID);
        registrar.item_part(bottle, liquid::Liquid);
        grinder::register(registrar);
        chamber::register(registrar);
        cauldron::register(registrar);
        let haste = registrar.effect_key("minecraft:haste");
        let nausea = registrar.effect_key("minecraft:nausea");

        let mut payloads = registrar.payload_handlers();
        let mut view = payloads.registrar("1");
        let id = |name: &str| PayloadId(format!("ore_detector_reborn:{name}"));
        let searched = view.play_to_client_typed::<Searched>(id("scan_searched"), |searched, _| {
            highlight().show_searched(searched);
            Ok(())
        });
        let found = view.play_to_client_typed::<Found>(id("scan_found"), |found, _| {
            highlight().show_found(found);
            Ok(())
        });
        let _ = TOKENS.set(Tokens { searched, found, haste, nausea });
    }

    fn component_types(&self, _: &RegistrationContext, event: &mut ComponentTypesEvent<'_>) {
        event.types.push(OreTank::ID.into());
        event.types.push(StrainComponent::ID.into());
        event.types.push(OreType::ID.into());
    }

    /// A dust and a bottle for each ore: the items alone carry none.
    fn edit_creative_mode_tab_contents(
        &self,
        host: &dyn Host,
        event: &mut EditCreativeModeTabContentsEvent<'_>,
    ) {
        if event.tab.to_string() != TAB {
            return;
        }
        // Only what this game has a use for: another mod's ore needs that mod.
        let here: Vec<_> = ores::ORES.iter().filter(|ore| ores::is_present(host, ore)).collect();
        let dusts = here.iter().filter(|ore| !ore.inputs.is_empty()).map(|ore| (DUST, ore.name));
        let bottles = here.iter().map(|ore| (LIQUID, ore.name));
        let stacks = dusts.chain(bottles).filter_map(|(item, ore)| liquid::stack_of(host, item, ore, 1));
        event.edits.extend(stacks.map(|stack| CreativeTabEdit::Append { stack }));
    }

    fn living_entity_use_item_start(
        &self,
        host: HostSide<'_>,
        event: &mut LivingEntityUseItemStartEvent<'_>,
    ) -> Flow {
        match event.stack.item().id(read(&host)).as_str() {
            DETECTOR => cauldron::start(host, event),
            _ => liquid::start(host, event),
        }
        Flow::Continue
    }

    fn living_entity_use_item_finish(
        &self,
        host: HostSide<'_>,
        event: &mut LivingEntityUseItemFinishEvent<'_>,
    ) {
        match event.stack.item().id(read(&host)).as_str() {
            DETECTOR => cauldron::finish(host, event),
            _ => liquid::finish(host, event),
        }
    }

    /// The detector and the goggles live on repairs, so an anvil never charges more for the next one.
    fn anvil_update(&self, host: HostSide<'_>, event: &mut AnvilUpdateEvent<'_>) -> Flow {
        if let Some(output) = &mut event.update.output
            && [DETECTOR, GOGGLES].contains(&output.item().id(read(&host)).as_str())
        {
            output.remove(&RepairCost);
        }
        Flow::Continue
    }

    fn loot_table_load(&self, _: &dyn DataLoadContext, event: &mut LootTableLoadEvent<'_>) {
        loot::load(event);
    }

    fn right_click_block(&self, host: HostSide<'_>, event: &mut RightClickBlockEvent<'_>) -> Flow {
        grinder::right_click(host, event);
        Flow::Continue
    }

    fn server_tick(&self, host: &mut dyn ServerHost, _: &mut ServerTickEvent<'_>) {
        settings::load(&*host);
        grinder::tick(host);
    }

    /// The item files pick a dust's or a bottle's texture by this: the game does not read a mod's
    /// component there.
    fn register_select_item_model_property(
        &self,
        _: &RegistrationContext,
        event: &mut RegisterSelectItemModelPropertyEvent<'_>,
    ) {
        event.properties.push(OreType::ID.into());
        event.properties.push(GOGGLES_HEIGHT.into());
    }

    fn item_model_select_property(
        &self,
        _: &dyn ClientHost,
        event: &mut ItemModelSelectPropertyEvent<'_>,
    ) {
        if event.property == OreType::ID {
            *event.value = event.stack.get(&OreType);
        } else if event.property == GOGGLES_HEIGHT {
            *event.value = Some(settings::GOGGLES_HEIGHT.get().to_string());
        }
    }

    fn menu_closed(&self, host: &mut dyn ServerHost, event: &mut MenuClosedEvent) {
        grinder::closed(host, event.uuid, event.window);
    }

    fn player_logged_in(&self, host: &mut dyn ServerHost, event: &mut PlayerLoggedInEvent<'_>) {
        grinder::give_back(host, event.player);
    }

    fn client_tick_post(&self, host: &mut dyn ClientHost, _: &mut ClientTickPostEvent) {
        let host: &dyn ClientHost = host;
        settings::load(host);
        let wearer = host.local_player().and_then(|player| {
            Some(Wearer {
                now: host.client_session().client_level()?.game_time(host)?,
                dimension: host.dimension(),
                eye: player.entity().eye_position(host)?,
                goggles: goggles_on(host, player).is_some(),
            })
        });
        if let Some(wearer) = wearer {
            highlight().tick(&wearer);
        }
    }

    fn setting_changed(&self, host: &mut dyn ClientHost, _: &mut SettingChangedEvent<'_>) {
        settings::read(&*host);
    }

    fn client_player_logging_out(
        &self,
        _: &mut dyn ClientHost,
        _: &mut ClientPlayerLoggingOutEvent,
    ) {
        *highlight() = Highlight::new();
    }

    fn submit_custom_geometry(&self, _: &dyn ClientHost, event: &mut SubmitCustomGeometryEvent<'_>) {
        static TOLD: AtomicBool = AtomicBool::new(false);
        let now = event.view.game_time as f64 + f64::from(event.view.partial_tick);
        // Other mods share the room for lines, so a frame can be refused.
        if let Err(refusal) = highlight().draw(now, event.draw)
            && !TOLD.swap(true, Ordering::Relaxed)
        {
            eprintln!("ore_detector_reborn: a highlight could not be drawn: {refusal:?}");
        }
    }
}

fn read<'a>(host: &'a HostSide<'_>) -> &'a dyn Host {
    match host {
        HostSide::Server(host) => &**host,
        HostSide::Client(host) => &**host,
    }
}

/// The anvil's surcharge for repeated work.
struct RepairCost;

impl Component for RepairCost {
    type Value = Tag;

    fn id(&self) -> &str {
        "minecraft:repair_cost"
    }

    fn decode(&self, value: &Tag) -> Option<Tag> {
        Some(value.clone())
    }

    fn encode(&self, value: Tag) -> Tag {
        value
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

    /// Answered from the tank alone. `cauldron::start` refuses without a cauldron.
    fn use_duration(&self, _: &dyn Host, event: &mut UseDurationEvent<'_>) {
        if let Some((_, amount)) = event.stack.get(&OreTank).unwrap_or_default().smallest() {
            event.duration = liquid::flow_ticks(amount);
        }
    }

    fn use_animation_v2(&self, _: &dyn Host, event: &mut UseAnimationV2Event<'_>) {
        *event.animation = UseAnimation::Bow;
    }

    fn tooltip(&self, _: &dyn ClientHost, event: &mut TooltipEvent<'_>) {
        let tank = event.stack.get(&OreTank).unwrap_or_default();
        let lines = words::tooltip(&tank).into_iter();
        // The texts carry their own colours.
        event.lines.extend(lines.map(|line| (line, u32::MAX)));
    }
}

struct Goggles;

#[mod_api::horizon_mod]
impl ItemPart for Goggles {
    fn tooltip(&self, host: &dyn ClientHost, event: &mut TooltipEvent<'_>) {
        let level = host.client_session().client_level();
        let now = level.and_then(|level| level.game_time(host)).unwrap_or(0);
        let strain = event.stack.get(&StrainComponent).unwrap_or_default().at(now);
        let lines = words::goggles(strain).into_iter();
        event.lines.extend(lines.map(|line| (line, u32::MAX)));
    }
}

/// The goggles the player is wearing.
fn goggles_on(host: &dyn Host, player: PlayerRef) -> Option<ItemStack> {
    let head = LivingRef::new(player.entity()).equipment(host, EquipmentSlot::Head)?;
    (head.item().id(host) == GOGGLES).then_some(head)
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
    let types = tank.types();
    let ores: Vec<(Pos, &'static str)> = {
        let host: &dyn Host = &*host;
        let mut known = ores::Lookup::default();
        let mut ore_at = |pos| known.ore_of(host, level.block(host, pos)?);
        let column = scan::column(event.pos, event.face, types);
        column.filter_map(|pos| Some((pos, ore_at(pos)?))).collect()
    };
    let report = scan::scan(&mut tank, ores.iter().map(|(_, ore)| *ore));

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

    show_searched(host, player, event, types);
    let strained = report.total() > 0
        && use_goggles(host, player, level, event, types, &ores, &report);
    say(host, player, words::report(&report, strained));
    let sound = match report.found.is_empty() {
        true => "ore_detector_reborn:not_found",
        false => "ore_detector_reborn:found",
    };
    let volume = settings::SOUND_VOLUME.get() as f32 / 100.0;
    if let Some(at) = player.entity().position(host) {
        level.play_sound(host, sound, at, SoundSource::Players, volume, 1.0);
    }
    player.set_item_cooldown(host, DETECTOR, settings::COOLDOWN_TICKS.get());
}

/// Everybody sees the box that was searched, whatever was in it.
fn show_searched(host: &mut dyn ServerHost, player: PlayerRef, event: &UseOnEvent<'_>, types: usize) {
    let ticks = settings::VOLUME_SECONDS.get() * SECOND;
    if ticks == 0 {
        return;
    }
    let (first, last) = scan::bounds(event.pos, event.face, types);
    let searched = Searched { first: first.into(), last: last.into(), ticks };
    if let Some(tokens) = TOKENS.get()
        && let Err(refusal) = tokens.searched.send(host, player, &searched)
    {
        eprintln!("ore_detector_reborn: the searched box was not sent: {refusal:?}");
    }
}

/// With the goggles on, a scan that found ore wears them, strains them, shows the ore and grants
/// Haste. Strained goggles only wear: then this is true.
fn use_goggles(
    host: &mut dyn ServerHost,
    player: PlayerRef,
    level: LevelRef,
    event: &UseOnEvent<'_>,
    types: usize,
    ores: &[(Pos, &'static str)],
    report: &scan::Report,
) -> bool {
    if goggles_on(host, player).is_none() {
        return false;
    }
    let living = LivingRef::new(player.entity());
    // A point for each ore block reported. They may break here, and then show nothing.
    living.hurt_and_break(host, EquipmentSlot::Head, report.total() as i32);
    let (Some(tokens), Some(now)) = (TOKENS.get(), level.game_time(host)) else {
        return false;
    };
    let Some(mut goggles) = goggles_on(host, player) else {
        return false;
    };
    let strain = goggles.get(&StrainComponent).unwrap_or_default();
    if strain.blocked(now) {
        return true;
    }

    let eye = player.entity().eye_position(host).unwrap_or(event.pos.map(f64::from));
    let reach = match event.face[1] > 0 {
        true => scan::down_reach(types),
        false => scan::side_reach(types),
    };
    let found = Found {
        clicked: event.pos.into(),
        leave: reach + LEAVE_MARGIN,
        ticks: settings::HIGHLIGHT_SECONDS.get() * SECOND,
        ores: scan::nearest(ores, report, eye, highlight::MAX_BOXES),
    };
    if let Err(refusal) = tokens.found.send(host, player, &found) {
        eprintln!("ore_detector_reborn: the highlight was not sent: {refusal:?}");
    }

    let strain = strain.plus_scan(now);
    let written = goggles.set(&StrainComponent, strain);
    if written.is_err() || player.update_inventory_slot(host, HEAD_SLOT, goggles).is_err() {
        eprintln!("ore_detector_reborn: the strain could not be written");
    }
    let [nausea, haste] = [&settings::NAUSEA_SECONDS, &settings::HASTE_SECONDS].map(|s| s.get() * SECOND);
    if strain.blocked(now) {
        // The scan that crosses the ceiling is still shown. It costs Nausea, and earns no Haste.
        if nausea > 0 {
            let nausea = ActiveEffect::new(tokens.nausea, nausea, 0, false, true, true);
            living.add_effect(host, &nausea);
        }
    } else if haste > 0 {
        // Haste II for a tank with a single ore, Haste I otherwise.
        let amplifier = i32::from(types == 1);
        let haste = ActiveEffect::new(tokens.haste, haste, amplifier, true, true, true);
        living.add_effect(host, &haste);
    }
    false
}

fn say(host: &mut dyn ServerHost, player: PlayerRef, line: Text) {
    if let Err(refusal) = player.action_bar(host, line) {
        eprintln!("ore_detector_reborn: the action bar refused a line: {refusal:?}");
    }
}
