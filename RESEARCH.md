# RESEARCH (Phase 0)

Answers come from reading `data/gga/protocol.py`, `data/gga/game.py`, `data/kaggle_evaluation/`
and both starter notebooks. Each answer cites file and line. Status: NOT STARTED (data not downloaded).

1. Does game time follow the wall clock, or does the harness simulate latency?
2. Is `step()` called at every decision point, or only after the previous reply returns? Is a background thread safe?
3. Is a game's score the best value so far or the final value?
4. What does each sample game show on screen (score, lives, game over)?
5. Which models and weights do the starters use, and how do they handle latency?
6. How is a `sequence` executed, and how does a later reply interact with a running one?

## Baseline runs (0d)
Stub (always skip) and random agents, 1 minute per sample game. Not run yet.

## VLM latency (0e)
Needs a GPU. Not run yet.
