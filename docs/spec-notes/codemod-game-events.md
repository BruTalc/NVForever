# Code mod gameplay notifications

[design] An authoritative detonation produces one event for subscribers, independently
of the number of victims. In co-op only the host simulation emits events.
Guest effects and water splashes are excluded. Unknown weapon and shooter IDs
use zero. The queue uses the existing event limit and ownership rules.

[design] Only a subscribed pre-damage callback can read the additional origin record.
Each point can be absent. A known blast centre belongs to the explosion, while
source and victim positions use available actor positions with reference fallbacks.
The host clears the record before propagating a guest error.

[design] An explicit local Pip-Boy selection sets one pending bit on the registered
station. Repeated picks coalesce. Switching off never creates a pick. Only its current
owner can consume it. Rollback restores a consumed bit on a surviving station.
Queued travel discards pending input before scripts run. Load, station removal
and owner retirement also discard it.
