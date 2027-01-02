//! #11228: game settings, leveled lists, form lists, base containers, zones and keywords
//! that scripts change go to the process a load during play starts (docs/spec-notes/
//! ext-save.md §5), and a mod's block under GetGameRestarted, which runs again there, does
//! not make its additions a second time.

use crate::common::*;
use fnv_esm::{LoadOrder, Plugin, Schema};
use fnv_game::form_edits::FormEdits;
use fnv_game::functions::list_members;
use fnv_game::game::{Game, GameConfig, RunCtx};
use fnv_game::GameData;
use fnv_script::FunctionTable;
use fnv_sim::{FormId, FormStore, RefTable, SimConfig, World};

const ITEM_A: FormId = FormId(0x801);
const ITEM_B: FormId = FormId(0x802);
const ITEM_C: FormId = FormId(0x803);
const LOOT: FormId = FormId(0x810);
const FORMS: FormId = FormId(0x811);
const CHEST: FormId = FormId(0x812);
const HOUND: FormId = FormId(0x813);
const WOLF: FormId = FormId(0x814);
const PACK: FormId = FormId(0x815);

struct Fixture {
    data: GameData,
    forms: FormStore,
    refs: RefTable,
}

/// Two mods that each add under GetGameRestarted to the same lists and multiply a setting of
/// their own.
const MOD_A: &str = "if GetGameRestarted\nListAddForm Forms ItemB\nLeveledListAddForm Loot ItemB 1 1\nSetNumericGameSetting iMadeUp (2 * (GetNumericGameSetting iMadeUp))\nendif";
const MOD_B: &str = "if GetGameRestarted\nListAddForm Forms ItemC\nLeveledListAddForm Loot ItemC 1 1\nSetNumericGameSetting fMadeUp (2 * (GetNumericGameSetting fMadeUp))\nendif";

/// A script of its own, known by its source alone.
fn mod_script(id: u32, name: &str, body: &str) -> Vec<u8> {
    let mut fields = vec![sub(b"EDID", z(name))];
    fields.extend(unit(0, &script(&[(0, None, Vec::new())]), &[], &[]));
    fields.push(sub(b"SCTX", format!("scn {name}\nstring_var compiledFromSource\nBegin Function {{ }}\n{body}\nEnd\n").into_bytes()));
    record(b"SCPT", 0, id, &fields)
}

fn fixture() -> Fixture {
    let misc = |id: FormId, name: &str| record(b"MISC", 0, id.0, &[sub(b"EDID", z(name))]);
    let list = |sig: &[u8; 4], id: FormId, name: &str, entry: FormId| {
        let lvlo = [1u16.to_le_bytes().to_vec(), vec![0; 2], entry.0.to_le_bytes().to_vec(), 1u16.to_le_bytes().to_vec(), vec![0; 2]].concat();
        record(sig, 0, id.0, &[sub(b"EDID", z(name)), sub(b"LVLD", vec![0]), sub(b"LVLF", vec![0]), sub(b"LVLO", lvlo)])
    };
    let setting = |id: u32, name: &str, data: [u8; 4]| record(b"GMST", 0, id, &[sub(b"EDID", z(name)), sub(b"DATA", data.to_vec())]);
    let chest = [sub(b"EDID", z("Chest")), sub(b"CNTO", [ITEM_A.0.to_le_bytes(), 1i32.to_le_bytes()].concat()), sub(b"DATA", vec![0; 5])];
    let bytes = [
        tes4(),
        top(b"GMST", &[setting(0x820, "fMadeUp", 2.0f32.to_le_bytes()), setting(0x821, "iMadeUp", 5i32.to_le_bytes())].concat()),
        top(b"MISC", &[misc(ITEM_A, "ItemA"), misc(ITEM_B, "ItemB"), misc(ITEM_C, "ItemC")].concat()),
        top(b"CREA", &[record(b"CREA", 0, HOUND.0, &[sub(b"EDID", z("Hound"))]), record(b"CREA", 0, WOLF.0, &[sub(b"EDID", z("Wolf"))])].concat()),
        top(b"LVLC", &list(b"LVLC", PACK, "Pack", HOUND)),
        top(b"LVLI", &list(b"LVLI", LOOT, "Loot", ITEM_A)),
        top(b"FLST", &record(b"FLST", 0, FORMS.0, &[sub(b"EDID", z("Forms")), sub(b"LNAM", ITEM_A.0.to_le_bytes().to_vec())])),
        top(b"CONT", &record(b"CONT", 0, CHEST.0, &chest)),
        top(b"SCPT", &[mod_script(0x840, "ModA", MOD_A), mod_script(0x841, "ModB", MOD_B)].concat()),
        top(b"NPC_", &record(b"NPC_", 0, 0x7, &[sub(b"EDID", z("Player"))])),
    ]
    .concat();
    let plugins = [Plugin::parse(&bytes, "RunEdits.esm".into()).unwrap()];
    let lo = LoadOrder::new(&plugins).unwrap();
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../schemas");
    let schema = Schema::load_dir(root.join("fnv")).unwrap();
    let path = root.join("script/functions.json");
    let catalogue = serde_json::from_str(&std::fs::read_to_string(&path).unwrap()).unwrap();
    let forms = FormStore::build(&lo, &schema);
    let refs = RefTable::build(&lo, &schema);
    let data = GameData::build(&lo, &schema, FunctionTable::load(&path).unwrap(), &catalogue, &refs);
    Fixture { data, forms, refs }
}

