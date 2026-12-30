// One blood splat on the screen (docs/spec-notes/screen-splatter.md §6): it darkens the
// shown picture by the square of what its shape leaves, and leaves a dark red.
import bevy_ui_render::ui_vertex_output::UiVertexOutput;

// x: the splat's opacity now; y: the power of `1 - alpha`; z: the red's strength.
@group(1) @binding(0)
var<uniform> splat: vec4<f32>;
@group(1) @binding(1)
var picture: texture_2d<f32>;
@group(1) @binding(2)
var picture_sampler: sampler;

@fragment
fn fragment(in: UiVertexOutput) -> @location(0) vec4<f32> {
    // The original draws the atlas's cell turned by half a turn.
    let texel = textureSample(picture, picture_sampler, vec2<f32>(1.0) - in.uv);
    let alpha = clamp(texel.a * splat.x, 0.0, 1.0);
    // Only the colour's hue: the original's splats are about equally dark red all over.
    let hue = texel.rgb / max(max(texel.r, max(texel.g, texel.b)), 1e-3);
    return vec4<f32>(hue * splat.z, 1.0 - pow(1.0 - alpha, splat.y));
}
