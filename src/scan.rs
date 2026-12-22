// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! What a scan looks at and what it costs. No game calls, so all of it is unit tested.
use crate::highlight::{Block, Ore, distance_squared};
use crate::tank::Tank;

pub type Pos = [i32; 3];

/// Base reach in blocks; one liquid reaches three times as far down, two reach twice as far.
const REACH_STEP: i32 = 8;

pub fn down_reach(types: usize) -> i32 {
    REACH_STEP * (4 - types.clamp(1, 3) as i32)
}

/// Sideways and up.
pub fn side_reach(types: usize) -> i32 {
    down_reach(types) * 3 / 4
}

/// Half the width of the scanned column: 3x3, 5x5, then 7x7 as more liquids are loaded.
pub fn column_radius(types: usize) -> i32 {
    types.clamp(1, 3) as i32
}

/// The blocks a scan looks at, from the clicked block inwards. `face` is the clicked side.
pub fn column(clicked: Pos, face: Pos, types: usize) -> impl Iterator<Item = Pos> {
    let into = face.map(|v| -v);
    let reach = if into[1] < 0 { down_reach(types) } else { side_reach(types) };
    let radius = column_radius(types);
    // The two axes across the beam.
    let across: Vec<usize> = (0..3).filter(|axis| into[*axis] == 0).collect();
    let (first, second) = (across[0], across[1]);
    (0..reach).flat_map(move |depth| {
        (-radius..=radius).flat_map(move |a| {
            (-radius..=radius).map(move |b| {
                let mut pos = clicked;
                for axis in 0..3 {
                    pos[axis] += into[axis] * depth;
                }
                pos[first] += a;
                pos[second] += b;
                pos
            })
        })
    })
}

/// The first and last block of a scan's column.
pub fn bounds(clicked: Pos, face: Pos, types: usize) -> (Pos, Pos) {
    let edge = |pick: fn(i32, i32) -> i32| {
        column(clicked, face, types).fold(clicked, |a, b| [0, 1, 2].map(|i| pick(a[i], b[i])))
    };
    (edge(i32::min), edge(i32::max))
}