fn game(f: &Fixture) -> Game<'_> {
    let world = World::new(&f.forms, &f.refs, SimConfig::default());
    fnv_extender::new_game(&f.data, world, GameConfig { strict: true, ..GameConfig::default() })
}

fn run(g: &mut Game, body: &str) {
    g.run_query(&format!("Begin Function {{ }}\n{body}\nEnd\n"), RunCtx::default()).unwrap_or_else(|e| panic!("{body}: {e}"));
}

/// The edits as the file between the two processes holds them.
fn sent(g: &Game) -> FormEdits {
    serde_json::from_slice(&serde_json::to_vec(&g.edits_for_new_process(&g.world)).unwrap()).unwrap()
}

/// A load of `save` during play: a new process that is given `old`'s edits.
fn load<'a>(f: &'a Fixture, old: &Game, save: &fnv_game::game::GameSnapshot) -> Game<'a> {
    let world = World::restore(&f.forms, &f.refs, &save.sim).unwrap();
    let mut new = fnv_extender::restore(&f.data, world, GameConfig { strict: true, ..GameConfig::default() }, save).unwrap();
    new.carry_form_edits(sent(old));
    new
}

/// In order of the forms: where among entries of one level a new one stands is not asked.
fn sorted(forms: impl Iterator<Item = FormId>) -> Vec<FormId> {
    let mut v: Vec<FormId> = forms.collect();
    v.sort();
    v
}

fn loot(g: &Game) -> Vec<FormId> {
    sorted(g.world.leveled_list(LOOT).unwrap().entries.iter().map(|e| e.item))
}

fn pack(g: &Game) -> Vec<FormId> {
    sorted(g.lev_list(PACK).unwrap().entries.iter().map(|e| e.1))
}

fn chest(g: &Game) -> i32 {
    g.world.base_entries(CHEST).unwrap().iter().filter(|e| e.item == ITEM_B).map(|e| e.count).sum()
}

