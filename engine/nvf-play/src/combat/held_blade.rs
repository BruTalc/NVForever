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

use super::{Held, HeldImpact, ImpactFx, Knockback};

/// How long the lasting impact effect outlives the last word of it here, seconds [design:
/// it is told every step; this only ends it when the wielder is gone from play without a
/// word (a weapon put away, a death, another cell)].
pub const HELD_GRACE: f32 = 0.25;

/// The same in another player's game, which is told once a blow: the time to the next one,
/// with room for the way there [design].
pub const HELD_GRACE_REMOTE: f32 = 1.5;

/// What the held weapon does to one target.
#[derive(Debug, Clone, Copy, Default)]
pub(super) struct Rate {
    pub blow: HeldBlow,
    /// What the target's health lost of the last blow over what the blow dealt (the
    /// difficulty, a mod's change; 0: none lands).
    pub scale: f32,
    /// The part of a critical's roll left over.
    pub owed: f32,
    /// How the contact pushes the target back, renewed every step ([`held_push`]); none for
    /// one that is not pushed.
    pub push: Option<Knockback>,
}

impl Rate {
    /// A blow landed, worth `blow`: what of it comes off now, and whether with a critical.
    /// Here that is the step's `secs` (or `now`, its part worked out already) and the rest
    /// follows step by step. `whole`: the target's health is another player's game's to
    /// change (a co-op guest's hits, hits on another player), which gets the blow whole, the
    /// time since the last one; nothing then follows here.
    pub fn struck(&mut self, blow: HeldBlow, secs: f32, whole: Option<f32>, now: Option<(f32, bool)>, roll: impl FnMut() -> f32) -> (f32, bool) {
        self.blow = if whole.is_some() { HeldBlow::default() } else { blow };
        match (whole, now) {
            (Some(every), _) => blow.part(every, &mut self.owed, roll),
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

/// The hold going on: whom the blade has touched and the impact effect that lasts with it.
#[derive(Debug, Clone, Default)]
pub(super) struct HeldBlade {
    rates: HashMap<FormId, Rate>,
    shown: Option<ImpactFx>,
    /// The effect shown was told to the other players' games.
    told: bool,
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

    /// The effect at the contact this step: `fx`, or none when the blade touches nothing.
    /// What the drawing is told, and whether the other games are to hear that the effect
    /// they were told of is over.
    pub fn show(&mut self, fx: Option<ImpactFx>) -> (Vec<HeldImpact>, Option<ImpactFx>) {
        let same = |a: &ImpactFx, b: &ImpactFx| (a.impact, a.actor) == (b.impact, b.actor);
        let over = self.shown.filter(|old| !fx.as_ref().is_some_and(|new| same(old, new)));
        let mut out: Vec<HeldImpact> = over.map(|fx| HeldImpact { fx, secs: 0.0 }).into_iter().collect();
        out.extend(fx.map(|fx| HeldImpact { fx, secs: HELD_GRACE }));
        let end = over.filter(|_| std::mem::take(&mut self.told));
        self.shown = fx;
        (out, end)
    }

    /// A blow told the other games of `fx`, which lasts there too.
    pub fn tell(&mut self, fx: ImpactFx) -> Held {
        self.told = true;
        self.shown.get_or_insert(fx);
        Held::On
    }

    /// The hold is over: nobody is known any more, and the effect ends.
    pub fn end(&mut self) -> (Vec<HeldImpact>, Option<ImpactFx>) {
        self.rates.clear();
        if self.steps > 0 {
            bevy::log::info!("combat: held blade: {:.2} s of contact in {} steps, {:.1} damage", self.secs, self.steps, self.dealt);
        }
        (self.secs, self.steps, self.dealt) = (0.0, 0, 0.0);
        self.show(None)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn at(impact: u32, actor: Option<u32>, x: f32) -> ImpactFx {
        ImpactFx { impact: FormId(impact), shooter: FormId::PLAYER_REF, point: [x, 0.0, 0.0], normal: [0.0, 0.0, 1.0], dir: [1.0, 0.0, 0.0], actor, no_spray: false, no_decal: false, splatter: false, shot: None, stump: None }
    }

    fn ended(h: &(Vec<HeldImpact>, Option<ImpactFx>)) -> Vec<(FormId, Option<u32>)> {
        h.0.iter().filter(|h| h.secs == 0.0).map(|h| (h.fx.impact, h.fx.actor)).collect()
    }

    /// One effect lasts through the contact and moves with it; it ends when the blade
    /// touches nothing, and the hold's end says so once.
    #[test]
    fn one_effect_lasts_through_the_contact() {
        let mut b = HeldBlade::default();
        for x in [0.0, 1.0, 2.0] {
            let h = b.show(Some(at(1, Some(7), x)));
            assert_eq!((h.0.len(), h.0[0].fx.point[0], h.0[0].secs), (1, x, HELD_GRACE));
            assert!(h.1.is_none());
        }
        assert_eq!(ended(&b.show(None)), [(FormId(1), Some(7))]);
        assert!(b.show(None).0.is_empty() && b.end().0.is_empty(), "said once");
        b.touch(FormId(7));
        b.show(Some(at(1, Some(7), 0.0)));
        assert_eq!(ended(&b.end()), [(FormId(1), Some(7))], "let go");
        assert!(b.rate(FormId(7)).is_none(), "the next hold starts anew");
    }

    /// The push is a hit's, not a blow's: near the original's 39 units in the first second,
    /// where a whole blow would throw the target out of reach at once.
    #[test]
    fn a_held_blade_pushes_as_one_hit_does() {
        let rules = Rules::default();
        let blow = HeldBlow { per_second: 35.5, critical: 5.0, chance: 10.0 };
        let push = held_push(&rules, &blow, 5.0);
        assert!((25.0..45.0).contains(&push), "{push}");
        assert!(knockback_force(&rules, blow.per_second, 5.0) > 4.0 * push);
    }

    /// In co-op a held blade's damage goes over as whole blows, and none of it comes off here
    /// as well; alone it comes step by step. Both make the same damage a second.
    #[test]
    fn a_blow_for_another_players_game_is_whole_and_nothing_follows_here() {
        let blow = HeldBlow { per_second: 30.0, critical: 0.0, chance: 0.0 };
        let run = |whole: Option<f32>| {
            let (mut r, mut blows, mut steps) = (Rate::default(), 0.0, 0.0);
            for i in 0..180 {
                if i % 60 == 0 {
                    blows += r.struck(blow, 1.0 / 60.0, whole, None, || 1.0).0;
                } else {
                    let own = r.blow;
                    steps += own.part(1.0 / 60.0, &mut r.owed, || 1.0).0;
                }
            }
            (blows, steps)
        };
        let (blows, steps) = run(Some(1.0));
        assert!((blows - 90.0).abs() < 0.01 && steps == 0.0, "{blows} {steps}");
        let (blows, steps) = run(None);
        assert!((blows + steps - 90.0).abs() < 0.01 && blows < 2.0, "{blows} {steps}");
        assert_eq!(Rate::default().struck(blow, 1.0, None, Some((7.0, true)), || 1.0), (7.0, true), "rolled already");
    }

    /// The other players' games get a word a blow and at most one end for each, never one a
    /// frame, also when the contact comes and goes every frame.
    #[test]
    fn a_held_blade_sends_by_the_blow_not_by_the_frame() {
        for fps in [20, 60, 144] {
            for flickers in [false, true] {
                let mut b = HeldBlade::default();
                let (mut blows, mut ends) = (0, 0);
                for i in 0..fps * 3 {
                    let fx = (!flickers || i % 2 == 0).then(|| at(1, Some(7), i as f32));
                    ends += usize::from(b.show(fx).1.is_some());
                    if i % fps == 0 {
                        b.tell(at(1, Some(7), i as f32));
                        blows += 1;
                    }
                }
                ends += usize::from(b.end().1.is_some());
                assert_eq!((blows, ends), (3, if flickers { 3 } else { 1 }), "{fps} fps, {flickers}");
            }
        }
    }

    /// Another target, or another material on the way (flesh, then the wall behind), ends
    /// the effect and starts one of its own.
    #[test]
    fn a_new_target_or_material_starts_a_new_effect() {
        let mut b = HeldBlade::default();
        b.show(Some(at(1, Some(7), 0.0)));
        let h = b.show(Some(at(1, Some(8), 0.0)));
        assert_eq!(ended(&h), [(FormId(1), Some(7))]);
        assert_eq!(h.0.last().map(|h| (h.fx.actor, h.secs)), Some((Some(8), HELD_GRACE)));
        let h = b.show(Some(at(2, None, 0.0)));
        assert_eq!(ended(&h), [(FormId(1), Some(8))]);
        assert_eq!(h.0.last().map(|h| h.fx.impact), Some(FormId(2)));
    }

    /// The other players' games hear of the end only of what they were told of, and once.
    #[test]
    fn the_other_games_hear_one_end() {
        let mut b = HeldBlade::default();
        b.show(Some(at(1, Some(7), 0.0)));
        assert!(b.show(None).1.is_none(), "never told, nothing to end");
        b.show(Some(at(1, Some(7), 0.0)));
        assert_eq!(b.tell(at(1, Some(7), 0.0)), Held::On);
        assert!(b.show(Some(at(1, Some(7), 3.0))).1.is_none(), "it goes on, no word a frame");
        assert_eq!(b.show(None).1.map(|f| f.impact), Some(FormId(1)));
        assert!(b.end().1.is_none());
    }
}
