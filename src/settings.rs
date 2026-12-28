// Copyright (c) 2026 chillpavz. All rights reserved. See LICENSE.
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! The mod's options, on its page in Options > Mods: the Java edition's, with its limits and defaults.
//! In multiplayer the server's own values decide what a scan does and costs.
use std::sync::atomic::{AtomicBool, AtomicI32, Ordering};

use mod_api::{Host, Registrar, SettingSpec};

pub struct Setting {
    key: &'static str,
    least: i32,
    most: i32,
    step: i32,
    default: i32,
    value: AtomicI32,
}

impl Setting {
    const fn new(key: &'static str, least: i32, most: i32, step: i32, default: i32) -> Self {
        Self { key, least, most, step, default, value: AtomicI32::new(default) }
    }

    /// A value as the game keeps it, held to the limits.
    fn parse(&self, text: &str) -> Option<i32> {
        let value = text.trim().parse::<f64>().ok().filter(|value| value.is_finite())?;
        Some((value.round() as i32).clamp(self.least, self.most))
    }

    pub fn get(&self) -> i32 {
        self.value.load(Ordering::Relaxed)
    }

    /// `base` times this percentage, and never nothing.
    pub fn percent_of(&self, base: u32) -> u32 {
        scale(base, self.get() as f64 / 100.0)
    }

    /// `base` ticks at this percentage of the speed, and never none.
    pub fn at_speed(&self, base: i32) -> i32 {
        scale(base as u32, 100.0 / self.get() as f64) as i32
    }
}

fn scale(base: u32, by: f64) -> u32 {
    (f64::from(base) * by).round().max(1.0) as u32
}

/// Blocks. One liquid reaches three times as far down, two reach twice as far.
pub static REACH_STEP: Setting = Setting::new("reach_step", 4, 8, 1, 8);
pub static COOLDOWN_TICKS: Setting = Setting::new("cooldown_ticks", 0, 200, 5, 100);
pub static SOUND_VOLUME: Setting = Setting::new("sound_volume_percent", 0, 100, 5, 40);
pub static BOTTLE_YIELD: Setting = Setting::new("bottle_yield_percent", 25, 400, 25, 100);
pub static POUR_SPEED: Setting = Setting::new("pour_speed_percent", 25, 400, 25, 100);
pub static HASTE_SECONDS: Setting = Setting::new("haste_seconds", 0, 30, 1, 12);
pub static HIGHLIGHT_SECONDS: Setting = Setting::new("highlight_seconds", 1, 60, 1, 12);
pub static VOLUME_SECONDS: Setting = Setting::new("volume_seconds", 0, 10, 1, 2);
pub static NAUSEA_SECONDS: Setting = Setting::new("nausea_seconds", 0, 15, 1, 10);
pub static STRAIN_PER_SCAN: Setting = Setting::new("strain_per_scan", 5, 25, 1, 20);
/// Ticks for one point of strain to bleed off.
pub static STRAIN_DECAY_TICKS: Setting = Setting::new("strain_decay_ticks", 5, 100, 5, 10);

/// Skin pixels up or down from Steve's eyes. Each player's own game decides how it draws goggles.
pub static GOGGLES_HEIGHT: Setting = Setting::new("goggles_height", -3, 2, 1, 0);

static ALL: [&Setting; 12] = [
    &REACH_STEP,
    &COOLDOWN_TICKS,
    &SOUND_VOLUME,
    &BOTTLE_YIELD,
    &POUR_SPEED,
    &HASTE_SECONDS,
    &HIGHLIGHT_SECONDS,
    &VOLUME_SECONDS,
    &NAUSEA_SECONDS,
    &STRAIN_PER_SCAN,
    &STRAIN_DECAY_TICKS,
    &GOGGLES_HEIGHT,
];

static LOADED: AtomicBool = AtomicBool::new(false);

pub fn register(registrar: &mut dyn Registrar) {
    for setting in ALL {
        let label = format!("setting.ore_detector_reborn.{}", setting.key);
        let mut spec = SettingSpec::range(
            setting.key,
            label.as_str(),
            f64::from(setting.least),
            f64::from(setting.most),
            f64::from(setting.step),
            f64::from(setting.default),
        );
        spec.tooltip = Some(format!("{label}.tooltip"));
        if let Err(refusal) = registrar.register_setting(spec) {
            eprintln!("ore_detector_reborn: no setting {}: {refusal:?}", setting.key);
        }
    }
}

/// Read what the player chose, once: either half of the game may be the first to run.
pub fn load(host: &dyn Host) {
    if !LOADED.swap(true, Ordering::Relaxed) {
        read(host);
    }
}

pub fn read(host: &dyn Host) {
    for setting in ALL {
        let written = host.setting("ore_detector_reborn", setting.key);
        if let Some(value) = written.and_then(|text| setting.parse(&text)) {
            setting.value.store(value, Ordering::Relaxed);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_default_is_on_its_slider() {
        for s in ALL {
            assert!((s.least..=s.most).contains(&s.default), "{}", s.key);
            assert_eq!((s.default - s.least) % s.step, 0, "{}", s.key);
            assert_eq!((s.most - s.least) % s.step, 0, "{}", s.key);
        }
    }

    #[test]
    fn a_written_value_is_held_to_the_limits() {
        let read = |text| REACH_STEP.parse(text);
        assert_eq!([read("6"), read("6.0\n"), read("99"), read("-3")], [Some(6), Some(6), Some(8), Some(4)]);
        assert_eq!([read(""), read("far"), read("NaN")], [None; 3]);
    }

    #[test]
    fn scaling_never_reaches_nothing() {
        assert_eq!([scale(165, 1.0), scale(45, 0.5), scale(1, 0.25)], [165, 23, 1]);
        assert_eq!((POUR_SPEED.at_speed(32), BOTTLE_YIELD.percent_of(12)), (32, 12));
    }
}
