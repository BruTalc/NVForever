# Code mod gameplay notifications

[design] An authoritative detonation produces one event for subscribers, independently
of the number of victims. In co-op the host accepts a reported blast from a live,
nearby sender with a known actor and explosion record. The extra water splash does
not count. Unknown weapon and shooter IDs use zero. The queue uses the existing
event limit and ownership rules.

[design] Only a subscribed pre-damage callback can read the additional origin record.
Each point can be absent. A known blast centre belongs to the explosion, while
source and victim positions use available actor positions with reference fallbacks.
The host clears the record before propagating a guest error.

[design] An explicit local Pip-Boy selection sets one pending bit on the registered
station. Repeated picks coalesce. Switching off never creates a pick. Only its current
owner can consume it. Rollback restores a consumed bit on a surviving station.
Travel, load, station removal and owner retirement discard pending input.
