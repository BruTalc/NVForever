# SuppressQuestMessages

[design] Check repeat calls to the no-argument command. Keep quest state and discovery notices independent of quest toast suppression.

[observed: 2026-12-28, FNV 1.4.0.525, xNVSE 6.4.9, JIP LN 57.30]
Isolated staging with the ten official masters in catalog order. Emit
[the catalog](../../tools/capture/nvse/catalogs/rm_suppress_quest_messages.json) with
`harness.py emit`, enter GSDocMitchellHouse from the main menu and run
the emitted steps with console logging. The console reached `PROBE_DONE`.

```text
PROBE|rm_suppress_quest_messages|calls=0,0,0
```

[design] Toggle suppression per session, independently of ToggleQuestMessages. Existing lines, map discoveries and quest state are unaffected. The repeated calls establish only the return value. A visible quest update between calls is still needed to discriminate toggle from one-shot suppression. The process exited with an access violation after the console marker.
