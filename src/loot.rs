// Copyright (c) 2026 chillpavz. SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
//! What Trial Chambers hold: each vanilla table named here also rolls one of the mod's own.
use mod_api::LootTableLoadEvent;

/// Vanilla table, and the mod's table under `inject/`. The corridor pots only: the table of a broken
/// pot would also cover pots a player placed. Ominous vaults stay as they are; their Heavy Core is
/// that tier's reward.
const ADDED: [(&str, &str); 3] = [
    ("minecraft:chests/trial_chambers/supply", "trial_chambers_supply"),
    ("minecraft:pots/trial_chambers/corridor", "trial_chambers_pot"),
    ("minecraft:chests/trial_chambers/reward", "trial_chambers_reward"),
];

fn pool_for(table: &str) -> Option<String> {
    let (_, own) = ADDED.iter().find(|(vanilla, _)| *vanilla == table)?;
    Some(format!(
        r#"{{"rolls":1,"entries":[{{"type":"minecraft:loot_table","value":"ore_detector_reborn:inject/{own}"}}]}}"#
    ))
}

pub fn load(event: &mut LootTableLoadEvent<'_>) {
    let Some(pool) = pool_for(event.id) else {
        return;
    };
    match (event.table.get_mut("pools").and_then(|pools| pools.as_array_mut()), pool.parse()) {
        (Some(pools), Ok(pool)) => pools.push(pool),
        _ => eprintln!("ore_detector_reborn: nothing added to {}", event.id),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_the_named_tables_get_a_pool() {
        assert!(pool_for("minecraft:chests/trial_chambers/reward").unwrap().contains("inject/trial_chambers_reward"));
        assert_eq!(pool_for("minecraft:chests/trial_chambers/reward_ominous"), None);
    }
}
