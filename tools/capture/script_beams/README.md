# Lamps and beams a script switches on

`printed/survey.txt` is what `crates/fnv-world/examples/dormant_emittance_survey.rs` printed on
2026-12-31 for the base game and its DLC, at e4b328e139: the placed references that start
disabled, name an outside source (XEMI) and have a shape that takes its color
([world.md](../../../docs/spec-notes/world.md) §8). It is the most the fix can reach. Whether a
script ever enables one, and with a fade, was not read.

```
cargo run --release -p fnv-world --example dormant_emittance_survey -- <Data dir> schemas/fnv schemas/nif
```
