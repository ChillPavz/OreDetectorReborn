// Copyright (c) 2026 ChillPavz. All rights reserved. See LICENSE.
//! Grinding a material into dust, at a grindstone: a menu of the mod's own, opened by sneaking.
//! The vanilla grindstone keeps its plain right click.
//!
//! What lies in the grinder is kept on the player, saved with them, so it is never lost: it comes back
//! when the menu closes, or at the next login. The dust shown is not a stored stack. Taking it uses
//! up one of the material in the same transaction, so there is no dust without a material.
use std::sync::{Arc, Mutex, MutexGuard};

use mod_api::{
    AttachedItems, AttachmentType, BlocklessMenuStillValidEvent, ClientHost, GuiDraw, Hand,
    Holder, Host, HostSide, HostTransaction, ITEM_ITEMS, ITEM_STACKS, Identifier,
    InteractionResult, ItemPlace, ItemResource, ItemStack, LoopContext, MenuPart, MenuReplace,
    MenuScreenDrawEvent, MenuScreenEvent, MenuSlotPlace, MenuSlotRulesEvent, PlaceProvider, PlayerRef, Registrar, ResourceHandler,
    RightClickBlockEvent, Screen, ServerHost, SoundSource, StackList, Text,
    Transaction,
};

use crate::liquid::{DUST, stack_of};
use crate::ores;

const MENU: &str = "ore_detector_reborn:grinder";
const GRINDSTONE: &str = "minecraft:grindstone";
const PLACE: &str = "ore_detector_reborn:grinder";
const INPUT: usize = 0;
const RESULT: usize = 1;
/// The most dust in one inventory slot.
const STACK: u32 = 64;

static SLOTS: AttachmentType<StackList<ItemResource>> = AttachmentType {
    namespace: "ore_detector_reborn",
    name: "grinder",
    default: Vec::new,
    codec: Some(ITEM_STACKS),
    copy_on_death: true,
    sync: false,
};

/// The grinder's two slots. In storage the second holds only what is left of a dust that was
/// taken in part.
struct Slots {
    player: u128,
    stored: AttachedItems,
}

impl Slots {
    fn new(player: u128) -> Option<Self> {
        let stored = AttachedItems::new(&SLOTS, Holder::Player(player), 2, 99, |_| true)?;
        Some(Self { player, stored })
    }

    /// The dust that one of the input makes.
    fn next_dust(&self, host: &mut dyn ServerHost) -> Option<(ItemResource, u32)> {
        let input = self.stored.resource(host, INPUT)?;
        let (ore, count) = ores::ground(&input.item().id(host))?;
        Some((ItemResource::of(&stack_of(host, DUST, ore, count)?), count))
    }

    fn result(&self, host: &mut dyn ServerHost) -> Option<(ItemResource, u32)> {
        match self.stored.resource(host, RESULT) {
            Some(rest) => Some((rest, self.stored.amount(host, RESULT))),
            None => self.next_dust(host),
        }
    }
}

impl ResourceHandler<ItemResource> for Slots {
    fn size(&self, _: &mut dyn ServerHost) -> usize {
        2
    }

    fn resource(&self, host: &mut dyn ServerHost, index: usize) -> Option<ItemResource> {
        match index {
            RESULT => self.result(host).map(|(dust, _)| dust),
            _ => self.stored.resource(host, index),
        }
    }

    fn amount(&self, host: &mut dyn ServerHost, index: usize) -> u32 {
        match index {
            RESULT => self.result(host).map_or(0, |(_, amount)| amount),
            _ => self.stored.amount(host, index),
        }
    }

    fn capacity(&self, host: &mut dyn ServerHost, index: usize, resource: &ItemResource) -> u32 {
        self.stored.capacity(host, index, resource)
    }

    fn is_valid(&self, host: &mut dyn ServerHost, index: usize, resource: &ItemResource) -> bool {
        index == INPUT && ores::ground(&resource.item().id(host)).is_some()
    }