/// A mod that adds to lists and multiplies a setting under GetGameRestarted, over two loads:
/// in the original its block runs once, as the game is launched.
#[test]
fn a_restart_block_adds_to_a_list_once_over_two_loads() {
    const MOD: &str = "if GetGameRestarted\n\
        ListAddForm Forms ItemB\n\
        LeveledListAddForm Loot ItemB 1 1\n\
        LeveledListAddForm Pack Wolf 1 1\n\
        BaseAddItem ItemB 2 Chest\n\
        SetNumericGameSetting fMadeUp (3 * (GetNumericGameSetting fMadeUp))\n\
        endif";
    let f = fixture();
    let mut g = game(&f);
    run(&mut g, MOD);
    let launched = |g: &Game, when: &str| {
        assert_eq!(list_members(g, FORMS), [ITEM_A, ITEM_B], "{when}");
        assert_eq!(loot(g), [ITEM_A, ITEM_B], "{when}");
        assert_eq!(pack(g), [HOUND, WOLF], "{when}");
        assert_eq!(chest(g), 2, "{when}");
        assert_eq!(g.world.setting_f32("fMadeUp"), Some(6.0), "{when}");
    };
    launched(&g, "launched");
    for n in 1..=2 {
        let save = g.checked_snapshot().unwrap();
        g = load(&f, &g, &save);
        launched(&g, "handed over");
        run(&mut g, MOD);
        launched(&g, &format!("load {n}, the block ran again"));
    }
    // Once the block is over, a script changes them as ever.
    run(&mut g, "ListAddForm Forms ItemC\nSetNumericGameSetting fMadeUp 9");
    assert_eq!(list_members(&g, FORMS), [ITEM_A, ITEM_B, ITEM_C]);
    assert_eq!(g.world.setting_f32("fMadeUp"), Some(9.0));
    // A game started afresh, and a save loaded in it, have none of it.
    let save = g.checked_snapshot().unwrap();
    let world = World::restore(&f.forms, &f.refs, &save.sim).unwrap();
    let fresh = fnv_extender::restore(&f.data, world, GameConfig::default(), &save).unwrap();
    assert!(fresh.edits_for_new_process(&fresh.world).is_empty());
    assert_eq!((list_members(&fresh, FORMS), loot(&fresh), pack(&fresh)), (vec![ITEM_A], vec![ITEM_A], vec![HOUND]));
}

/// [`Game::note_game_loaded`]'s rule holds for settings and lists too: GetGameLoaded first puts
/// back what the block under GetGameRestarted did, and what the run does from there on stays,
/// also when one condition asks both: it stops at the first that is true, so a script that
/// runs again has its block run twice, and only the run for GetGameLoaded counts.
#[test]
fn what_a_run_does_to_lists_under_getgameloaded_stays() {
    let f = fixture();
    let mut g = game(&f);
    run(&mut g, "if GetGameRestarted\nListAddForm Forms ItemB\nLeveledListAddForm Loot ItemB 1 1\nLeveledListAddForm Pack Wolf 1 1\nBaseAddItem ItemB 2 Chest\nSetNumericGameSetting fMadeUp 6\nendif");
    let save = g.checked_snapshot().unwrap();
    let all = |g: &Game| (list_members(g, FORMS), loot(g), pack(g), chest(g), g.world.setting_f32("fMadeUp"));

    let mut new = load(&f, &g, &save);
    run(&mut new, "if GetGameRestarted\nListAddForm Forms ItemB\nListRemoveForm Forms ItemA\nLeveledListAddForm Loot ItemB 1 1\nLeveledListAddForm Pack Wolf 1 1\nBaseAddItem ItemB 2 Chest\nSetNumericGameSetting fMadeUp 18\nendif\n\
        if GetGameLoaded\nListAddForm Forms ItemC\nLeveledListAddForm Loot ItemC 1 1\nLeveledListAddForm Pack Hound 1 1\nBaseAddItem ItemB 1 Chest\nSetNumericGameSetting fMadeUp (1 + (GetNumericGameSetting fMadeUp))\nendif");
    assert_eq!(all(&new), (vec![ITEM_A, ITEM_B, ITEM_C], vec![ITEM_A, ITEM_B, ITEM_C], vec![HOUND, HOUND, WOLF], 3, Some(7.0)));

    for both in ["GetGameLoaded || GetGameRestarted", "GetGameRestarted || GetGameLoaded"] {
        let mut new = load(&f, &g, &save);
        let body = format!("if {both}\nListAddForm Forms ItemC\nSetNumericGameSetting fMadeUp 9\nendif");
        run(&mut new, &body);
        run(&mut new, &body);
        assert_eq!((list_members(&new, FORMS), new.world.setting_f32("fMadeUp")), (vec![ITEM_A, ITEM_B, ITEM_C], Some(9.0)), "{both}");
    }
}

