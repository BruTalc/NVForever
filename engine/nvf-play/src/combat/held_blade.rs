//! An automatic melee weapon held against something (the Ripper, the Chainsaw, the Thermic
//! Lance; #10479, docs/spec-notes/combat-rules.md §10).
//!
//! The original hits on every frame [observed: p205, p207]. Here the blows
//! ([`fnv_combat::melee::MeleeEvent::Strike`]) keep the weapon's rate and do all that a blow
//! does (sounds, decals, hit reactions, wear, crime, scripts, effects), and what they take off
//! the target's health is spread over the contact, step by step ([`HeldBlow`]). A target
//! touched for the first time in a hold, and one the next part would bring down, get a whole
//! blow at once, so that a fight starts and a death comes the usual way [design].

use std::collections::HashMap;

use fnv_combat::damage::knockback_force;
use fnv_combat::melee::{HeldBlow, HELD_HITS};
use fnv_combat::tuning::Rules;
use fnv_sim::FormId;

use super::Knockback;

/// What the held weapon does to one target.
#[derive(Debug, Clone, Copy, Default)]
pub(super) struct Rate {
    pub blow: HeldBlow,
    /// What the target's health lost of the last blow over what the blow dealt (the
    /// difficulty, a mod's change; 0: none lands).
    pub scale: f32,
    /// The part of a critical's roll left over.
    pub owed: f32,
    /// The time touched since the last blow, and whether one has landed: what a blow that
    /// goes over whole is worth ([`Rate::struck`]).
    pub since: f32,
    pub begun: bool,
    /// How the contact pushes the target back, renewed every step ([`held_push`]); none for
    /// one that is not pushed.
    pub push: Option<Knockback>,
}

impl Rate {
    /// A blow landed, worth `blow`: what of it comes off now, and whether with a critical.
    /// Here that is the step's `secs` (or `now`, its part worked out already) and the rest
    /// follows step by step. `whole`: the target's health is another player's game's to
    /// change (a co-op guest's hits, hits on another player), which gets the blows whole, one
    /// each `whole` seconds; nothing then follows here. Such a blow is worth the time touched
    /// since the last one, and the first, which has none behind it, half of `whole`: what a
    /// hold pays is then within half a blow of the time it touched, over as often as under
    /// [design]. (A whole first blow made a guest's hold worth a second more than the host's.)
    pub fn struck(&mut self, blow: HeldBlow, secs: f32, whole: Option<f32>, now: Option<(f32, bool)>, roll: impl FnMut() -> f32) -> (f32, bool) {
        self.blow = if whole.is_some() { HeldBlow::default() } else { blow };
        let (since, begun) = (std::mem::take(&mut self.since), std::mem::replace(&mut self.begun, true));
        match (whole, now) {
            (Some(every), _) => blow.part(if begun { since.min(every) } else { every / 2.0 }, &mut self.owed, roll),
            (None, Some(now)) => now,
            (None, None) => blow.part(secs, &mut self.owed, roll),
        }
    }
}

/// The force a held blade's contact pushes with, units a second: the Melee Knockback
/// Formula's for one hit's share of the damage, not for a whole blow's. The formula gives
/// most of it for no damage at all, and each hit's push replaces the one before, so the
/// target goes back slowly and steadily, out of reach after a second or two. The original's
/// went from 91 units to about 130 in the first second [observed: p164c, p205].
pub(super) fn held_push(rules: &Rules, blow: &HeldBlow, agility: f32) -> f32 {
    knockback_force(rules, blow.per_second / HELD_HITS, agility)
}

/// The hold going on: whom the blade has touched.
#[derive(Debug, Clone, Default)]
pub(super) struct HeldBlade {
    rates: HashMap<FormId, Rate>,
    /// For the log: seconds with something touched, steps of them, and the damage dealt.
    pub secs: f32,
    pub steps: u32,
    pub dealt: f32,
}

impl HeldBlade {
    pub fn rate(&mut self, target: FormId) -> Option<&mut Rate> {
        self.rates.get_mut(&target)
    }

    /// The target was touched: known from now on, with nothing to take until a blow says
    /// how much.
    pub fn touch(&mut self, target: FormId) -> &mut Rate {
        self.rates.entry(target).or_default()
    }

    /// The hold is over: nobody is known any more.
    pub fn end(&mut self) {
        self.rates.clear();
        if self.steps > 0 {
            bevy::log::info!("combat: held blade: {:.2} s of contact in {} steps, {:.1} damage", self.secs, self.steps, self.dealt);
        }
        (self.secs, self.steps, self.dealt) = (0.0, 0, 0.0);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The next hold starts anew: whoever it touches first gets a blow at once.
    #[test]
    fn a_hold_forgets_whom_the_last_one_touched() {
        let mut b = HeldBlade::default();
        assert!(b.rate(FormId(7)).is_none());
        b.touch(FormId(7)).scale = 0.5;
        assert_eq!(b.rate(FormId(7)).map(|r| r.scale), Some(0.5));
        b.end();
        assert!(b.rate(FormId(7)).is_none());
    }

    /// The push is a hit's, not a blow's: near the original's 39 units in the first second,
    /// where a whole blow would throw the target out of reach at once.
    #[test]
    fn a_held_blade_pushes_as_one_hit_does() {
        let rules = Rules::defaults();
        let blow = HeldBlow { per_second: 35.5, critical: 5.0, chance: 10.0 };
        let push = held_push(&rules, &blow, 5.0);
        assert!((25.0..45.0).contains(&push), "{push}");
        assert!(knockback_force(&rules, blow.per_second, 5.0) > 4.0 * push);
    }

    /// In co-op a held blade's damage goes over as whole blows, and none of it comes off here
    /// as well; alone it comes step by step. Holds of any length are worth the same both ways,
    /// to half a blow, and on average (#10479: a guest's hold of 3 s was paid as 4).
    #[test]
    fn a_blow_for_another_players_game_is_whole_and_nothing_follows_here() {
        let blow = HeldBlow { per_second: 30.0, critical: 0.0, chance: 0.0 };
        // `from`: the step of the blows' round at which the target is first touched, which
        // gets it a blow out of turn.
        let run = |whole: Option<f32>, from: u32, held: u32| {
            let (mut r, mut blows, mut steps) = (Rate::default(), 0.0, 0.0);
            for i in from..from + held {
                if i > from {
                    r.since += 1.0 / 60.0;
                }
                if i == from || i % 60 == 0 {
                    blows += r.struck(blow, 1.0 / 60.0, whole, None, || 1.0).0;
                } else {
                    let own = r.blow;
                    steps += own.part(1.0 / 60.0, &mut r.owed, || 1.0).0;
                }
            }
            (blows, steps)
        };
        for from in [0, 20, 45] {
            let (mut sum, mut least, mut most) = (0.0, 0.0f32, 0.0f32);
            for held in 121..=180 {
                let (blows, steps) = run(Some(1.0), from, held);
                assert_eq!(steps, 0.0);
                let over = blows - held as f32 / 60.0 * 30.0;
                (sum, least, most) = (sum + over, least.min(over), most.max(over));
            }
            assert!(least > -15.6 && most < 15.6 && (sum / 60.0).abs() < 0.5, "from {from}: {least} to {most}, {sum}");
        }
        let (blows, steps) = run(None, 0, 180);
        assert!((blows + steps - 90.0).abs() < 0.01 && blows < 2.0, "{blows} {steps}");
        assert_eq!(Rate::default().struck(blow, 1.0, None, Some((7.0, true)), || 1.0), (7.0, true), "rolled already");
    }
}
