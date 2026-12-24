// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! What the last scan left on the screen: the outline of the box it searched, for everybody, and
//! with the goggles on the ore blocks it reported. The client draws what the server sent and never
//! looks for ore itself.
use mod_api::{DrawError, PayloadCodec, WorldDepth, WorldDrawContext, WorldLine, WorldQuad};

use crate::ores;

/// Highlights fade over their last second, the outline over its last half.
const FADE: f32 = 20.0;
const OUTLINE_FADE: f32 = 10.0;
const FILL_ALPHA: f32 = 90.0;
const LINE_ALPHA: f32 = 220.0;
const LINE_WIDTH: f32 = 1.5;
const OUTLINE_ALPHA: f32 = 170.0;
const OUTLINE_WIDTH: f32 = 2.0;
const OUTLINE_COLOUR: u32 = 0x9FE8E0;
/// Keeps a box clear of the block's own faces.
const PADDING: f64 = 0.02;

/// The most boxes to send: a view takes 4,096 lines, a box is 12 and the outline another 12.
pub const MAX_BOXES: usize = 340;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PayloadCodec)]
pub struct BlockAt {
    pub x: i32,
    pub y: i32,
    pub z: i32,
}

impl From<[i32; 3]> for BlockAt {
    fn from([x, y, z]: [i32; 3]) -> Self {
        Self { x, y, z }
    }
}

impl BlockAt {
    fn corner(self) -> [f64; 3] {
        [self.x, self.y, self.z].map(f64::from)
    }
}

/// The box a scan searched, by its first and last block.
#[derive(Clone, Debug, PayloadCodec)]
pub struct Searched {
    pub first: BlockAt,
    pub last: BlockAt,
    pub ticks: i32,
}

#[derive(Clone, Debug, PayloadCodec)]
pub struct Ore {
    pub name: String,
    pub blocks: Vec<BlockAt>,
}

/// The ore blocks a scan reported.
#[derive(Clone, Debug, PayloadCodec)]
pub struct Found {
    pub clicked: BlockAt,
    /// How far from `clicked` the player may go before the highlight drops.
    pub leave: i32,
    pub ticks: i32,
    pub ores: Vec<Ore>,
}

/// The player, as far as the highlight cares.
pub struct Wearer<'a> {
    pub now: i64,
    pub dimension: &'a str,
    pub eye: [f64; 3],
    pub goggles: bool,
}

/// Something shown for a while in one dimension. The clock starts at the first tick that sees it.
struct Timed<T> {
    what: T,
    ticks: i32,
    started: Option<(i64, String)>,
}

impl<T> Timed<T> {
    fn new(what: T, ticks: i32) -> Self {
        Self { what, ticks, started: None }
    }

    fn left(&self, now: f64) -> f32 {
        let start = self.started.as_ref().map_or(now, |(start, _)| *start as f64);
        (start + f64::from(self.ticks) - now) as f32
    }

    /// Whether it still shows.
    fn tick(&mut self, now: i64, dimension: &str) -> bool {
        let (_, place) = self.started.get_or_insert_with(|| (now, dimension.into()));
        place == dimension && self.left(now as f64) > 0.0
    }
}

#[derive(Default)]
pub struct Highlight {
    searched: Option<Timed<Searched>>,
    found: Option<Timed<Found>>,
}

impl Highlight {
    pub const fn new() -> Self {
        Self { searched: None, found: None }
    }

    /// A later scan replaces an earlier one.
    pub fn show_searched(&mut self, searched: Searched) {
        let ticks = searched.ticks;
        self.searched = Some(Timed::new(searched, ticks));
    }

    pub fn show_found(&mut self, found: Found) {
        let ticks = found.ticks;
        self.found = Some(Timed::new(found, ticks));
    }

