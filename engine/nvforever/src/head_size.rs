//! How large the head of the person spoken to is, for the close-up
//! (`nvf_play::dialogue_zoom`, docs/design/dialogue-play.md §8.8): the radius of the bare head
//! their race and sex have ([`nvf_assets::actor::head_radius`]), times the scale they are drawn
//! at (placed or set by a script, and their own height).
//!
//! It goes by the race's head model and not by what is drawn, since a helmet that replaces the
//! head leaves the original's view as it is [observed: Chet in a helmet,
//! `tools/capture/talk_camera`]. The file is read as a conversation with someone of that kind
//! starts, and each model once.

use crate::limbs::ActorRig;
use bevy::prelude::*;
use nvf_assets::GameData;
use nvf_play::dialogue_look::SpeakerHead;
use nvf_play::script::ScriptState;
use nvf_play::PlaySet;
use std::collections::HashMap;

/// On a person's root, beside its [`ActorRig`] (`actors::spawn_body`): the archive path of the
/// head model of their race and sex.
#[derive(Component, Clone, Debug)]
pub struct HeadModel(pub String);

pub struct HeadSizePlugin;

impl Plugin for HeadSizePlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<SpeakerHead>().add_systems(Update, measure.before(PlaySet::Physics).run_if(resource_exists::<GameData>));
    }
}

/// How much larger than its skeleton an actor is drawn.
fn drawn_scale(root: &GlobalTransform) -> f32 {
    root.affine().matrix3.z_axis.length()
}

/// Say how large the speaker's head is, once per speaker: the framing is held for the
/// conversation (#6093), and so is this.
fn measure(
    script: Option<Res<ScriptState>>,
    listen: Option<Res<nvf_play::coop_listen::ListenCamera>>,
    data: Res<GameData>,
    people: Query<(&ActorRig, &HeadModel, &GlobalTransform)>,
    mut head: ResMut<SpeakerHead>,
    mut read: Local<HashMap<(String, String), Option<f32>>>,
) {
    let own = script.as_ref().and_then(|s| s.rt.as_ref()).and_then(|rt| rt.game.dialogue.as_ref().and_then(|_| rt.game.shown_speaker()));
    let Some(actor) = own.or(listen.and_then(|l| l.now).map(|e| e.actor)) else {
        head.set_if_neq(SpeakerHead(None));
        return;
    };
    if head.0.is_some_and(|h| h.0 == actor.0) {
        return;
    }
    let found = people.iter().find(|p| p.0.reference == actor.0).and_then(|(rig, model, root)| {
        let radius = *read.entry((rig.skeleton.clone(), model.0.clone())).or_insert_with(|| {
            let r = nvf_assets::actor::head_radius(&data, &model.0, &rig.skel);
            if r.is_none() {
                info!("dialogue zoom: {} says nothing of its size: its wearers are framed as a grown man", model.0);
            }
            r
        });
        Some((actor.0, radius? * drawn_scale(root)))
    });
    head.set_if_neq(SpeakerHead(found));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_head_grows_with_the_scale_its_actor_is_drawn_at() {
        let placed = Transform::from_scale(Vec3::splat(1.5)).with_rotation(Quat::from_rotation_x(-std::f32::consts::FRAC_PI_2)).with_translation(Vec3::new(40.0, 7.0, -900.0));
        let root = GlobalTransform::from(placed).mul_transform(Transform::from_scale(Vec3::splat(0.9)).with_rotation(Quat::from_rotation_z(2.0)));
        assert!((drawn_scale(&root) - 1.35).abs() < 1e-5);
    }
}
