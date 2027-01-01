//! Imposters: references with the XSRF Imposter flag are drawn while the camera stands
//! in a region whose imposter list names them, at any distance, and not otherwise; cells
//! never draw them (`world::load_cell`). The rule and its sources: `fnv_world::imposter`,
//! docs/spec-notes/world.md §2.
//!
//! A listed reference without the flag is drawn from the list too when it is persistent
//! (#11287: the two nuclear clouds after Lonesome Road, 68,000 and 151,000 units from the
//! Canyon Wreckage [observed in the original, 2027-01-01]); one that is not persistent is not
//! (two sheets of the Divide's sandstorm [observed there too]: from afar the game does not
//! have the reference). It is an ordinary reference of its cell as well, so the list
//! draws it only while nothing else does ([`from_list`]): not while its cell is loaded or
//! drawn by the full-detail ring or the distant objects, and not when it is visible when
//! distant, which the distant land's own blocks hold [design].
//!
//! WastelandNV's are the Strip's walls, hotels and light glows and the South Vegas
//! buildings, as flat stand-ins seen from far vantage points (StripImposter,
//! StripImposterBlackMountain, StripImposterJacobstown); near Vegas
//! (StripImposterClose) only near versions of the glows are listed, and the full
//! buildings in the loaded cells show [observed].
//!
//! The camera's position stands for the player's [engineering choice: in play mode the
//! camera is the player's eye; the free-fly camera has no player].
//!
//! The drawn references' scripts run while they are drawn (`fnv_game::Game::imposter_refs`):
//! [hypothesis] Lucky 38 Exterior Remastered places a day and a night tower imposter at one spot and
//! each hides itself by its own GameMode block at the other time of day; with neither
//! running, both stood there and z-fought (white, red and dark tubes by view angle). Their
//! Disable and Enable reach the drawn entities through `RefVisual` sync (nvf-play).

use crate::emittance::EmittanceState;
use crate::world::{bevy_to_game, ref_affine, spawn_model, Streamer, WorldData, WorldRoot};
use bevy::prelude::*;
use fnv_sim::FormId;
use fnv_world::placed::{base_object, placement_visible_when_distant, ref_flags};
use nvf_assets::model::ModelCtx;
use nvf_play::script::ScriptState;
use std::collections::{BTreeSet, HashMap};

/// The imposters drawn now.
#[derive(Resource, Default)]
pub struct Imposters {
    /// The worldspace and the regions (indices into `WorldData::imposters`) the camera
    /// was in when the drawn set was chosen; `None` before the first choice.
    chosen: Option<(u32, Vec<usize>)>,
    /// What those regions list, and whether the list may draw each.
    listed: Vec<(fnv_world::Placement, Listed)>,
    /// The listed references another path drew when the drawn set was chosen.
    covered: Vec<u32>,
    /// Reference → the entity holding its model (a child of the world root).
    drawn: HashMap<u32, Entity>,
}

/// What a region's list means for a reference it names.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Listed {
    /// An imposter by its own flag: drawn from the list alone.
    Flagged,
    /// Persistent and without the flag, drawn with its cell too; the grid square it stands in.
    Plain((i32, i32)),
    /// Never drawn from the list: off at the start, neither flagged nor persistent, or held
    /// by the distant land's blocks.
    Never,
}

/// The kind of a listed reference; `distant`: it is visible when distant.
fn listed_kind(p: &fnv_world::Placement, enabled: bool, distant: bool) -> Listed {
    if !enabled {
        Listed::Never
    } else if p.imposter {
        Listed::Flagged
    } else if p.flags & ref_flags::PERSISTENT == 0 || distant || !p.draws_base_model() {
        Listed::Never
    } else {
        Listed::Plain(fnv_world::cell_of(p.position[0], p.position[1]))
    }
}

/// Whether the list draws a reference of this kind; `covered` is asked only for one without
/// the flag: whether its grid square's own drawing shows it.
fn from_list(kind: Listed, covered: impl FnOnce((i32, i32)) -> bool) -> bool {
    match kind {
        Listed::Flagged => true,
        Listed::Plain(cell) => !covered(cell),
        Listed::Never => false,
    }
}

