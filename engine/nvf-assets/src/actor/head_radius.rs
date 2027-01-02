//! How large a head model is, as the talk camera goes by it (docs/design/dialogue-play.md §8.8):
//! the spheres its skin data stores, one per bone, placed on the skeleton at rest and merged
//! into one.

use super::*;
use fnv_nif::Struct;

/// The smallest sphere around the spheres `a` and `b` (center, radius).
fn merged(a: (Vec3, f32), b: (Vec3, f32)) -> (Vec3, f32) {
    let apart = a.0.distance(b.0);
    if apart + b.1 <= a.1 {
        a
    } else if apart + a.1 <= b.1 {
        b
    } else {
        let radius = (apart + a.1 + b.1) * 0.5;
        (a.0 + (b.0 - a.0) * ((radius - a.1) / apart), radius)
    }
}

/// The skin spheres of every skinned shape in `dec`, each in the frame of its bone as `skel` has
/// it at rest, merged in the file's order. Bones the skeleton doesn't have are left out.
fn merged_radius(dec: &Decoded, skel: &PreparedSkeleton) -> Option<f32> {
    let mut all: Option<(Vec3, f32)> = None;
    for shape in dec.blocks.iter().flatten() {
        let Some(instance) = shape.block_ref("skin_instance").and_then(|r| dec.get(r)) else { continue };
        let Some(data) = instance.block_ref("data").and_then(|r| dec.get(r)) else { continue };
        let bones = instance.refs("bones").unwrap_or_default();
        for (&bone, entry) in bones.iter().zip(data.list("bone_list").unwrap_or_default()) {
            let name = dec.get(bone).and_then(|b| b.text("name"));
            let Some(&at) = name.and_then(|n| skel.by_name.get(n)) else { continue };
            let Value::Struct(entry) = entry else { continue };
            let Some((center, radius)) = entry.strukt("bounding_sphere").and_then(sphere) else { continue };
            let here = (skel.bind_world[at].transform_point3(center), radius);
            all = Some(all.map_or(here, |a| merged(a, here)));
        }
    }
    all.map(|a| a.1)
}

/// A stored sphere that says something: finite, and not a point.
fn sphere(s: &Struct) -> Option<(Vec3, f32)> {
    let c: [f32; 3] = s.floats("center")?.try_into().ok()?;
    let (c, r) = (Vec3::from_array(c), s.float("radius")?);
    (c.is_finite() && r.is_finite() && r > 0.0).then_some((c, r))
}

/// The radius of the head model at `path` on `skel`, in the skeleton's units. None when the file
/// can't be read or stores no such spheres.
pub fn head_radius(data: &GameData, path: &str, skel: &PreparedSkeleton) -> Option<f32> {
    let (_, _, dec) = decode(data, path).ok()?;
    merged_radius(&dec, skel)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn strukt<const N: usize>(fields: [(&str, Value); N]) -> Struct {
        Struct { fields: fields.into_iter().map(|(n, v)| (n.into(), v)).collect() }
    }

    /// A shape skinned to the bones named, each with its sphere (made up).
    fn head(bones: &[(&str, [f32; 3], f32)]) -> Decoded {
        let entries = bones.iter().map(|(_, c, r)| Value::Struct(strukt([("bounding_sphere", Value::Struct(strukt([("center", Value::Floats(c.to_vec())), ("radius", Value::Float(*r))])))]))).collect();
        let mut blocks = vec![
            Ok(strukt([("skin_instance", Value::Ref(1))])),
            Ok(strukt([("data", Value::Ref(2)), ("bones", Value::RefList((0..bones.len()).map(|i| i as i32 + 3).collect()))])),
            Ok(strukt([("bone_list", Value::List(entries))])),
        ];
        blocks.extend(bones.iter().map(|(n, ..)| Ok(strukt([("name", Value::Str { index: None, text: Some((*n).into()) })]))));
        Decoded { lineage: vec![Vec::new(); blocks.len()], blocks }
    }

    /// A neck at 100 up and a head bone at 110, turned so that its own x points up.
    fn skeleton() -> PreparedSkeleton {
        let head = Affine3A::from_rotation_translation(Quat::from_rotation_y(-std::f32::consts::FRAC_PI_2), Vec3::new(0.0, 0.0, 110.0));
        PreparedSkeleton {
            names: vec![None, Some("Neck".into()), Some("Head".into())],
            bind_world: vec![Affine3A::IDENTITY, Affine3A::from_translation(Vec3::new(0.0, 0.0, 100.0)), head],
            by_name: HashMap::from([("Neck".to_string(), 1), ("Head".to_string(), 2)]),
            ..Default::default()
        }
    }

    #[test]
    fn the_bones_spheres_are_placed_at_rest_and_merged() {
        // The neck's reaches from 97 to 103; the head's stands 4 along its own x, which is up:
        // from 104 to 124. Together 97 to 124.
        let r = merged_radius(&head(&[("Neck", [0.0; 3], 3.0), ("Head", [4.0, 0.0, 0.0], 10.0)]), &skeleton()).unwrap();
        assert!((r - 13.5).abs() < 1e-4, "{r}");
        // One inside the other adds nothing, whichever comes first.
        for bones in [[("Neck", [0.0, 0.0, 10.0], 2.0), ("Head", [0.0; 3], 9.0)], [("Head", [0.0; 3], 9.0), ("Neck", [0.0, 0.0, 10.0], 2.0)]] {
            assert!((merged_radius(&head(&bones), &skeleton()).unwrap() - 9.0).abs() < 1e-4);
        }
    }

    #[test]
    fn a_model_without_usable_spheres_says_nothing() {
        assert_eq!(merged_radius(&head(&[]), &skeleton()), None);
        assert_eq!(merged_radius(&head(&[("Tail", [0.0; 3], 5.0)]), &skeleton()), None, "a bone the skeleton doesn't have");
        assert_eq!(merged_radius(&head(&[("Head", [0.0; 3], f32::NAN)]), &skeleton()), None);
        let some = merged_radius(&head(&[("Head", [f32::INFINITY, 0.0, 0.0], 50.0), ("Neck", [0.0; 3], 3.0)]), &skeleton());
        assert_eq!(some, Some(3.0), "the broken one is left out, the good one counts");
    }
}
