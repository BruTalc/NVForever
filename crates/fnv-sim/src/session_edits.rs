//! What a world keeps for the session ([`WorldSession`]) as a file: a load during play
//! starts a new process, which gets it from the old one (`fnv_game::run_edits`,
//! docs/spec-notes/ext-save.md §5; #11228).

use crate::form::FormId;
use crate::forms::{Entry, LeveledEntry, LeveledList};
use crate::settings::Setting;
use crate::world::{WorldSession, ZoneSession};
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use std::collections::BTreeMap;

/// [`WorldSession`] as it is written. `Setting` itself writes no kind, so an integer would
/// come back as a float.
#[derive(Serialize, Deserialize)]
struct Written {
    floats: BTreeMap<String, f32>,
    ints: BTreeMap<String, i32>,
    strings: BTreeMap<String, String>,
    leveled: BTreeMap<FormId, LeveledList>,
    bases: BTreeMap<FormId, Vec<Entry>>,
    respawns: BTreeMap<FormId, bool>,
    zones: ZoneSession,
}

impl Serialize for WorldSession {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        let mut w = Written {
            floats: BTreeMap::new(),
            ints: BTreeMap::new(),
            strings: BTreeMap::new(),
            leveled: self.leveled_edits.clone(),
            bases: self.base_edits.clone(),
            respawns: self.container_respawns.clone(),
            zones: self.zone_session.clone(),
        };
        for (k, v) in &self.setting_changes {
            match v {
                Setting::Float(x) => _ = w.floats.insert(k.clone(), *x),
                Setting::Int(x) => _ = w.ints.insert(k.clone(), *x),
                Setting::Str(x) => _ = w.strings.insert(k.clone(), x.clone()),
                // No function sets one (`World::change_setting`).
                Setting::Raw(_) => {}
            }
        }
        w.serialize(s)
    }
}

impl<'de> Deserialize<'de> for WorldSession {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        let w = Written::deserialize(d)?;
        let mut setting_changes: BTreeMap<String, Setting> = w.floats.into_iter().map(|(k, x)| (k, Setting::Float(x))).collect();
        setting_changes.extend(w.ints.into_iter().map(|(k, x)| (k, Setting::Int(x))));
        setting_changes.extend(w.strings.into_iter().map(|(k, x)| (k, Setting::Str(x))));
        Ok(WorldSession { setting_changes, leveled_edits: w.leveled, base_edits: w.bases, container_respawns: w.respawns, zone_session: w.zones })
    }
}

/// Keep the entries of `map` whose key `of` has too.
fn keys_of<K: Ord, V>(map: &mut BTreeMap<K, V>, of: &BTreeMap<K, V>) {
    map.retain(|k, _| of.contains_key(k));
}

impl WorldSession {
    /// How many edits there are: settings, lists, bases, containers, zone fields.
    pub fn len(&self) -> usize {
        let z = &self.zone_session;
        self.setting_changes.len()
            + self.leveled_edits.len()
            + self.base_edits.len()
            + self.container_respawns.len()
            + z.min_levels.len()
            + z.match_levels.len()
            + z.ref_zones.len()
            + z.cell_zones.len()
            + z.world_zones.len()
    }

    /// Only the settings, lists, bases and zones `of` has an edit of too, as they are here.
    pub fn only(mut self, of: &WorldSession) -> WorldSession {
        keys_of(&mut self.setting_changes, &of.setting_changes);
        keys_of(&mut self.leveled_edits, &of.leveled_edits);
        keys_of(&mut self.base_edits, &of.base_edits);
        keys_of(&mut self.container_respawns, &of.container_respawns);
        let (z, o) = (&mut self.zone_session, &of.zone_session);
        keys_of(&mut z.min_levels, &o.min_levels);
        keys_of(&mut z.match_levels, &o.match_levels);
        keys_of(&mut z.ref_zones, &o.ref_zones);
        keys_of(&mut z.cell_zones, &o.cell_zones);
        keys_of(&mut z.world_zones, &o.world_zones);
        self
    }

    /// Without what another process cannot take: an edit of a form, or a list with one in
    /// it, that `lasts` says was made while the game ran, and a number that is none (a file
    /// cannot hold it).
    pub fn for_another_process(mut self, lasts: impl Fn(FormId) -> bool) -> WorldSession {
        let whole = |c: Option<f32>| c.is_none_or(f32::is_finite);
        let zone = |r: &FormId, z: &mut Option<FormId>| lasts(*r) && z.is_none_or(&lasts);
        self.setting_changes.retain(|_, v| !matches!(v, Setting::Float(x) if !x.is_finite()));
        self.leveled_edits.retain(|&id, l| {
            lasts(id) && l.global.is_none_or(&lasts) && l.entries.iter().all(|e| lasts(e.item) && whole(e.condition))
        });
        self.base_edits.retain(|&id, l| {
            lasts(id) && l.iter().all(|e| lasts(e.item) && e.extra.owner.is_none_or(&lasts) && whole(e.extra.condition))
        });
        self.container_respawns.retain(|&id, _| lasts(id));
        let z = &mut self.zone_session;
        z.min_levels.retain(|&id, _| lasts(id));
        z.match_levels.retain(|&id, _| lasts(id));
        z.ref_zones.retain(&zone);
        z.cell_zones.retain(&zone);
        z.world_zones.retain(&zone);
        self
    }

