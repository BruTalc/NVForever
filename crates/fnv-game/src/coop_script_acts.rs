//! What a co-op guest's mods do to the shared world for their player: a lock opened, a
//! container or a body emptied, a door used. The menus tell the host of the player's own
//! unlocks and takes, and a door used by hand is told as it moves; a script that did the same
//! told nobody [observed: two games of one co-op session]:
//! - the lock stayed shut for everyone else (a guest's `Unlock` on a safe left the host's
//!   `GetLocked` at 1);
//! - with shared loot on, both players got the items (`RemoveItemTarget`);
//! - a door a mod activates itself, after it stopped the player's use to play an animation,
//!   stayed shut for everyone else, and the host's list shut it again in the guest's own game.
//!
//! The engine takes the list each frame ([`Game::take_coop_script_acts`]) and says it to the
//! host with the messages the menus use, which the host checks as it checks theirs.
//!
//! Only what a mod does on its own and near the player is told [design]:
//! - an unlock or a use by a function script, an event handler or the console. An object's,
//!   quest's or effect's own script runs on the host too, and the host's story decides there;
//! - a take by any script (the extender's function does not say whose script calls it): the
//!   host gives it only while its own container still holds the items;
//! - within [`REACH`] of the player, so that the containers mods keep things in, far away, stay
//!   the guest's own (the host would refuse them, and the items would be given back).

use crate::functions::Ctx;
use crate::game::Game;
use fnv_sim::FormId;

/// How near a thing is for the player to have done it (units) [design: within the host's own
/// reach checks, `nvforever::coop::checks` ACTIVATE_REACH, 300].
pub const REACH: f64 = 300.0;

/// What a guest's script did that the host is to hear.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ScriptAct {
    /// `reference`, a door or container (or a terminal), was locked and is not any more.
    Unlocked { reference: FormId, terminal: bool },
    /// The player's `Activate` of `reference`, a door or container, with the key that opened its
    /// lock, if it was locked.
    Used { reference: FormId, key: Option<FormId> },
    /// `count` of `item` went from `from`, a container or a body, to the player.
    Took { from: FormId, item: FormId, count: i32 },
}

impl Game<'_> {
    fn coop_acts_on(&self, r: FormId) -> bool {
        // References made at run time have another number in each game.
        self.coop_guest && r != FormId::PLAYER_REF && r.0 >> 24 != 0xFF && crate::live_reads::distance_between(self, FormId::PLAYER_REF, r).is_some_and(|d| d <= REACH)
    }

    /// `ctx`'s script unlocked `reference`, which was locked (module notes).
    pub(crate) fn note_script_unlock(&mut self, ctx: &Ctx, reference: FormId, terminal: bool) {
        if ctx.inst.is_none() && ctx.quest.is_none() && self.coop_acts_on(reference) {
            self.coop_script_acts.push(ScriptAct::Unlocked { reference, terminal });
        }
    }

    /// `ctx`'s script activated `reference` for `actor`; `before` is its lock as it was then
    /// (module notes).
    pub(crate) fn note_script_use(&mut self, ctx: &Ctx, actor: FormId, reference: FormId, before: Option<fnv_sim::world::LockState>) {
        if actor != FormId::PLAYER_REF || ctx.inst.is_some() || ctx.quest.is_some() || !self.coop_acts_on(reference) {
            return;
        }
        let kind = crate::functions::base_of(self, reference).and_then(|b| self.data.sig(b));
        if !matches!(kind.as_ref(), Some(b"DOOR" | b"CONT")) || self.world.lock_of(reference).is_some_and(|l| l.locked) {
            return;
        }
        let carried = |k: &FormId| self.world.peek(FormId::PLAYER_REF).and_then(|s| s.inventory.as_ref()).is_some_and(|inv| inv.count(*k) > 0);
        let key = before.filter(|l| l.locked).and_then(|l| l.key).filter(carried);
        self.coop_script_acts.push(ScriptAct::Used { reference, key });
    }

    /// A script moved `count` of `item` from `from` to `to` (module notes).
    pub fn note_script_take(&mut self, from: FormId, to: FormId, item: FormId, count: i32) {
        if to != FormId::PLAYER_REF || count <= 0 || !self.coop_acts_on(from) {
            return;
        }
        let container = crate::functions::base_of(self, from).is_some_and(|b| self.data.sig(b) == Some(*b"CONT"));
        if container || self.is_dead(from) || self.starts_dead(from) {
            self.coop_script_acts.push(ScriptAct::Took { from, item, count });
        }
    }

    /// What the scripts did since the last call.
    pub fn take_coop_script_acts(&mut self) -> Vec<ScriptAct> {
        std::mem::take(&mut self.coop_script_acts)
    }
}
