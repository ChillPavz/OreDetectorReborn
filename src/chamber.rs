// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! The Resonance Chamber: a brewing stand in shape and layout that burns Breeze Powder to turn dust
//! into Attunement Liquid. Its contents and progress are saved with the block.
use std::sync::OnceLock;

use mod_api::{
    BlockEntityClientTickEvent, BlockEntityClientTicksEvent, BlockEntityPart, BlockEntityTickEvent,
    BlockEntityTickReply, BlockEntityTicksEvent, BlockMetadata, BlockPart, BlockUpdateFlags,
    CanPlaceItemEvent, ClientHost, Component, Compound, Flow, GuiDraw, Host, HostBlockStates,
    Identifier, InteractionResult, ItemKey, ItemStack, MenuPart, MenuQuickMoveEvent, MenuSlotRulesEvent, ModContainer,
    ParticleKey, ParticleOptions, Registrar, Screen, ScreenDrawV2Event, ScreenEvent, ScreenSlot,
    ServerHost, Tag, Text, UseWithoutItemEvent,
};

use crate::liquid::{DUST, LIQUID, OreType, stack_of};

/// The block, its block entity and its menu share this id.
const CHAMBER: &str = "ore_detector_reborn:resonance_chamber";
const POWDER: &str = "ore_detector_reborn:breeze_powder";
/// The slots, in a brewing stand's order: three bottles, the dust, the fuel.
const BOTTLES: usize = 3;
const INGREDIENT: usize = 3;
const FUEL: usize = 4;
const SLOTS: usize = 5;
const BREW_TICKS: i32 = 400;
/// How many batches one Breeze Powder fuels.
const FUEL_USES: i32 = 20;

/// The items the chamber tells apart, compared by key: some hooks have no host to name them.
struct Items {
    dust: ItemKey,
    liquid: ItemKey,
    powder: ItemKey,
    redstone: ItemKey,
    potion: ItemKey,
    smoke: ParticleKey,
}

static ITEMS: OnceLock<Items> = OnceLock::new();

struct PotionContents;

impl Component for PotionContents {
    type Value = String;

    fn id(&self) -> &str {
        "minecraft:potion_contents"
    }

    /// The potion's id. The short form is the id alone.
    fn decode(&self, value: &Tag) -> Option<String> {
        match value {
            Tag::String(potion) => Some(potion.to_string_lossy()),
            Tag::Compound(contents) => match contents.get(&"potion".into())? {
                Tag::String(potion) => Some(potion.to_string_lossy()),
                _ => None,
            },
            _ => None,
        }
    }

    fn encode(&self, potion: String) -> Tag {
        Tag::compound([("potion", Tag::String(potion.as_str().into()))])
    }
}

fn is_water_bottle(stack: &ItemStack) -> bool {
    ITEMS.get().is_some_and(|items| stack.item() == items.potion)
        && stack.get(&PotionContents).is_some_and(|potion| potion.trim_start_matches("minecraft:") == "water")
}

fn is_fuel(stack: &ItemStack) -> bool {
    ITEMS.get().is_some_and(|items| stack.item() == items.powder)
}

fn is_liquid(stack: &ItemStack) -> bool {
    ITEMS.get().is_some_and(|items| stack.item() == items.liquid)
}

/// The ore whose liquid this makes. Redstone ore already drops a dust, so that is its ingredient.
fn ingredient(stack: &ItemStack) -> Option<String> {
    let items = ITEMS.get()?;
    if stack.item() == items.redstone {
        return Some("redstone".into());
    }
    (stack.item() == items.dust).then(|| stack.get(&OreType))?
}

fn may_place(slot: usize, stack: &ItemStack) -> bool {
    match slot {
        FUEL => is_fuel(stack),
        INGREDIENT => ingredient(stack).is_some(),
        _ => is_water_bottle(stack) || is_liquid(stack),
    }
}

/// How far a batch is.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
struct Brew {
    /// Ticks left, 0 when idle.
    left: i32,
    /// Batches the burnt powder still pays for.
    fuel: i32,
    /// What the batch makes, set as it starts.
    ore: Option<String>,
}

/// What a tick asks of the slots.
#[derive(Debug, Default, PartialEq, Eq)]
struct Step {
    burn_powder: bool,
    finished: Option<String>,
}

impl Brew {
    fn tick(&mut self, ingredient: Option<&str>, water: bool, powder: bool) -> Step {
        let mut step = Step::default();
        if self.fuel <= 0 && powder {
            self.fuel = FUEL_USES;
            step.burn_powder = true;
        }
        let ready = ingredient.filter(|_| water);
        if self.left > 0 {
            // A batch goes on with the fuel it has paid for. Another ore, or no bottle, ends it.
            if ready.is_none() || ready != self.ore.as_deref() {
                self.left = 0;
                self.ore = None;
            } else {
                self.left -= 1;
                if self.left == 0 {
                    step.finished = self.ore.take();
                }
            }
        } else if let Some(ore) = ready.filter(|_| self.fuel > 0) {
            self.left = BREW_TICKS;
            self.ore = Some(ore.into());
            self.fuel -= 1;
        }
        step
    }

