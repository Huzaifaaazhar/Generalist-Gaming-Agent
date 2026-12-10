# RESEARCH (Phase 0)

Sources: the competition dataset (`gga/`, `kaggle_evaluation/`, `submission/agent.py`, `games.json`;
harness `v0.1.3-266-g5069720`, downloaded 2026-12-10), the two organizer starter notebooks and local runs.
File references are to the dataset root.

## Answers to the six questions

### 1. Does game time follow the wall clock, or does the harness simulate latency?
Both, in a specific way: **the game runs on a virtual clock held to real time.**
- The page's clocks (`performance.now`, `Date`, `requestAnimationFrame`, timers, CSS animations) advance only when the
  harness runs a frame, exactly 1/20 s per frame (`gga/lockstep.py` docstring, `LOCKSTEP_JS`). So the game computes
  the same frames however loaded the machine is.
- A fast machine is held to the wall clock: game time never runs ahead of real time (1.0x).
- A slow machine renders the same frames more slowly. Then a reply counts as received at the later of the frames
  actually run, or the frames a full-speed game would have run since the observation was handed out
  (`protocol.rules()`). **Latency is always charged at full-speed rates**, so a slow renderer does not give the
  agent free thinking time.
- The episode is 10 game-minutes. On a machine too slow to render it, it ends 30 s before its wall-clock allowance
  (budget + 240 s slack, `gga/game.py WALL_SLACK_S`).
- Measured here (4 CPUs, no GPU, SwiftShader software WebGL): Off Line ran at speed 1.0; Asteroid Capitalist at
  about 0.45x (28 game-s in 64 wall-s). Kaggle's numbers: see `kaggle/phase0_gpu` results.

### 2. Is `step()` called at every decision point, or only after the previous reply returns? Is a background thread safe?
- **Strictly one call at a time.** Each observation is one grid point (every 4 frames = 200 ms). The reply takes
  effect at the first grid point after the frame it counts as received at, and **the next observation is that
  grid point** (`protocol.rules()`, `submission/agent.py` docstring). Calls never overlap or queue.
- A reply reaches the very next grid point only if it arrives within 3 frames (150 ms) of the handout; the sample
  agent's docstring puts the practical budget at about 130 ms including transport. Slower replies land later but
  are never dropped.
- While `step()` runs, the previous program keeps playing (`sequence` runs "while you think").
- **Background threads are fine.** Locally the agent runs in its own persistent process (`gga/agent_worker.py`);
  in the evaluation the inference server imports `/kaggle/working/agent.py` into the notebook's own process
  (`kaggle_evaluation/gga/gga_inference_server.py`; both starters write `from __main__ import Agent`). The process
  lives for the whole run, so a planner thread keeps working between calls.
- Limits: 90 s per decision (the evaluation ends that game), 15 min to load before game 1.

### 3. Is a game's score the best value so far or the final value?
**The best value over the episode.** `Game._merge` keeps `max(best, reading)` (min for minimize metrics), and a
menu, setup or loading poll does not erase it (`gga/game.py get_score`, `_merge`). Normalization:
`(best - floor) / (reference - floor)`, clamped to [0, 1], where floor is raised to what an idle agent (presses
nothing) scores, so **doing nothing earns 0** (`gga/scoring.py normalize`, `floor_of`). The leaderboard is the
unweighted mean over games (`aggregate`).
Consequences: dying costs only the time to restart; risky exploration is nearly free; a game where the agent never
starts or never scores anything is the real loss. Cavebots counts the best single battle.

### 4. What does each sample game show on screen?
From `games.json` (descriptions and controls are what the agent receives in `obs.info`); screenshots in
`logs/frames/` after the baseline runs.

| Game (genre) | Viewport | Start | Controls | Score metric (reference) |
| --- | --- | --- | --- | --- |
| Asteroid Capitalist (Action) | 1600x1000 | Click Play | WASD/arrows fly, mouse aims, hold left button fires | dollars from kills (5760) |
| Blarglike (Adventure) | 1600x1000 | Any key | Arrow keys, one grid step per press; R restarts | floor x nutrients (902, floor 1) |
| Cavebots (Strategy) | 1600x900 | Click PLAY | Left-click dig, right-click move Core, hover + Q/W/E/R build, arrows scroll | seconds survived in best battle (600) |
| Off Line (Racing) | 640x640 | Space | Arrow keys steer; Space restarts | time on the line (781) |

Four very different control schemes (mouse aim + hold fire; turn-based grid; RTS mouse + hotkeys; steering), which
is a fair preview of the hidden 28.