    fn insert(
        &self,
        host: &mut dyn ServerHost,
        tx: &Transaction,
        index: usize,
        resource: &ItemResource,
        amount: u32,
    ) -> u32 {
        match self.is_valid(host, index, resource) {
            true => self.stored.insert(host, tx, index, resource, amount),
            false => 0,
        }
    }

    fn extract(
        &self,
        host: &mut dyn ServerHost,
        tx: &Transaction,
        index: usize,
        resource: &ItemResource,
        amount: u32,
    ) -> u32 {
        if index != RESULT || self.stored.resource(host, RESULT).is_some() {
            return self.stored.extract(host, tx, index, resource, amount);
        }
        let Some((dust, made)) = self.next_dust(host).filter(|(dust, _)| dust == resource) else {
            return 0;
        };
        let taken = amount.min(made);
        let Some(input) = self.stored.resource(host, INPUT).filter(|_| taken > 0) else {
            return 0;
        };
        // An answer other than what was asked for is undone by the caller, with all of this.
        if self.stored.extract(host, tx, INPUT, &input, 1) != 1
            || self.stored.insert(host, tx, RESULT, &dust, made - taken) != made - taken
        {
            return 0;
        }
        let left = self.stored.amount(host, INPUT);
        if let Some(open) = open_menus().iter_mut().find(|open| open.player == self.player) {
            open.ground = Some(left);
        }
        taken
    }
}

/// An open grinder.
struct Open {
    player: u128,
    window: i32,
    dimension: Option<Identifier>,
    pos: [i32; 3],
    /// Dust was taken since the last tick, and this much input was left then.
    ground: Option<u32>,
}

static OPEN: Mutex<Vec<Open>> = Mutex::new(Vec::new());

fn open_menus() -> MutexGuard<'static, Vec<Open>> {
    OPEN.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
}

/// A menu's slots are backed through a stack at a place. This place always holds a grindstone, and
/// what is in that grindstone are the player's two slots.
struct Grindstone;

fn place_key(player: u128) -> u64 {
    player as u64 ^ (player >> 64) as u64
}

impl PlaceProvider for Grindstone {
    fn stack(&self, host: &mut dyn ServerHost, _: u64) -> Option<ItemStack> {
        Some(ItemStack::of(host.item_key(&Identifier::parse(GRINDSTONE).ok()?)?))
    }

    fn insert(&self, _: &mut dyn ServerHost, _: &Transaction, _: u64, _: &ItemResource, _: u32) -> u32 {
        0
    }

    fn extract(&self, _: &mut dyn ServerHost, _: &Transaction, _: u64, _: &ItemResource, _: u32) -> u32 {
        0
    }
}

pub fn register(registrar: &mut dyn Registrar) {
    registrar.place_provider(PLACE, Arc::new(Grindstone));
    registrar.item_capability(&ITEM_ITEMS, GRINDSTONE, |_, at| {
        let ItemPlace::Mod { provider: PLACE, key } = at else {
            return None;
        };
        let player = open_menus().iter().map(|open| open.player).find(|p| place_key(*p) == *key)?;
        Some(Box::new(Slots::new(player)?) as Box<dyn ResourceHandler<ItemResource>>)
    });
    registrar.menu_part(MENU, Grinder);
}

/// Sneaking with a material or an empty main hand opens the grinder, on both sides. What the off
/// hand holds does not matter.
pub fn right_click(host: HostSide<'_>, event: &mut RightClickBlockEvent<'_>) {
    let click = event.click;
    if click.hand != Hand::Main {
        return;
    }
    let read: &dyn Host = match &host {
        HostSide::Server(host) => &**host,
        HostSide::Client(host) => &**host,
    };
    let Some(player) = read.player(click.player) else {
        return;
    };
    let grindable = |stack: &ItemStack| ores::ground(&stack.item().id(read)).is_some();
    let at_grindstone = || {
        let block = player.level(read)?.block(read, click.pos)?;
        Some(block.id(read) == GRINDSTONE)
    };
    if player.entity().is_shift_key_down(read) != Some(true)
        || !click.stack.is_none_or(grindable)
        || at_grindstone() != Some(true)
    {
        return;
    }
    event.cancelled = true;
    *event.cancellation_result = InteractionResult::Success;
    if let HostSide::Server(host) = host {
        open(host, player, click.pos);
    }
}