    fn read(saved: &Compound) -> Self {
        let int = |name: &str| match saved.get(&name.into()) {
            Some(Tag::Int(value)) => *value,
            _ => 0,
        };
        let ore = match saved.get(&"BrewingOre".into()) {
            Some(Tag::String(ore)) => Some(ore.to_string_lossy()),
            _ => None,
        };
        Self { left: int("BrewTime"), fuel: int("Fuel"), ore }
    }

    fn write(&self, saved: &mut Compound) {
        saved.insert("BrewTime".into(), Tag::Int(self.left));
        saved.insert("Fuel".into(), Tag::Int(self.fuel));
        match &self.ore {
            Some(ore) => saved.insert("BrewingOre".into(), Tag::String(ore.as_str().into())),
            None => saved.remove(&"BrewingOre".into()),
        };
    }
}

pub fn register(registrar: &mut dyn Registrar) {
    let _ = ITEMS.set(Items {
        dust: registrar.item_key(DUST),
        liquid: registrar.item_key(LIQUID),
        powder: registrar.item_key(POWDER),
        redstone: registrar.item_key("minecraft:redstone"),
        potion: registrar.item_key("minecraft:potion"),
        smoke: registrar.particle_key("minecraft:smoke"),
    });
    let all: Vec<usize> = (0..SLOTS).collect();
    let block = registrar.block_key(CHAMBER);
    // Hoppers reach every slot from every side, as in the Java edition.
    registrar.block_container(&block, ModContainer {
        slots: SLOTS,
        faces: std::array::from_fn(|_| all.clone()),
        inputs: all.clone(),
        outputs: all,
        menu: Some(CHAMBER.into()),
        facing: None,
    });
    let kind = registrar.block_entity_type(CHAMBER).blocks(&[CHAMBER]).build();
    if let Err(refusal) = registrar.block_entity_part(&kind, Chamber) {
        eprintln!("ore_detector_reborn: the chamber will not brew: {refusal:?}");
    }
    registrar.menu_part(CHAMBER, ChamberMenu);
}

struct ChamberMenu;

#[mod_api::horizon_mod]
impl MenuPart for ChamberMenu {
    fn menu_slot_rules(&self, _: &dyn Host, event: &mut MenuSlotRulesEvent<'_>) {
        if event.container != mod_api::MenuContainer::Main || event.slot >= SLOTS {
            return;
        }
        event.may_place &= may_place(event.slot, event.stack);
        if event.slot < BOTTLES {
            event.max_stack = 1;
        }
    }
}

struct Chamber;

#[mod_api::horizon_mod]
impl BlockPart for Chamber {
    fn use_without_item(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseWithoutItemEvent<'_>,
    ) -> Option<InteractionResult> {
        let player = host.player(event.click.player)?;
        let level = player.level(&*host)?;
        let chamber = host.block_entity(level, event.click.pos)?;
        match player.open_menu(host, chamber) {
            Ok(true) => {}
            other => eprintln!("ore_detector_reborn: the chamber did not open: {other:?}"),
        }
        Some(InteractionResult::Success)
    }
}

#[mod_api::horizon_mod]
impl BlockEntityPart for Chamber {
    fn block_entity_ticks(&self, _: &dyn Host, event: &mut BlockEntityTicksEvent<'_>) {
        event.ticks = true;
    }

    fn block_entity_tick(&self, host: &mut dyn ServerHost, event: &mut BlockEntityTickEvent<'_>) {
        let entity = &mut event.entity;
        let slot = |n: usize| entity.items.get(n).and_then(Option::as_ref);
        let water = (0..BOTTLES).any(|n| slot(n).is_some_and(is_water_bottle));
        let ore = slot(INGREDIENT).and_then(ingredient);
        let powder = slot(FUEL).is_some_and(is_fuel);
        let bottles: [bool; BOTTLES] = std::array::from_fn(|n| slot(n).is_some());

        let before = Brew::read(&entity.nbt);
        let mut brew = before.clone();
        let step = brew.tick(ore.as_deref(), water, powder);
        let shown = [brew.left, brew.fuel];
        if brew == before && step == Step::default() && entity.data == shown {
            *event.reply = BlockEntityTickReply::Unchanged;
        } else {
            brew.write(&mut entity.nbt);
            entity.data = shown.to_vec();
            if step.burn_powder {
                take_one(&mut entity.items[FUEL]);
            }
            if let Some(ore) = step.finished
                && let Some(liquid) = stack_of(&*host, LIQUID, &ore, 1)
            {
                for bottle in &mut entity.items[..BOTTLES] {
                    if bottle.as_ref().is_some_and(is_water_bottle) {
                        *bottle = Some(liquid.clone());
                    }
                }
                take_one(&mut entity.items[INGREDIENT]);
            }
        }
        show_bottles(host, event.pos, bottles);
    }

