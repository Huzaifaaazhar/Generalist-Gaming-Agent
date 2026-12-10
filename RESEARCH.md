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
Command: `scripts/phase0_baselines.sh` (this container: 4 CPUs, no GPU, SwiftShader rendering), 1 minute per game.
Table: `python scripts/summarize_runs.py` (copy in `logs/phase0_baselines_table.md`). Local runs are unscored
(score readers are withheld), so this checks timing and behaviour, not points.

| Agent | Game | Steps | Wall s for 60 game s | Render speed | Load s | Lag frames |
| --- | --- | --- | --- | --- | --- | --- |
| idle | asteroid_capitalist / blarglike / cavebots / off_line | 299 each | 139 / 189 / 120 / 60 | 0.43 / 0.32 / 0.50 / 1.0 | 16-33 | 4 |
| random | same 4 | 299 each | 134 / 200 / 133 / 60 | 0.45 / 0.30 / 0.45 / 1.0 | 16-25 | 4 |
| organizers' sample | same 4 | 299 each | 146 / 189 / 138 / 60 | 0.41 / 0.32 / 0.43 / 1.0 | 16-24 | 4 |
| slow, sleeps 0.7 s per call | off_line | 75 | 60 | 1.0 | 15.6 | 16 |
| slow, sleeps 3 s per call | off_line | 19 | 60 | 1.0 | 15.6 | 64 |

What this shows:
* The game never waits for the agent. A 0.7 s reply costs 16 frames (0.8 s) of lag and cuts decisions from
  299 to 75 a minute; a 3 s reply leaves 19 decisions a minute. A slow model must therefore run in the
  background while a fast layer keeps replying (the design of `agent/agent.py`).
* This container's CPU renderer runs three of the four sample games at 0.3-0.5x speed; the harness slows
  the clock instead of skipping frames, so local wall times are longer but game time is the same. On the
  Kaggle RTX Pro 6000 machine all four run at 1.0x (table below).
* The idle agent never leaves the title screens (final frames in `data/runs/`): every game needs a correct
  first input (click Play, any key, PLAY, Space), so getting a game started is the first general skill.
* The organizers' sample agent (hold Right) dies within seconds in Off Line.

## Kaggle machine and render speed (0a, 0e)
Private notebook `huzaifaazhar05/gga-phase0-gpu` (source `kaggle/phase0_gpu/`, full output in
`logs/kaggle_phase0_gpu/`), run 2026-12-10, internet off, machine shape `NvidiaRtxPro6000`.

| Item | Value |
| --- | --- |
| GPU | NVIDIA RTX PRO 6000 Blackwell Server Edition, 96 GB, driver 580.178 |
| CPUs / RAM | 46 / 176 GB |
| Software | Python with torch 2.11.0+cu130, transformers 5.20.2, accelerate 1.15, fastapi, uvicorn; **no vLLM or SGLang in the image** |
| Setup (copy browsers, dpkg debs, pip from kit) | 19 s |

Render speed with the organizers' sample agent, 1 game-minute each. Chromium uses software GL (Mesa llvmpipe),
but with 46 CPUs every game keeps real time:

| Game | Speed | Load s | Decisions |
| --- | --- | --- | --- |
| Off Line | 1.000 | 17.1 | 299 |
| Asteroid Capitalist | 1.000 | 16.1 | 299 |
| Blarglike | 0.999 | 15.7 | 299 |
| Cavebots | 1.000 | 16.7 | 299 |

So 32 games x (10 min + about 16 s load) = about 5 h 29 min of the 9 h limit, leaving about 3.5 h for startup and slack.

## VLM latency on the RTX Pro 6000 (0e)
Plain transformers, bf16 (the w4a16 checkpoints dequantized at load, as the Gemma starter does), greedy, a
planner-style prompt (rules + brief + one frame), median of 3 runs after a warm-up. Frames: real mid-game
captures (1600x1000) resized to 512 and 1024 px on the long side. The test forced 48 new tokens; an action reply
is about 15-20 tokens, so the last column estimates a 20-token reply: prefill + 19 / decode rate.

| Model (Kaggle handle in MODELS.md) | Weights GB | Read + load s | Peak GPU GB | Input tokens (512 / 1024 px) | Prefill ms (512 / 1024) | Decode tok/s | 48-token reply ms | Est. 20-token reply ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3-VL-4B-Instruct | 8.9 | 12.7 + 1.6 | 9.1 | 300 / 780 | 30 / 51 | 77.5 | 634 / 661 | about 270 / 300 |
| Qwen3-VL-8B-Instruct | 17.5 | 25.6 + 1.7 | 17.8 | 300 / 780 | 39 / 70 | 58.4 | 842 / 877 | about 365 / 395 |
| Gemma 4 E4B it | 16.0 | 22.9 + 3.1 | 16.0 | 433 / 433 | 50 / 50 | 45.9 | 1075 | about 465 |
| Gemma 4 12B it (QAT w4a16 -> bf16) | 10.3 | 16.3 + 3.0 | 25.1 | 424 / 424 | 61 / 61 | 30.9 | 1584 | about 675 |
| Gemma 4 26B-A4B it (MoE) | 51.6 | 76.9 + 4.6 | 51.9 | 437 / 437 | 153 / 152 | 39.5 | 1342 | about 635 |
| Gemma 4 31B it (QAT w4a16 -> bf16; starter model) | 23.3 | 34.9 + 4.2 | 65.4 | 424 / 424 | 169 / 168 | 16.8 | 2966 | about 1300 |

Reading the numbers:
- **Decode, not prefill, dominates.** Prefill of a whole frame is 30-170 ms; every output token costs 13-60 ms.
  Short outputs (a compact action format, or scoring fixed options like the Drex starter) matter more than
  model size or image resolution.
- **Nothing here meets the 130 ms "next grid point" budget synchronously.** Even the 4B model needs about 270 ms
  for a 20-token reply, so a model call per grid point is impossible; this confirms the design of a fast
  non-blocking `step()` with the model planning in the background.
- Gemma 4 uses a fixed image token budget (about 280 image tokens) regardless of resolution; Qwen3-VL scales
  with pixels (300 vs 780 tokens) yet prefill stays under 75 ms, so higher resolution is cheap for Qwen.
- These are plain-transformers numbers with batch 1. A serving engine (vLLM, SGLang) with CUDA graphs is
  typically several times faster at decode, but none is in the Kaggle image: it would have to ship as offline
  wheels built for torch 2.11 / CUDA 13 / Blackwell (sm_120). That is the main open engineering question for
  Phase 2.
- Load is not a constraint: even the 52 GB MoE reads and loads in 82 s, far inside the 15-minute startup.
- Qualitatively, all six models gave a sensible first action on both frames: on Asteroid Capitalist's title
  screen all clicked the PLAY button (y = 625-649 on the 0-999 grid, PLAY is at about 625); on Blarglike all
  pressed an arrow key. The forced extra tokens show the Gemma models rambling after the JSON (stop at the
  first complete JSON object in practice).
- The largest model "well under a second" for a short reply in plain transformers is **Gemma 4 26B-A4B** (about
  635 ms) or **Qwen3-VL-8B** (about 365 ms); Gemma 4 31B (about 1.3 s) is not.