#[allow(clippy::too_many_arguments)]
pub fn update(
    mut commands: Commands,
    world: Res<WorldData>,
    mut streamer: ResMut<Streamer>,
    mut state: ResMut<Imposters>,
    root: Query<Entity, With<WorldRoot>>,
    camera: Query<&GlobalTransform, crate::fly::WorldCamera>,
    mut models: ModelCtx,
    mut emittance: ResMut<EmittanceState>,
    mut script: Option<ResMut<ScriptState>>,
    seamless: Option<Res<nvf_play::seamless::SeamlessSettings>>,
    ring: Res<crate::full_detail::FullDetailRing>,
    far: Res<crate::distant_objects::DistantState>,
) {
    // The scripts' data loads on a thread and may arrive after the first choice, so the
    // drawn set is handed over in any frame it differs, not only when it changes.
    hand_to_scripts(&mut script, &state.drawn);
    let (Ok(root), Ok(cam)) = (root.single(), camera.single()) else { return };
    let g = bevy_to_game(cam.translation());
    let regions: Vec<usize> = if streamer.interior.is_some() {
        Vec::new()
    } else {
        let rs = &world.imposters.regions;
        (0..rs.len()).filter(|&i| rs[i].world == Some(world.world) && rs[i].contains(g.x, g.y)).collect()
    };
    let key = (world.world, regions);
    let rs = &world.imposters.regions;
    let moved = state.chosen.as_ref() != Some(&key);
    if moved {
        let listed: BTreeSet<u32> = key.1.iter().flat_map(|&i| rs[i].refs.iter().copied()).collect();
        // Enabled at the start; a script's Enable or Disable later is `RefVisual` sync's
        // (nvf-play).
        state.listed = listed
            .iter()
            .filter_map(|&r| world.index.placement(world.lo, world.schema, r))
            .map(|p| {
                let kind = listed_kind(&p, world.enabled(&p, 0), placement_visible_when_distant(world.lo, &p));
                (p, kind)
            })
            .collect();
    }
    let drawn_there = |r: u32, c: (i32, i32)| streamer.loaded.contains_key(&c) || ring.draws(c, r) || far.draws(c, r);
    let covered: Vec<u32> = state
        .listed
        .iter()
        .filter(|(p, kind)| matches!(kind, Listed::Plain(_)) && !from_list(*kind, |c| drawn_there(p.form_id, c)))
        .map(|(p, _)| p.form_id)
        .collect();
    if !moved && state.covered == covered {
        return;
    }
    let want: Vec<fnv_world::Placement> =
        state.listed.iter().filter(|(p, kind)| from_list(*kind, |_| covered.contains(&p.form_id))).map(|(p, _)| p.clone()).collect();
    let gone: Vec<u32> = state.drawn.keys().filter(|r| !want.iter().any(|p| p.form_id == **r)).copied().collect();
    for r in &gone {
        if let Some(e) = state.drawn.remove(r) {
            commands.entity(e).despawn();
        }
    }
    let s = &mut *streamer;
    let ajar_doors = crate::doors::ajar_drawn(seamless.as_deref());
    let mut added = 0;
    for p in &want {
        let r = &p.form_id;
        if state.drawn.contains_key(r) {
            continue;
        }
        let Some(base) = p.base.and_then(|b| base_object(world.lo, world.schema, b)) else { continue };
        let holder = commands.spawn((Name::new(format!("Imposter {r:08X}")), Transform::IDENTITY, Visibility::default())).id();
        commands.entity(root).add_child(holder);
        spawn_model(&mut commands, holder, &world, p, *r, &base, ref_affine(p), &mut models, &mut emittance, &s.hide, &mut s.stats, crate::world::SpawnMode::Full, ajar_doors);
        state.drawn.insert(*r, holder);
        added += 1;
    }
    let names: Vec<&str> = key.1.iter().map(|&i| rs[i].edid.as_deref().unwrap_or("?")).collect();
    info!(
        "imposters: {} drawn ({} added, {} removed) for regions [{}]",
        state.drawn.len(),
        added,
        gone.len(),
        names.join(", ")
    );
    state.chosen = Some(key);
    state.covered = covered;
    hand_to_scripts(&mut script, &state.drawn);
}

/// Make the scripts' imposter set (`fnv_game::Game::imposter_refs`) the drawn references
/// when it differs; read first, so `ScriptState` is not marked changed in other frames.
fn hand_to_scripts(script: &mut Option<ResMut<ScriptState>>, drawn: &HashMap<u32, Entity>) {
    let Some(have) = script.as_ref().and_then(|s| s.rt.as_ref()).map(|rt| &rt.game.imposter_refs) else { return };
    if have.len() == drawn.len() && drawn.keys().all(|r| have.contains(&FormId(*r))) {
        return;
    }
    let Some(rt) = script.as_mut().and_then(|s| s.rt.as_mut()) else { return };
    rt.game.imposter_refs = drawn.keys().map(|&r| FormId(r)).collect();
    info!("imposters: {} drawn references' scripts run (fnv_game imposter_refs)", rt.game.imposter_refs.len());
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::world::tests::flagged_placement;

    /// #11287: a listed persistent reference is drawn from the list with or without its own
    /// Imposter flag; without it only while its cell's own drawing does not show it. One that
    /// is neither flagged nor persistent stays away.
    #[test]
    fn a_listed_persistent_reference_needs_no_flag() {
        let flagged = flagged_placement(true, false);
        let mut plain = flagged_placement(false, false);
        plain.position = [-93_165.0, -113_259.0, 13_170.0];
        assert_eq!(listed_kind(&plain, true, false), Listed::Never, "not persistent: only with its cell");
        plain.flags = ref_flags::PERSISTENT;
        let kind = listed_kind(&plain, true, false);
        assert_eq!(kind, Listed::Plain((-23, -28)));
        assert!(from_list(kind, |_| false), "its cell is not drawn: the list shows it");
        assert!(!from_list(kind, |c| c == (-23, -28)), "drawn with its cell: not twice");
        assert_eq!(listed_kind(&plain, true, true), Listed::Never, "the distant land's blocks hold it");
        assert_eq!(listed_kind(&plain, false, false), Listed::Never, "off at the start");
        let volume = fnv_world::Placement { flags: ref_flags::PERSISTENT, ..flagged_placement(false, true) };
        assert_eq!(listed_kind(&volume, true, false), Listed::Never, "an editor volume");
        let kind = listed_kind(&flagged, true, true);
        assert_eq!(kind, Listed::Flagged, "as before, persistent or not, also when visible when distant");
        assert!(from_list(kind, |_| panic!("not asked: cells never draw it")));
    }
}