/// The blocks to highlight: only what was paid for, the nearest first, `most` in all.
pub fn nearest(ores: &[(Pos, &'static str)], report: &Report, eye: [f64; 3], most: usize) -> Vec<Ore> {
    let mut ores = ores.to_vec();
    let distance = |pos: Pos| distance_squared(pos.map(|v| f64::from(v) + 0.5), eye);
    ores.sort_by(|(a, _), (b, _)| distance(*a).total_cmp(&distance(*b)));
    let mut left = report.found.clone();
    let mut shown: Vec<Ore> = Vec::new();
    let paid = ores.into_iter().filter(|(_, ore)| {
        let left = left.iter_mut().find(|(name, left)| name == ore && *left > 0);
        left.map(|(_, left)| *left -= 1).is_some()
    });
    for (pos, ore) in paid.take(most) {
        match shown.iter_mut().find(|group| group.name == ore) {
            Some(group) => group.blocks.push(Block::from(pos)),
            None => shown.push(Ore { name: ore.into(), blocks: vec![pos.into()] }),
        }
    }
    shown
}

/// What a scan tells the player.
#[derive(Debug, Default, PartialEq, Eq)]
pub struct Report {
    /// Ores and how many blocks of each were paid for, in the order they were found.
    pub found: Vec<(&'static str, u32)>,
    /// Ores whose charge this scan used up before it covered every block.
    pub ran_dry: Vec<&'static str>,
}

impl Report {
    /// How many ore blocks it reports.
    pub fn total(&self) -> u32 {
        self.found.iter().map(|(_, count)| count).sum()
    }
}

/// Count the ores the tank holds, and pay one millibucket for each block reported.
pub fn scan(tank: &mut Tank, ores: impl Iterator<Item = &'static str>) -> Report {
    let mut seen: Vec<(&'static str, u32)> = Vec::new();
    for ore in ores.filter(|ore| tank.amount(ore) > 0) {
        match seen.iter_mut().find(|(name, _)| *name == ore) {
            Some((_, count)) => *count += 1,
            None => seen.push((ore, 1)),
        }
    }
    let mut report = Report::default();
    for (ore, count) in seen {
        let paid = count.min(tank.amount(ore));
        if paid < count {
            report.ran_dry.push(ore);
        }
        tank.drain(ore, paid);
        report.found.push((ore, paid));
    }
    report
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::tank::tank;

    fn extent(face: Pos, types: usize) -> (usize, Pos, Pos) {
        let all: Vec<Pos> = column([10, 20, 30], face, types).collect();
        let mut unique = all.clone();
        unique.sort();
        unique.dedup();
        assert_eq!(unique.len(), all.len());
        let (first, last) = bounds([10, 20, 30], face, types);
        (all.len(), first, last)
    }

    #[test]
    fn reach_and_width_trade_off() {
        let row = |types| (down_reach(types), side_reach(types), column_radius(types));
        assert_eq!(row(1), (24, 18, 1));
        assert_eq!(row(2), (16, 12, 2));
        assert_eq!(row(3), (8, 6, 3));
        assert_eq!(row(5), (8, 6, 3));
    }

    #[test]
    fn clicking_the_top_scans_down_from_the_clicked_block() {
        assert_eq!(extent([0, 1, 0], 1), (24 * 9, [9, -3, 29], [11, 20, 31]));
    }

    #[test]
    fn clicking_the_underside_scans_up_at_the_side_reach() {
        assert_eq!(extent([0, -1, 0], 2), (12 * 25, [8, 20, 28], [12, 31, 32]));
    }

    #[test]
    fn clicking_a_wall_scans_into_it() {
        assert_eq!(extent([1, 0, 0], 1), (18 * 9, [-7, 19, 29], [10, 21, 31]));
        assert_eq!(extent([-1, 0, 0], 1), (18 * 9, [10, 19, 29], [27, 21, 31]));
        assert_eq!(extent([0, 0, 1], 3), (6 * 49, [7, 17, 25], [13, 23, 30]));
        assert_eq!(extent([0, 0, -1], 3), (6 * 49, [7, 17, 30], [13, 23, 35]));
    }

    #[test]
    fn the_highlight_shows_the_nearest_of_what_was_paid_for() {
        let found = [([0, 9, 0], "iron"), ([0, 1, 0], "iron"), ([0, 5, 0], "iron"), ([0, 2, 0], "gold")];
        let report = Report { found: vec![("iron", 2)], ran_dry: vec!["iron"] };
        let heights = |most| {
            let shown = nearest(&found, &report, [0.5, 0.0, 0.5], most);
            assert!(shown.iter().all(|ore| ore.name == "iron"));
            shown.into_iter().flat_map(|ore| ore.blocks).map(|b| b.y).collect::<Vec<_>>()
        };
        assert_eq!(heights(340), [1, 5]);
        assert_eq!(heights(1), [1]);
        assert_eq!(report.total(), 2);
    }

    #[test]
    fn only_loaded_ores_are_reported_and_paid_for() {
        let mut t = tank(&[("iron", 10), ("coal", 4)]);
        let report = scan(&mut t, ["iron", "gold", "coal", "iron"].into_iter());
        assert_eq!(report.found, [("iron", 2), ("coal", 1)]);
        assert_eq!(report.ran_dry, [""; 0]);
        assert_eq!(t, tank(&[("iron", 8), ("coal", 3)]));
    }

    #[test]
    fn a_short_charge_reports_what_it_paid_for_and_runs_dry() {
        let mut t = tank(&[("iron", 2)]);
        let report = scan(&mut t, ["iron"; 5].into_iter());
        assert_eq!(report, Report { found: vec![("iron", 2)], ran_dry: vec!["iron"] });
        assert!(t.is_empty());
    }

    #[test]
    fn an_exact_charge_is_spent_without_running_dry() {
        let mut t = tank(&[("iron", 2)]);
        let report = scan(&mut t, ["iron"; 2].into_iter());
        assert_eq!(report, Report { found: vec![("iron", 2)], ran_dry: vec![] });
        assert!(t.is_empty());
    }

    #[test]
    fn nothing_found_costs_nothing() {
        let mut t = tank(&[("iron", 2)]);
        assert_eq!(scan(&mut t, ["coal"].into_iter()), Report::default());
        assert_eq!(t, tank(&[("iron", 2)]));
    }
}