fn open(host: &mut dyn ServerHost, player: PlayerRef, pos: [i32; 3]) {
    let Some(menu) = host.menu_keys().into_iter().find(|key| key.id(host) == MENU) else {
        return;
    };
    let title = Text::translate("container.ore_detector_reborn.grind", Vec::new());
    let window = player.open_mod_menu(host, menu, title, Vec::new(), None, MenuReplace::CloseFirst);
    let window = match window {
        Ok(Some(window)) => window,
        Ok(None) => return,
        Err(refusal) => {
            eprintln!("ore_detector_reborn: the grinder did not open: {refusal:?}");
            return;
        }
    };
    let id = player.uuid();
    let dimension = player.dimension(host);
    open_menus().retain(|open| open.player != id);
    open_menus().push(Open { player: id, window, dimension, pos, ground: None });
    let slot = |slot| MenuSlotPlace::ModItem { provider: PLACE, key: place_key(id), slot };
    let places = vec![slot(INPUT), slot(RESULT).into_result()];
    if let Err(refusal) = player.back_mod_menu_slots(host, window, places) {
        eprintln!("ore_detector_reborn: the grinder has no slots: {refusal:?}");
    }
}

/// Finish what the last clicks ground, and close a grinder whose grindstone is gone or in another
/// dimension.
pub fn tick(host: &mut dyn ServerHost) {
    if open_menus().is_empty() {
        return;
    }
    let ground: Vec<_> = open_menus()
        .iter_mut()
        .filter_map(|open| Some((open.player, open.ground.take()?)))
        .collect();
    for (player, left) in ground {
        after_grinding(host, player, left);
    }
    let gone = |host: &dyn Host, open: &Open| {
        let player = host.player(open.player)?;
        let level = player.level(host)?;
        let there = player.dimension(host) == open.dimension
            && level.block(host, open.pos).is_some_and(|block| block.id(host) == GRINDSTONE);
        (!there).then_some(player)
    };
    let gone: Vec<_> = open_menus().iter().filter_map(|open| gone(host, open)).collect();
    for player in gone {
        host.close_menu(player.uuid());
    }
}

pub fn closed(host: &mut dyn ServerHost, player: u128, window: i32) {
    let ours = |open: &Open| open.player == player && open.window == window;
    if !open_menus().iter().any(ours) {
        return;
    }
    open_menus().retain(|open| !ours(open));
    give_back(host, player);
}

/// Return what was left in the grinder.
pub fn give_back(host: &mut dyn ServerHost, id: u128) {
    let (Some(slots), Some(player)) = (Slots::new(id), host.player(id)) else {
        return;
    };
    let stored = &slots.stored;
    // Refused while the player is leaving: then it waits for the next login.
    let _ = host.transaction(|host, tx| {
        for slot in [RESULT, INPUT] {
            let amount = stored.amount(host, slot);
            let Some(held) = stored.resource(host, slot) else {
                continue;
            };
            let stack = held.to_stack(amount).ok_or(())?;
            if stored.extract(host, tx, slot, &held, amount) != amount {
                return Err(());
            }
            player.give_stack(host, stack).map_err(drop)?;
        }
        Ok(())
    });
}