/// A script that has its first turn after a load runs its block for the first time, as in the
/// original: what it adds to a list another mod changed before the load stays, and from then
/// on it is there once as the other's is.
#[test]
fn a_mod_whose_first_turn_comes_after_a_load_keeps_what_it_adds() {
    let f = fixture();
    let mut g = game(&f);
    run(&mut g, "Call ModA\nSetNumericGameSetting fMadeUp 3");
    let both = |g: &Game, when: &str| {
        assert_eq!(list_members(g, FORMS), [ITEM_A, ITEM_B, ITEM_C], "{when}");
        assert_eq!(loot(g), [ITEM_A, ITEM_B, ITEM_C], "{when}");
        assert_eq!(g.world.setting_f32("fMadeUp"), Some(6.0), "{when}");
        assert_eq!(g.world.setting_value("iMadeUp"), Some(&fnv_sim::settings::Setting::Int(10)), "{when}");
    };
    let save = g.checked_snapshot().unwrap();
    // No turn for either in between: who had one is still known after the second load.
    g = load(&f, &load(&f, &g, &save), &save);
    run(&mut g, "Call ModA");
    assert_eq!(list_members(&g, FORMS), [ITEM_A, ITEM_B], "A's once");
    run(&mut g, "Call ModB");
    both(&g, "B's first turn");
    for n in 1..=2 {
        g = load(&f, &g, &save);
        both(&g, "handed over");
        run(&mut g, "Call ModB");
        run(&mut g, "Call ModA");
        both(&g, &format!("load {n} later"));
    }
}

/// What the block changes that was not handed over stays changed: the first load after the
/// old process never ran it, or ran it before the mod's list had that entry.
#[test]
fn a_restart_block_still_sets_what_was_not_handed_over() {
    let f = fixture();
    let mut g = game(&f);
    run(&mut g, "if GetGameRestarted\nListAddForm Forms ItemB\nendif");
    let save = g.checked_snapshot().unwrap();
    let mut new = load(&f, &g, &save);
    run(&mut new, "if GetGameRestarted\nListAddForm Forms ItemB\nSetNumericGameSetting iMadeUp 7\nLeveledListAddForm Loot ItemB 1 1\nendif");
    assert_eq!(list_members(&new, FORMS), [ITEM_A, ITEM_B]);
    assert_eq!(new.world.setting_value("iMadeUp"), Some(&fnv_sim::settings::Setting::Int(7)));
    assert_eq!(loot(&new), [ITEM_A, ITEM_B]);
}

/// AddFormToFormList, AddItemToLeveledList and AddCreatureToLeveledList are in the save: an
/// edited list goes to the new process without those of the save it was edited in and has
/// those of the save that is loaded.
#[test]
fn an_edited_list_takes_the_additions_of_the_save_it_is_loaded_with() {
    const SAVED: &str = "AddFormToFormList Forms ItemC\nAddItemToLeveledList Loot ItemC 1 1\nAddCreatureToLeveledList Pack Hound 1";
    const SESSION: &str = "ListAddForm Forms ItemB\nLeveledListAddForm Loot ItemB 1 1\nLeveledListAddForm Pack Wolf 1 1";
    let f = fixture();
    let mut g = game(&f);
    let before = g.checked_snapshot().unwrap();
    run(&mut g, SAVED);
    let after = g.checked_snapshot().unwrap();
    run(&mut g, SESSION);
    let all = (list_members(&g, FORMS), loot(&g), pack(&g));
    assert_eq!(all, (vec![ITEM_C, ITEM_A, ITEM_B], vec![ITEM_A, ITEM_B, ITEM_C], vec![HOUND, HOUND, WOLF]));

    let same = load(&f, &g, &after);
    assert_eq!((list_members(&same, FORMS), loot(&same), pack(&same)), all, "the save they are in");
    let mut earlier = load(&f, &g, &before);
    assert_eq!(list_members(&earlier, FORMS), [ITEM_A, ITEM_B], "a save from before them");
    assert_eq!(loot(&earlier), [ITEM_A, ITEM_B]);
    assert_eq!(pack(&earlier), [HOUND, WOLF]);
    // The story makes them again: one of each, not two.
    run(&mut earlier, SAVED);
    assert_eq!(loot(&earlier), [ITEM_A, ITEM_B, ITEM_C]);
    let later = load(&f, &earlier, &after);
    assert_eq!(list_members(&later, FORMS), [ITEM_C, ITEM_A, ITEM_B]);
    assert_eq!(loot(&later), [ITEM_A, ITEM_B, ITEM_C]);
    assert_eq!(pack(&later), [HOUND, HOUND, WOLF]);
}

