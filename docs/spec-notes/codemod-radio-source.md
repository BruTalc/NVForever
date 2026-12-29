# Spatial radio sources in code mods

[design] A mod can place a local receiver for a game station. Eight sources share the radio mixer. Keys allow 64 bytes, each callback allows 32 writes, and positions are bounded to ten million game units per axis. Range is positive up to 100000, volume is 0–1. Outside the source the gain falls linearly with distance. Inside it, the source takes the place of Pip-Boy playback. Sound paths allow 260 bytes and offsets up to one day. Repeated line updates within half a second preserve playback. Source slots sit below the range reserved for co-op listeners.

[design] API 0.4 stages requests in the calling instance’s transaction.
An uncaught Luau error discards its pending radio source writes before normal
error recovery. Unload and session changes retire the owner’s requests.
