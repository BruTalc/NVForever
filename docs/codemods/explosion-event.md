# Hearing a blast

With API 0.2 and the `events` permission, subscribe once to hear a blast even if
it misses every actor. A blast that hits several actors still emits one event.
A water splash adds no second event. Without a subscription the queue skips it.

```luau
function on_init()
    assert(events_v02.subscribe("explosion"))
end

function on_event_v02(kind, blast)
    if kind == "explosion" then
        log.info("Blast radius " .. blast.radius .. " from " .. blast.shooter_key)
    end
end
```

Use `events_v02.unsubscribe("explosion")` to stop. Compiled guests call
`events_v02::subscribe_explosion(true)` and implement `on_explosion(ExplosionInfo)`.
The host emits the event for local blasts and validated reports from connected
guests. A guest does not emit it for a replayed effect.

- `point` and `radius` use world game units. `damage` and `force` describe the
  blast before per-target falloff and armour.
- `explosion` identifies the explosion record. `weapon` and `shooter` are
  separate IDs, zero when unknown. Guest reports carry no weapon ID.
- Use the decimal string `shooter_key` for Luau table keys, including high IDs.

For a decision about one actor, see [pre-damage positions](api-0.3.md#pre-damage-positions).
