//! The lamps' highlight in display values (`NVF_LAMP_SHINE`, nvf-assets nif_material.rs
//! `lamp_shine_applies`; docs/spec-notes/world.md section 8, "The lamps' highlight"), composed
//! through Bevy's shader cache and validated by Naga, without a render device.

use crate::support;
use support::{Compiled, Compiler};

const NIF: &str = "nvf_assets/nif_material.wesl";
const DEF: &str = "NVF_LAMP_SHINE";

fn has_function(compiled: &Compiled, name: &str) -> bool {
    compiled.module.functions.iter().any(|(_, f)| f.name.as_deref().is_some_and(|n| n.contains(name)))
}

#[test]
fn the_highlight_is_drawn_only_under_its_def_and_display_value_lighting() {
    let mut display = Compiler::with_reflection_gate();
    for extra in [&[][..], &["MAY_DISCARD"][..], &["NVF_AMBIENT_OCCLUSION"][..], &["ENVIRONMENT_MAP", "NVF_PBR_REFLECT"][..]] {
        assert!(!has_function(&display.compile(NIF, extra), "nvf_lamp_shine"), "{extra:?}: off without the def");
        let with: Vec<&'static str> = extra.iter().copied().chain([DEF]).collect();
        assert!(has_function(&display.compile(NIF, &with), "nvf_lamp_shine"), "{with:?}: on with it");
    }
    let mut physical = Compiler::with_physical_pbr();
    assert!(!has_function(&physical.compile(NIF, &[DEF]), "nvf_lamp_shine"), "Physical lighting keeps its own highlight");
    let mut rt = Compiler::with_rt_shadows_hook();
    assert!(has_function(&rt.compile(NIF, &[DEF, "NVF_AMBIENT_OCCLUSION"]), "nvf_lamp_shine"), "with the RT lamp shadows' hook");
}

#[test]
fn the_glossiness_comes_back_from_the_roughness() {
    // nif_spawn.rs `gloss_roughness` and the shader's way back (`nvf_lamp_shine`).
    let source = std::fs::read_to_string(
        std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../vendor/bevy_pbr/src/render/pbr_functions.wesl"),
    )
    .unwrap();
    assert!(source.contains("let gloss = max(2.0 / max(r2 * r2, 0.0001) - 2.0, 0.0);"));
    for gloss in [0.0f32, 2.0, 10.0, 60.0, 100.0] {
        let roughness = (2.0 / (gloss + 2.0)).sqrt().sqrt();
        let r2 = roughness * roughness;
        let back = (2.0 / (r2 * r2).max(0.0001) - 2.0).max(0.0);
        assert!((back - gloss).abs() < 0.01 * gloss.max(1.0), "{gloss} came back as {back}");
    }
}

/// With the def for a device that gives barycentric coordinates the halfway direction comes from
/// the triangle's corners; without it from the fragment. (nvf-assets `lamp_shine_corners` keeps it
/// out of the shaders with ray-traced lighting.)
#[test]
fn the_halfway_direction_is_worked_out_at_the_corners_where_the_device_can() {
    const CORNERS: &str = "NVF_LAMP_SHINE_CORNERS";
    let mut display = Compiler::with_reflection_gate();
    for extra in [&[][..], &["MAY_DISCARD"][..], &["NVF_AMBIENT_OCCLUSION"][..], &["ENVIRONMENT_MAP", "NVF_PBR_REFLECT"][..]] {
        let with = |more: &[&'static str]| extra.iter().chain(more).copied().collect::<Vec<_>>();
        let pixel = display.compile(NIF, &with(&[DEF]));
        assert!(!has_function(&pixel, "nvf_shine_half") && !pixel.wgsl.contains("barycentric"), "{extra:?}: per pixel");
        let corner = display.compile(NIF, &with(&[DEF, CORNERS]));
        assert!(has_function(&corner, "nvf_shine_half") && corner.wgsl.contains("@builtin(barycentric)"), "{extra:?}: per corner");
        assert!(has_function(&corner, "nvf_solve_shine_corners"), "{extra:?}: solved apart, for lit fragments only");
    }
}

/// `nvf_set_shine_corners` and `nvf_solve_shine_corners` on the CPU, in f32: a pixel of a triangle seen in perspective and its
/// two neighbors give the three corners back, one of them behind the eye.
#[test]
fn the_corners_come_back_from_the_shares() {
    type V = [f32; 3];
    let dot = |a: V, b: V| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    let cross = |a: V, b: V| [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    let sub = |a: V, b: V| [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
    let mul = |a: V, k: f32| a.map(|v| v * k);
    // From the eye, looking along -z; a floor 35 below it.
    let corners: [V; 3] = [[-300.0, -35.0, -20.0], [250.0, -35.0, 90.0], [40.0, -35.0, -700.0]];
    let normal = cross(sub(corners[1], corners[0]), sub(corners[2], corners[0]));
    // h.xyz (the ray of depth 1) and the shares times h.w (1 / depth), at a pixel.
    let at = |x: f32, y: f32| {
        let ray = [(x - 1280.0) / 1100.0, -(y - 720.0) / 1100.0, -1.0];
        let depth = dot(corners[0], normal) / dot(ray, normal);
        let p = mul(ray, depth);
        let share = [1, 2, 0].map(|i| {
            let (a, b) = (corners[i], corners[(i + 1) % 3]);
            dot(cross(sub(a, p), sub(b, p)), normal) / dot(normal, normal)
        });
        (ray, mul(share, 1.0 / depth), depth, share)
    };
    for (x, y) in [(1200.5, 1000.5), (1300.5, 1300.5), (1290.5, 800.5)] {
        let ((h, q, depth, share), right, down) = (at(x, y), at(x + 1.0, y), at(x, y + 1.0));
        assert!(share.iter().all(|s| *s > 0.0) && depth > 0.0, "{x} {y} is on the triangle: {share:?}");
        let (q0, qx, qy) = (share, mul(sub(right.1, q), depth), mul(sub(down.1, q), depth));
        let (h0, hx, hy) = (mul(h, depth), mul(sub(right.0, h), depth), mul(sub(down.0, h), depth));
        let (a, b, c) = (cross(qx, qy), cross(qy, q0), cross(q0, qx));
        let det = dot(q0, a);
        for i in 0..3 {
            let back: V = std::array::from_fn(|k| (a[i] * h0[k] + b[i] * hx[k] + c[i] * hy[k]) / det);
            let off = dot(sub(back, corners[i]), sub(back, corners[i])).sqrt();
            assert!(off < 0.02 * dot(corners[i], corners[i]).sqrt(), "corner {i} at {x} {y}: {back:?}, not {:?}", corners[i]);
        }
    }
}