/// [observed: ext-save.md §5] What the loaded save holds is in its lists again, once, though
/// a script took it out before the load; out of a save without it, it stays out. What a
/// script takes out without a load after it stays out, a run under GetGameRestarted too.
#[test]
fn an_addition_of_the_save_a_script_took_out_is_back_after_the_load() {
    const SAVED: &str = "AddFormToFormList Forms ItemC\nAddItemToLeveledList Loot ItemC 1 1\nAddCreatureToLeveledList Pack Wolf 1";
    const SESSION: &str = "if GetGameRestarted\nListAddForm Forms ItemB\nLeveledListAddForm Loot ItemB 1 1\nendif";
    const TAKEN: &str = "ListRemoveForm Forms ItemC\nLeveledListRemoveForm Loot ItemC\nLeveledListRemoveForm Pack Wolf";
    let f = fixture();
    let mut g = game(&f);
    let before = g.checked_snapshot().unwrap();
    run(&mut g, SAVED);
    let after = g.checked_snapshot().unwrap();
    let all = |g: &Game| (sorted(list_members(g, FORMS).into_iter()), loot(g), pack(g));
    let with = (vec![ITEM_A, ITEM_B, ITEM_C], vec![ITEM_A, ITEM_B, ITEM_C], vec![HOUND, WOLF]);
    let without = (vec![ITEM_A, ITEM_B], vec![ITEM_A, ITEM_B], vec![HOUND]);
    run(&mut g, SESSION);
    assert_eq!(all(&g), with);
    run(&mut g, TAKEN);
    assert_eq!(all(&g), without);
    assert_eq!(all(&load(&f, &g, &before)), without);
    let mut new = load(&f, &g, &after);
    assert_eq!(all(&new), with);
    run(&mut new, TAKEN);
    run(&mut new, "if GetGameRestarted\nListAddForm Forms ItemB\nendif");
    assert_eq!(all(&new), without, "no load since");
    assert_eq!(all(&load(&f, &new, &after)), with, "and back at the next");
}

/// A list with a form made while the game runs is not handed over: the form is gone, and
/// the block that made it makes both again.
#[test]
fn a_list_with_a_form_made_at_run_time_is_made_again() {
    const MOD: &str = "ref made\nif GetGameRestarted\nset made to TempCloneForm ItemB\nListAddForm Forms made\nendif";
    let f = fixture();
    let mut g = game(&f);
    run(&mut g, MOD);
    assert_eq!(list_members(&g, FORMS).len(), 2);
    let save = game(&f).checked_snapshot().unwrap();
    let mut new = load(&f, &g, &save);
    assert_eq!(list_members(&new, FORMS), [ITEM_A]);
    run(&mut new, MOD);
    assert_eq!(list_members(&new, FORMS).len(), 2);
}

#[test]
fn flags_keywords_and_respawning_go_along() {
    let f = fixture();
    let mut g = game(&f);
    run(&mut g, "SetLeveledListFlags Loot 7\nSetContainerRespawns 1 Chest\nAssignKeyword ItemA \"madeup\"");
    let save = g.checked_snapshot().unwrap();
    let new = load(&f, &g, &save);
    assert_eq!(new.lev_list(LOOT).unwrap().flags, 7);
    assert!(new.world.container_respawns(CHEST));
    assert!(new.jip2.keywords[&ITEM_A].contains("madeup"));
    assert_eq!(sent(&new), sent(&g));
}