    /// Drop what has run out, or belongs to another dimension. The ore also needs the goggles to
    /// stay on and the player to stay near.
    pub fn tick(&mut self, wearer: &Wearer<'_>) {
        let Wearer { now, dimension, .. } = *wearer;
        self.searched.take_if(|shown| !shown.tick(now, dimension));
        self.found.take_if(|shown| {
            let centre = shown.what.clicked.corner().map(|v| v + 0.5);
            let leave = f64::from(shown.what.leave);
            let near = distance_squared(centre, wearer.eye) <= leave * leave;
            !(shown.tick(now, dimension) && wearer.goggles && near)
        });
    }

    pub fn draw(&self, now: f64, draw: &mut dyn WorldDrawContext) -> Result<(), DrawError> {
        let (lines, quads) = self.shapes(now);
        draw.quads(&quads)?;
        draw.lines(&lines)
    }

    fn shapes(&self, now: f64) -> (Vec<WorldLine>, Vec<WorldQuad>) {
        let (mut lines, mut quads) = (Vec::new(), Vec::new());
        if let Some(shown) = &self.found {
            let fade = (shown.left(now) / FADE).clamp(0.0, 1.0);
            for ore in &shown.what.ores {
                let rgb = ores::colour_of(&ore.name);
                let (line, fill) = (argb(LINE_ALPHA * fade, rgb), argb(FILL_ALPHA * fade, rgb));
                for block in ore.blocks.iter().take(MAX_BOXES) {
                    let low = block.corner().map(|v| v - PADDING);
                    let high = block.corner().map(|v| v + 1.0 + PADDING);
                    lines.extend(edges(low, high, line, LINE_WIDTH));
                    quads.extend(faces(low, high, fill));
                }
            }
        }
        if let Some(shown) = &self.searched {
            let fade = (shown.left(now) / OUTLINE_FADE).clamp(0.0, 1.0);
            let high = shown.what.last.corner().map(|v| v + 1.0);
            let colour = argb(OUTLINE_ALPHA * fade, OUTLINE_COLOUR);
            lines.extend(edges(shown.what.first.corner(), high, colour, OUTLINE_WIDTH));
        }
        (lines, quads)
    }
}

pub fn distance_squared(a: [f64; 3], b: [f64; 3]) -> f64 {
    (0..3).map(|axis| (a[axis] - b[axis]).powi(2)).sum()
}

fn argb(alpha: f32, rgb: u32) -> u32 {
    (alpha.round() as u32) << 24 | rgb
}

/// The corner of a box that is high on the axes whose bit is set.
fn corner(low: [f64; 3], high: [f64; 3], bits: usize) -> [f64; 3] {
    [0, 1, 2].map(|axis| if bits >> axis & 1 == 1 { high[axis] } else { low[axis] })
}

fn edges(low: [f64; 3], high: [f64; 3], colour: u32, width: f32) -> impl Iterator<Item = WorldLine> {
    (0..3).flat_map(move |axis| {
        (0..8).filter(move |bits| bits >> axis & 1 == 0).map(move |bits| {
            let (from, to) = (corner(low, high, bits), corner(low, high, bits | 1 << axis));
            WorldLine::new(from, to, colour, width, WorldDepth::ThroughWalls)
        })
    })
}

