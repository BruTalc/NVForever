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