    /// The leveled item lists with an edit.
    pub fn leveled_edits(&self) -> impl Iterator<Item = FormId> + '_ {
        self.leveled_edits.keys().copied()
    }

    /// The edit of leveled list `id` in a world whose save holds the additions `now`
    /// (AddItemToLeveledList), where the one it was made in held `then` ([`follow_save`]).
    pub fn leveled_follow_save(&mut self, id: FormId, then: &[LeveledEntry], now: &[LeveledEntry]) {
        if let Some(l) = self.leveled_edits.get_mut(&id) {
            follow_save(&mut l.entries, then, now, |list, e| list.push(e));
        }
    }
}

/// An edited list holds the additions that are in the save beside the session's own. Make
/// `list`, edited while the save's were `then`, the list of a game whose save has `now`:
/// those only `then` has go, those only `now` has come in by `add`. What both have stays as
/// the edit left it, removed ones too [design].
pub fn follow_save<T: PartialEq + Clone>(list: &mut Vec<T>, then: &[T], now: &[T], add: impl Fn(&mut Vec<T>, T)) {
    let without = |a: &[T], b: &[T]| {
        let mut left = a.to_vec();
        for x in b {
            if let Some(i) = left.iter().position(|y| y == x) {
                left.remove(i);
            }
        }
        left
    };
    for gone in without(then, now) {
        if let Some(i) = list.iter().rposition(|x| *x == gone) {
            list.remove(i);
        }
    }
    for new in without(now, then) {
        add(list, new);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_list_follows_the_save_it_is_loaded_with() {
        let follow = |list: &[u32], then: &[u32], now: &[u32]| {
            let mut l = list.to_vec();
            follow_save(&mut l, then, now, |l, x| l.push(x));
            l
        };
        // 1 and 2 are the record's, 7 the session's, 5 and 6 additions in a save.
        assert_eq!(follow(&[1, 2, 5, 7], &[5], &[5]), [1, 2, 5, 7], "the same save");
        assert_eq!(follow(&[1, 2, 5, 7], &[5], &[]), [1, 2, 7], "a save from before the addition");
        assert_eq!(follow(&[1, 2, 7], &[], &[6]), [1, 2, 7, 6], "a save with one of its own");
        assert_eq!(follow(&[1, 2, 7], &[5], &[5]), [1, 2, 7], "one a script took out stays out");
        assert_eq!(follow(&[1, 5, 5], &[5, 5], &[5]), [1, 5], "counted one by one");
    }

    #[test]
    fn a_session_comes_back_from_its_file_as_it_was() {
        let id = FormId;
        let list = |item| LeveledList { chance_none: 5, all_levels: true, each: false, use_all: false, global: None, entries: vec![LeveledEntry { level: 1, item, count: 2, condition: Some(0.5) }] };
        let s = WorldSession {
            setting_changes: [("fa", Setting::Float(3.0)), ("ib", Setting::Int(4)), ("sc", Setting::Str("x".into())), ("fd", Setting::Float(f32::NAN))].map(|(k, v)| (k.to_string(), v)).into(),
            leveled_edits: [(id(1), list(id(10))), (id(2), list(id(0xFF00_0800)))].into(),
            base_edits: [(id(3), vec![Entry::new(id(10), 2)])].into(),
            container_respawns: [(id(3), true), (id(0xFF00_0801), true)].into(),
            zone_session: ZoneSession { ref_zones: [(id(4), None), (id(5), Some(id(6)))].into(), ..Default::default() },
        };
        let sent = s.for_another_process(|f| !f.is_dynamic());
        assert_eq!(sent.len(), 3 + 1 + 1 + 1 + 2, "no number that is none, nothing of forms made at run time");
        let back: WorldSession = serde_json::from_slice(&serde_json::to_vec(&sent).unwrap()).unwrap();
        assert_eq!(back, sent);
        assert_eq!(back.setting_changes["ib"], Setting::Int(4), "an integer stays one");
        let of = WorldSession { setting_changes: [("fa".to_string(), Setting::Float(9.0))].into(), ..Default::default() };
        assert_eq!(back.only(&of).len(), 1);
    }
}