    fn can_place_item(&self, event: &mut CanPlaceItemEvent<'_>) -> Option<bool> {
        Some(may_place(event.slot as usize, event.stack))
    }

    /// Finished bottles only go out: a shift-click never puts one back.
    fn menu_quick_move(&self, _: &mut dyn ServerHost, event: &mut MenuQuickMoveEvent<'_>) -> Flow {
        match event.slot >= event.container_slots && is_liquid(event.stack) {
            true => Flow::Cancel,
            false => Flow::Continue,
        }
    }

    fn screen(&self, _: &dyn Host, _: &mut ScreenEvent<'_>) -> Option<Screen> {
        let places = [[56.0, 51.0], [79.0, 58.0], [102.0, 51.0], [79.0, 17.0], [17.0, 17.0]];
        let slot = |position| Some(ScreenSlot { position, no_item_icon: None });
        Some(Screen {
            width: 176.0,
            height: 166.0,
            slots: places.map(slot).to_vec(),
            inventory_y: 84.0,
            inventory_x: 8.0,
            own_background: true,
            own_labels: true,
            ..Screen::default()
        })
    }

    fn screen_draw_v2(&self, host: &dyn ClientHost, event: &mut ScreenDrawV2Event<'_>) {
        let [x, y] = event.origin.map(|v| v as i32);
        let number = |n: usize| event.data.get(n).copied().unwrap_or(0);
        let texture = |name: &str, at: [i32; 2], size: [i32; 2], from: [i32; 2], whole: [i32; 2]| {
            Some(GuiDraw::Texture {
                id: Identifier::parse(name).ok()?,
                x: x + at[0],
                y: y + at[1],
                w: size[0],
                h: size[1],
                uv: from.map(|v| v as f32),
                src: size,
                tex: whole,
                color: u32::MAX,
            })
        };
        let title = Text::translate("container.ore_detector_reborn.resonance_chamber", Vec::new());
        let width = host.text_width(&title).unwrap_or(0);
        let label = |text, x, y| Some(GuiDraw::Text { text, x, y, color: 0xFF40_4040, shadow: false });
        let mut draws = vec![
            texture("ore_detector_reborn:textures/gui/container/resonance_chamber.png", [0, 0], [176, 166], [0, 0], [256, 256]),
            label(title, x + (176 - width) / 2, y + 6),
            label(Text::translate("container.inventory", Vec::new()), x + 8, y + 72),
        ];
        let fuel = gauge(number(1));
        if fuel > 0 {
            let name = "ore_detector_reborn:textures/gui/sprites/container/resonance_chamber/fuel_length.png";
            draws.push(texture(name, [60, 44], [fuel, 4], [0, 0], [18, 4]));
        }
        let left = number(0);
        let (arrow, bubbles) = (arrow(left), bubbles(left));
        if arrow > 0 {
            let name = "minecraft:textures/gui/sprites/container/brewing_stand/brew_progress.png";
            draws.push(texture(name, [97, 16], [9, arrow], [0, 0], [9, 28]));
        }
        if bubbles > 0 {
            let name = "minecraft:textures/gui/sprites/container/brewing_stand/bubbles.png";
            draws.push(texture(name, [63, 43 - bubbles], [12, bubbles], [0, 29 - bubbles], [12, 29]));
        }
        let draws: Vec<_> = draws.into_iter().flatten().collect();
        let _ = event.draw.gui_paint_checked(&draws);
    }

    fn block_entity_client_ticks(
        &self,
        _: &dyn ClientHost,
        event: &mut BlockEntityClientTicksEvent<'_>,
    ) {
        event.ticks = true;
    }

    /// A brewing stand's faint smoke, about as often as the game shows that.
    fn block_entity_client_tick(
        &self,
        host: &mut dyn ClientHost,
        event: &mut BlockEntityClientTickEvent<'_>,
    ) {
        let now = host.client_session().client_level().and_then(|level| level.game_time(&*host));
        let (Some(items), Some(now)) = (ITEMS.get(), now) else {
            return;
        };
        let dice = scatter(event.pos, now);
        if !dice.is_multiple_of(43) {
            return;
        }
        let part = |shift: u32| f64::from((dice >> shift) as u8) / 256.0;
        let [x, y, z] = event.pos.map(f64::from);
        let at = [x + 0.4 + part(16) * 0.2, y + 0.7 + part(24) * 0.3, z + 0.4 + part(32) * 0.2];
        host.add_particle(&ParticleOptions::simple(items.smoke), at, [0.0; 3]);
    }
}