/// The sound of a grind, and after a shift-click the rest of the input. The game does not say how a
/// slot was clicked, but only a shift-click leaves the cursor empty.
fn after_grinding(host: &mut dyn ServerHost, id: u128, left: u32) {
    let (Some(slots), Some(player)) = (Slots::new(id), host.player(id)) else {
        return;
    };
    if slots.stored.amount(host, INPUT) != left {
        return; // The take was undone.
    }
    let carried = player.container_menu(host).and_then(|menu| menu.carried(host));
    if carried == Some(None) {
        while host.transaction(|host, tx| grind_one(host, tx, id, &slots)).is_ok() {}
        if let Some(open) = open_menus().iter_mut().find(|open| open.player == id) {
            open.ground = None;
        }
    }
    if let (Some(level), Some(at)) = (player.level(host), player.entity().position(host)) {
        let sound = "minecraft:block.grindstone.use";
        level.play_sound(host, sound, at, SoundSource::Blocks, 1.0, 1.0);
    }
}

/// Move one dust to the inventory. An error changes nothing.
fn grind_one(
    host: &mut dyn ServerHost,
    tx: &Transaction,
    player: u128,
    slots: &Slots,
) -> Result<(), ()> {
    let (dust, made) = slots.result(host).ok_or(())?;
    if slots.extract(host, tx, RESULT, &dust, made) != made {
        return Err(());
    }
    let mut left = made;
    for merge in [true, false] {
        for slot in 0..36 {
            let to = ItemPlace::PlayerSlot { player, slot };
            let here = to.resource(host);
            if left > 0 && if merge { here.as_ref() == Some(&dust) } else { here.is_none() } {
                // More than fits would be thrown on the ground.
                let room = STACK.saturating_sub(to.amount(host));
                left -= to.insert(host, tx, &dust, left.min(room));
            }
        }
    }
    (left == 0).then_some(()).ok_or(())
}

struct Grinder;

#[mod_api::horizon_mod]
impl MenuPart for Grinder {
    fn menu_slot_rules(&self, host: &dyn Host, event: &mut MenuSlotRulesEvent<'_>) {
        if event.container == mod_api::MenuContainer::Main && event.slot == INPUT {
            event.may_place &= ores::ground(&event.stack.item().id(host)).is_some();
        }
    }

    fn blockless_menu_still_valid(
        &self,
        _: &dyn LoopContext,
        event: &mut BlocklessMenuStillValidEvent<'_>,
    ) {
        let near = |open: &Open| {
            let centre = open.pos.map(|v| f64::from(v) + 0.5);
            crate::highlight::distance_squared(centre, event.eye) <= 64.0
        };
        // Unknown for the moment between opening and the backing of the slots.
        let menus = open_menus();
        let open = menus.iter().find(|open| open.player == event.player);
        event.valid &= open.is_none_or(near);
    }

    fn menu_screen(&self, _: &dyn ClientHost, _: &mut MenuScreenEvent<'_>) -> Option<Screen> {
        let slot = |x| Some([x, 32.0]);
        Some(Screen {
            width: 176.0,
            height: 166.0,
            slots: vec![slot(49.0), slot(129.0)],
            inventory_y: 84.0,
            inventory_x: 8.0,
            own_background: true,
            ..Screen::default()
        })
    }

    fn menu_screen_draw(&self, _: &dyn ClientHost, event: &mut MenuScreenDrawEvent<'_>) {
        // The game's grindstone, and over it our two slots.
        let screens = [
            "minecraft:textures/gui/container/grindstone.png",
            "ore_detector_reborn:textures/gui/container/grinder_slots.png",
        ];
        let draws = screens.into_iter().filter_map(|name| Identifier::parse(name).ok()).map(|id| GuiDraw::Texture {
            id,
            x: event.origin[0] as i32,
            y: event.origin[1] as i32,
            w: 176,
            h: 166,
            uv: [0.0, 0.0],
            src: [176, 166],
            tex: [256, 256],
            color: u32::MAX,
        });
        let _ = event.draw.gui_paint_checked(&draws.collect::<Vec<_>>());
    }
}
