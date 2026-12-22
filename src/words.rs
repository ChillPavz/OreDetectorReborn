// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! The action bar and the tooltip.
use mod_api::Text;
use mod_api::text::TextStyle;

use crate::ores;
use crate::scan::{Report, column_radius, down_reach, side_reach};
use crate::strain;
use crate::tank::{CAPACITY, Tank};

fn key(group: &str, name: &str) -> String {
    format!("{group}.ore_detector_reborn.{name}")
}

fn coloured(text: Text, colour: impl Into<String>) -> Text {
    let mut style = TextStyle::default();
    style.color = Some(colour.into());
    text.with_style(style)
}

fn ore_colour(ore: &str) -> String {
    format!("#{:06X}", ores::colour_of(ore))
}

/// The ore's name. One without a translation is written from its id.
fn ore_name(ore: &str) -> Text {
    let mut plain = ore.replace('_', " ");
    if let Some(first) = plain.get_mut(..1) {
        first.make_ascii_uppercase();
    }
    Text::translate_with_fallback(key("ore", ore), plain, Vec::new())
}

/// The name of a stack that carries an ore: "Iron Dust".
pub fn stack_name(item: &str, ore: &str, what: &str) -> Text {
    let plain = format!("{} {what}", ore_name(ore).plain());
    Text::translate_with_fallback(key("item", &format!("{item}.{ore}")), plain, Vec::new())
}

/// The parts with commas between them, which keep the plain colour.
fn list(parts: impl Iterator<Item = Text>) -> Text {
    let mut all = Text::literal("");
    for (i, part) in parts.enumerate() {
        if i > 0 {
            all = all.append(Text::literal(", "));
        }
        all = all.append(part);
    }
    all
}

pub fn no_liquid() -> Text {
    coloured(Text::translate(key("hud", "no_liquid"), Vec::new()), "gray")
}

/// What the scan found, all in red when the goggles were too strained to show it.
pub fn report(report: &Report, strained: bool) -> Text {
    if report.found.is_empty() {
        return coloured(Text::translate(key("hud", "none_multi"), Vec::new()), "gray");
    }
    let found = report.found.iter().map(|(ore, count)| {
        let entry = Text::literal(format!("{count} ")).append(ore_name(ore));
        if strained { entry } else { coloured(entry, ore_colour(ore)) }
    });
    let line = Text::translate(key("hud", "found_multi"), vec![list(found)]);
    let line = if strained { coloured(line, "red") } else { line };
    if report.ran_dry.is_empty() {
        return line;
    }
    let dry = report.ran_dry.iter().map(|ore| match strained {
        true => ore_name(ore),
        false => coloured(ore_name(ore), ore_colour(ore)),
    });
    let dry = Text::translate(key("hud", "ran_dry"), vec![list(dry)]);
    line.append(Text::literal(" ")).append(if strained { dry } else { coloured(dry, "gray") })
}

pub fn goggles(strain: i32) -> Vec<Text> {
    let about = coloured(Text::translate(key("tooltip", "goggles"), Vec::new()), "gray");
    let state = if strain <= 0 {
        coloured(Text::translate(key("tooltip", "strain_rested"), Vec::new()), "dark_gray")
    } else {
        let numbers = [strain, strain::MAX].map(|n| Text::literal(n.to_string())).to_vec();
        let colour = if strain >= strain::MAX { "red" } else { "gold" };
        coloured(Text::translate(key("tooltip", "strain"), numbers), colour)
    };
    vec![about, state]
}

pub fn full_bucket() -> Vec<Text> {
    let line = |name, colour: &str| coloured(Text::translate(key("tooltip", name), Vec::new()), colour);
    vec![line("nullified", "gray"), line("nullified_dispose", "dark_gray")]
}

pub fn tooltip(tank: &Tank) -> Vec<Text> {
    let number = |n: String| Text::literal(n);
    if tank.is_empty() {
        let empty = Text::translate(key("tooltip", "tank_empty"), Vec::new());
        return vec![coloured(empty, "gray")];
    }
    let amounts = vec![number(tank.total().to_string()), number(CAPACITY.to_string())];
    let mut lines = vec![coloured(Text::translate(key("tooltip", "tank"), amounts), "gray")];
    for (ore, amount) in tank.sorted() {
        let line = Text::literal(" ").append(ore_name(ore));
        let line = line.append(Text::literal(format!(": {amount}")));
        lines.push(coloured(line, ore_colour(ore)));
    }
    let types = tank.types();
    let width = column_radius(types) * 2 + 1;
    let range = [down_reach(types), side_reach(types), width, width];
    let range = range.map(|n| number(n.to_string())).to_vec();
    let range = Text::translate(key("tooltip", "range"), range);
    lines.push(coloured(range, "dark_gray"));
    lines
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::tank::tank;

    #[test]
    fn a_report_names_each_ore_in_its_colour() {
        let text = report(&Report { found: vec![("iron", 3), ("gold", 1)], ran_dry: vec!["gold"] }, false);
        let shown = format!("{text:?}");
        for part in ["found_multi", "3 ", "#D8D8D8", ", ", "#FCEE4B", "ran_dry"] {
            assert!(shown.contains(part), "{part} is missing: {shown}");
        }
        let text = format!("{:?}", report(&Report { found: vec![("iron", 3)], ran_dry: vec![] }, false));
        assert!(!text.contains("ran_dry"));
        assert!(format!("{:?}", report(&Report::default(), false)).contains("none_multi"));
    }

    #[test]
    fn strained_goggles_turn_the_whole_line_red() {
        let found = Report { found: vec![("iron", 3)], ran_dry: vec!["iron"] };
        let line = report(&found, true);
        assert_eq!(line.style.color.as_deref(), Some("red"));
        let shown = format!("{line:?}");
        assert_eq!(shown.matches("color: Some").count(), 1, "nothing overrides the red: {shown}");
        assert!(shown.contains("ran_dry"));
    }

    #[test]
    fn dust_and_liquid_are_named_after_their_ore() {
        assert_eq!(stack_name("crushed_ore", "tin", "Dust").plain(), "Tin Dust");
    }

    #[test]
    fn the_goggles_say_when_they_refuse() {
        let colour = |strain| goggles(strain)[1].style.color.clone().unwrap();
        assert_eq!([0, 1, 99, 100].map(colour), ["dark_gray", "gold", "gold", "red"]);
    }

    #[test]
    fn an_unknown_ore_is_written_from_its_id() {
        assert_eq!(ore_name("rose_quartz").plain(), "Rose quartz");
        assert_eq!(ore_name("").plain(), "");
    }

    #[test]
    fn the_tooltip_lists_the_tank_and_the_range() {
        let lines = tooltip(&tank(&[("iron", 100), ("coal", 200)]));
        assert_eq!(lines.len(), 4);
        assert_eq!(lines[1].plain(), " Coal: 200");
        let range = format!("{:?}", lines[3]);
        for number in ["\"16\"", "\"12\"", "\"5\""] {
            assert!(range.contains(number));
        }
        assert_eq!(tooltip(&Tank::default()).len(), 1);
    }
}