fn faces(low: [f64; 3], high: [f64; 3], colour: u32) -> impl Iterator<Item = WorldQuad> {
    (0..3).flat_map(move |axis| {
        let (a, b) = (1 << ((axis + 1) % 3), 1 << ((axis + 2) % 3));
        [0, 1 << axis].into_iter().map(move |side| {
            let corners = [side, side | a, side | a | b, side | b];
            let corners = corners.map(|bits| corner(low, high, bits));
            WorldQuad::new(corners, colour, WorldDepth::ThroughWalls)
        })
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    const HERE: &str = "minecraft:overworld";

    fn wearer(now: i64) -> Wearer<'static> {
        Wearer { now, dimension: HERE, eye: [0.5, 2.5, 0.5], goggles: true }
    }

    fn shown() -> Highlight {
        let mut highlight = Highlight::new();
        let block = BlockAt { x: 0, y: 0, z: 0 };
        let gold = Ore { name: "gold".into(), blocks: vec![block, BlockAt { x: 4, ..block }] };
        highlight.show_found(Found { clicked: block, leave: 10, ticks: 240, ores: vec![gold] });
        highlight.show_searched(Searched { first: block, last: BlockAt { x: 2, y: 3, z: 4 }, ticks: 40 });
        highlight.tick(&wearer(100));
        highlight
    }

    fn counts(highlight: &Highlight, now: f64) -> (usize, usize) {
        let (lines, quads) = highlight.shapes(now);
        (lines.len(), quads.len())
    }

    #[test]
    fn a_box_has_twelve_edges_and_six_flat_faces() {
        let (low, high) = ([0.0; 3], [1.0, 2.0, 3.0]);
        let edges: Vec<_> = edges(low, high, 0, 1.0).collect();
        let length = |line: &WorldLine| distance_squared(line.from, line.to).sqrt();
        assert_eq!(edges.len(), 12);
        assert_eq!(edges.iter().map(length).sum::<f64>(), 4.0 * (1.0 + 2.0 + 3.0));
        let faces: Vec<_> = faces(low, high, 0).collect();
        assert_eq!(faces.len(), 6);
        for face in &faces {
            let flat = |axis: usize| face.corners.iter().all(|c| c[axis] == face.corners[0][axis]);
            assert_eq!((0..3).filter(|axis| flat(*axis)).count(), 1);
            // Around the edge, not across it: each step moves along one axis.
            for i in 0..4 {
                let (a, b) = (face.corners[i], face.corners[(i + 1) % 4]);
                assert_eq!((0..3).filter(|axis| a[*axis] != b[*axis]).count(), 1);
            }
        }
    }

    #[test]
    fn everything_is_drawn_through_walls_within_the_budget() {
        let (lines, quads) = shown().shapes(100.0);
        assert_eq!((lines.len(), quads.len()), (2 * 12 + 12, 2 * 6));
        assert!(lines.iter().all(|line| line.depth == WorldDepth::ThroughWalls));
        assert!(quads.iter().all(|quad| quad.depth == WorldDepth::ThroughWalls));
        assert_eq!((lines[0].color, quads[0].color), (0xDCFCEE4B, 0x5AFCEE4B));
        assert_eq!(lines[24].color, 0xAA9FE8E0);
        assert_eq!(lines[24].to, [3.0, 0.0, 0.0]);
        assert!((MAX_BOXES + 1) * 12 <= 4096);
    }

    #[test]
    fn the_outline_ends_before_the_ore_and_both_fade() {
        let mut highlight = shown();
        highlight.tick(&wearer(139));
        assert_eq!(counts(&highlight, 139.0), (36, 12));
        assert_eq!(highlight.shapes(135.0).0[24].color >> 24, 85);
        highlight.tick(&wearer(140));
        assert_eq!(counts(&highlight, 140.0), (24, 12));
        assert_eq!(highlight.shapes(330.0).0[0].color >> 24, 110);
        highlight.tick(&wearer(339));
        assert_eq!(counts(&highlight, 339.0), (24, 12));
        highlight.tick(&wearer(340));
        assert_eq!(counts(&highlight, 340.0), (0, 0));
    }

    #[test]
    fn taking_the_goggles_off_hides_the_ore_only() {
        let mut highlight = shown();
        highlight.tick(&Wearer { goggles: false, ..wearer(101) });
        highlight.tick(&wearer(102));
        assert_eq!(counts(&highlight, 102.0), (12, 0));
    }

    #[test]
    fn walking_away_hides_the_ore_only() {
        let mut highlight = shown();
        highlight.tick(&Wearer { eye: [0.5, 10.5, 0.5], ..wearer(101) });
        assert_eq!(counts(&highlight, 101.0), (36, 12));
        highlight.tick(&Wearer { eye: [0.5, 10.6, 0.5], ..wearer(102) });
        assert_eq!(counts(&highlight, 102.0), (12, 0));
    }

    #[test]
    fn another_dimension_hides_both() {
        let mut highlight = shown();
        highlight.tick(&Wearer { dimension: "minecraft:the_nether", ..wearer(101) });
        assert_eq!(counts(&highlight, 101.0), (0, 0));
    }
}