### 5. Which models do the starters use, and how do they handle latency?
Both organizer starters run on `NvidiaRtxPro6000`, internet off, with the competition data attached.

| Starter | Model | How it decides | Latency handling |
| --- | --- | --- | --- |
| Gemma 4 31B on Transformers | `google/gemma-4/Other/gemma-4-31b-it-qat-w4a16-ct/2` (4-bit QAT weights, dequantized to bf16 at load) | Writes one JSON action per screenshot; coordinates on a 0-999 grid; frame resized to 768 px | Synchronous; prompt-lookup decoding (about 2x faster); every reply padded to exactly 1.25 s for repeatability |
| Drex Max Decision Model | `nace-ai/drex-max/Transformers/v1/1` (Nace.AI Open RAIL-M) | One forward pass scores 255 fixed options (wait, 59 key holds, 15x13 click grid); plays the argmax | Synchronous; also padded to 1.25 s |

Setup pattern used by both (worth copying): copy `kit/browsers` to `/tmp` and `chmod +x` (the input folder drops
executable bits), `dpkg -i kit/debs/*.deb`, `pip install --no-index --find-links kit/wheels playwright`, start Xvfb,
and pre-read the weights in 16 parallel streams before loading (the input mount is slow per stream). The last cell
writes `/kaggle/working/agent.py` as `from __main__ import Agent` and calls `GGAInferenceServer().run()`.

### 6. How is a `sequence` executed, and how does a later reply interact with a running one?
(`protocol.tools()` descriptions and `rules()`)
- A `sequence` is up to 200 steps; each step is the **complete** set of keys (max 8) and buttons to hold, an
  optional pointer target, and exactly one of `duration_ms` / `duration_frames`. Steps start on frame boundaries.
- **Every reply except `skip` replaces what is left of the running program.** Keys and buttons the replaced
  program would have released are released. `skip` (and a refused reply) leaves it running.
- A program's last state stays held for 10 s (200 frames, the watchdog) after it ends, unless a reply other than
  `skip` changes it; then everything is released.
- The nine single tools are short programs that keep whatever else is held. `wait` replaces the program but keeps
  held keys unless `release_inputs` is true.
- `obs.program`, `obs.program_left_s` and `obs.held` report the running program and held state;
  `obs.last_action` reports refusals, what was replaced, and dropped programs (reload/relaunch restart the game).
- Practical consequence (also noted by the top public notebook): if the agent replies every turn, any multi-step
  plan is cut off after one step. Reply `skip` while a planned sequence should finish.

## Other findings

- **Local runs are unscored.** The dataset ships no score readers (`gga/readers/__init__.py`: withheld because they
  enumerate hidden game ids). Local runs record behaviour, timing and video only. Phase 1 must build its own score
  readers for the sample games.
- `--agent` takes a path; the built-in agents named in `gga/runner.py` (random, idle, kaggle_baseline, qwen) are not
  in the dataset.
- Local runs use the original game builds without the evaluation's game fixes and fixed seeds.
- One Agent plays all games; a new game shows as `obs.elapsed_s` dropping back near 0, or the same `elapsed_s` with
  `last_action == {}`. A reload/relaunch shows in `last_action["dropped"]` with code `reload`/`relaunch`.
- `obs.info` includes `game_id`, `title` and `genre` **only for the 4 sample games**.

## Public leaderboard context (2026-12-10)
- 2,234 teams. The best public notebook scores 0.429 (`ozertuu/gga-agent-0-429`).
- That notebook routes the 4 sample games to hand-written pixel solvers that score near 1.0. Since the public
  score averages 16 games including those 4, its average on the 12 hidden public games is about
  (0.429 x 16 - 4) / 12 = **0.24**. The private leaderboard has none of the sample games, so this is the more
  honest benchmark for a general agent.
- Its general agent: Qwen3.8-Flash-Next (125B MoE, 6B active, 4-bit AutoRound) with an MTP drafter, served by an
  SGLang fork; a background "coach" model plus a fast actor and a 5 Hz Python controller. Startup about 6.5 min
  with a prebuilt cache.
- Per HARD RULE 1, sample-game solvers are not part of our plan; they do not transfer to the private set.

## Baseline runs (0d)
Filled in from `logs/` after `scripts/phase0_baselines.sh` finishes.

## VLM latency on the RTX Pro 6000 (0e)
Filled in from the Kaggle notebook `huzaifaazhar05/gga-phase0-gpu` when it finishes.