fn take_one(slot: &mut Option<ItemStack>) {
    *slot = slot.take().and_then(|stack| stack.shrink(1));
}

/// The stand holds the bottles its slots do.
fn show_bottles(host: &mut dyn ServerHost, pos: [i32; 3], bottles: [bool; BOTTLES]) {
    let Some(level) = host.level(host.dimension()) else {
        return;
    };
    let Some(now) = level.block_state(&*host, pos) else {
        return;
    };
    let mut state = (&now).into();
    for (n, has) in bottles.into_iter().enumerate() {
        let name = format!("has_bottle_{n}");
        match host.block_states().with(state, &name, if has { "true" } else { "false" }) {
            Ok(next) => state = next,
            Err(_) => return,
        }
    }
    if state != (&now).into() {
        let _ = level.set_block(host, pos, state.into(), BlockUpdateFlags::CLIENTS);
    }
}

/// How much of the 18 pixel fuel gauge is full. Any fuel shows.
fn gauge(fuel: i32) -> i32 {
    ((18 * fuel + FUEL_USES - 1) / FUEL_USES).clamp(0, 18)
}

/// How much of the 28 pixel arrow is full.
fn arrow(left: i32) -> i32 {
    match left {
        1..=BREW_TICKS => 28 * (BREW_TICKS - left) / BREW_TICKS,
        _ => 0,
    }
}

/// How high the bubbles stand, of 29 pixels: a brewing stand's animation.
fn bubbles(left: i32) -> i32 {
    const HEIGHTS: [i32; 7] = [29, 24, 20, 16, 11, 6, 0];
    if left > 0 { HEIGHTS[(left / 2 % 7) as usize] } else { 0 }
}

/// A number that differs by place and time, for looks only.
fn scatter(pos: [i32; 3], now: i64) -> u64 {
    let mut n = now as u64;
    for v in pos {
        n = (n ^ v as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15);
        n ^= n >> 29;
    }
    n
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(brew: &mut Brew, ticks: i32) -> Vec<String> {
        (0..ticks).filter_map(|_| brew.tick(Some("iron"), true, false).finished).collect()
    }

    #[test]
    fn one_powder_pays_for_twenty_batches() {
        let mut brew = Brew::default();
        assert_eq!(brew.tick(None, false, true), Step { burn_powder: true, finished: None });
        assert_eq!(brew.tick(None, false, true), Step::default());
        assert_eq!((brew.fuel, brew.left), (20, 0));
        assert_eq!(run(&mut brew, 401 * 20).len(), 20);
        assert_eq!(brew, Brew::default());
        assert!(run(&mut brew, 500).is_empty());
    }

    #[test]
    fn a_batch_takes_its_time() {
        let mut brew = Brew { fuel: 1, ..Brew::default() };
        assert!(run(&mut brew, 400).is_empty());
        assert_eq!((brew.left, brew.fuel), (1, 0));
        assert_eq!(run(&mut brew, 1), ["iron"]);
    }

    #[test]
    fn a_change_ends_the_batch() {
        let started = Brew { left: 200, fuel: 5, ore: Some("iron".into()) };
        for (ore, water) in [(Some("coal"), true), (None, true), (Some("iron"), false)] {
            let mut brew = started.clone();
            assert_eq!(brew.tick(ore, water, false), Step::default());
            assert_eq!(brew, Brew { fuel: 5, ..Brew::default() });
        }
    }

    #[test]
    fn survives_the_save() {
        for ore in [None, Some("iron".to_string())] {
            let brew = Brew { left: 12, fuel: 3, ore };
            let mut saved = Compound::from([("BrewingOre".into(), Tag::String("old".into()))]);
            brew.write(&mut saved);
            assert_eq!(Brew::read(&saved), brew);
        }
        assert_eq!(Brew::read(&Compound::new()), Brew::default());
    }

    #[test]
    fn the_gauges_follow_the_batch() {
        assert_eq!([0, 1, 10, 20].map(gauge), [0, 1, 9, 18]);
        assert_eq!([0, 400, 200, 1].map(arrow), [0, 0, 14, 27]);
        assert_eq!([0, 14, 2, 12].map(bubbles), [0, 29, 24, 0]);
    }

    #[test]
    fn reads_both_forms_of_a_potion() {
        let water = Some("minecraft:water".to_string());
        assert_eq!(PotionContents.decode(&Tag::String("minecraft:water".into())), water);
        assert_eq!(PotionContents.decode(&PotionContents.encode("minecraft:water".into())), water);
        assert_eq!(PotionContents.decode(&Tag::compound([("custom_color", Tag::Int(1))])), None);
    }
}
