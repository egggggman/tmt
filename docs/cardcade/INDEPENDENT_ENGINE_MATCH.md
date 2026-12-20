# Independent Engine Match

Run one arbitrary pair of 60-card deck files through the rules-faithful Cardcade engine.

```powershell
uv run python -m tools.cardcade_engine_match `
  --deck-a decks/april_oneil/PROTOTYPE_0.1.txt `
  --deck-b decks/casey_jones/PROTOTYPE_0.1.txt `
  --deck-a-id april `
  --deck-b-id casey `
  --seed 7231 `
  --output cardcade/runs/engine-independent/april-vs-casey
```

The command writes `engine-snapshot.json` with the deterministic event history.
The result is diagnostic only, not balance evidence, until the active readiness gates
are closed.
