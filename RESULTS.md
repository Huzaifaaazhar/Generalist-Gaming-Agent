# Results

## Run 1: Kaggle RTX Pro 6000, 2026-12-10 (`kaggle/suite_eval`, version 4)

36 practice games, 2 minutes each, 1 seed. Outputs: `logs/kaggle_suite_eval_v4/`. Scores are the harness's normalized best (0-1).

| game | split | random | fast (no model) | fast + Qwen3-VL 8B planner |
|---|---|---|---|---|
| below_fold | suite_edge | 0.000 | 0.000 | 0.000 |
| consent_wall | suite_edge | 0.067 | 0.133 | 0.133 |
| dim_stars | suite_edge | 0.013 | 0.562 | 0.562 |
| dom_bakery | suite_edge | 0.001 | 0.000 | 0.000 |
| hold_steady | suite_edge | 0.000 | 0.168 | 0.168 |
| hover_harvest | suite_edge | 0.043 | 0.057 | 0.057 |
| lap_timer | suite_edge | 0.000 | 0.250 | 0.253 |
| portrait_catch | suite_edge | 0.120 | 0.120 | 0.120 |
| stillness | suite_edge | 0.005 | 0.002 | 0.011 |
| text_quest | suite_edge | 0.000 | 0.000 | 0.000 |
| tutorial_gate | suite_edge | 0.067 | 0.000 | 0.000 |
| vault_code | suite_edge | 0.000 | 0.000 | 0.000 |
| combo_keys | suite_holdout | 0.000 | 0.000 | 0.000 |
| garden_wait | suite_holdout | 0.350 | 0.450 | 0.450 |
| gravity_flip | suite_holdout | 0.207 | 0.318 | 0.318 |
| math_entry | suite_holdout | 0.000 | 0.040 | 0.040 |
| mine_flags | suite_holdout | 0.812 | 0.500 | 0.500 |
| mirror_walk | suite_holdout | 0.067 | 0.067 | 0.067 |
| mystery_clicks | suite_holdout | 0.067 | 0.000 | 0.000 |
| turret_defense | suite_holdout | 0.391 | 0.398 | 0.398 |
| charge_launch | suite_train | 0.000 | 0.000 | 0.000 |
| click_targets | suite_train | 0.000 | 1.000 | 1.000 |
| coin_clicker | suite_train | 0.004 | 0.112 | 0.112 |
| drag_sort | suite_train | 0.000 | 0.033 | 0.033 |
| jump_runner | suite_train | 0.167 | 0.266 | 0.266 |
| lane_dodger | suite_train | 0.750 | 0.330 | 0.330 |
| maze_steps | suite_train | 0.022 | 0.045 | 0.060 |
| memory_pairs | suite_train | 0.125 | 0.000 | 0.000 |
| menu_gauntlet | suite_train | 0.000 | 0.000 | 0.000 |
| paddle_mouse | suite_train | 0.150 | 0.550 | 0.550 |
| rhythm_tap | suite_train | 0.005 | 0.010 | 0.010 |
| scroll_finder | suite_train | 0.000 | 0.200 | 0.200 |
| simon_colors | suite_train | 0.100 | 0.100 | 0.100 |
| slide_puzzle | suite_train | 0.100 | 0.167 | 0.167 |
| snake_wasd | suite_train | 0.000 | 0.000 | 0.000 |
| typing_words | suite_train | 0.000 | 0.158 | 0.158 |
| **mean suite_train** | | 0.089 | 0.186 | 0.187 |
| **mean suite_holdout** | | 0.237 | 0.222 | 0.222 |
| **mean suite_edge** | | 0.026 | 0.108 | 0.109 |
| **mean all 36** | | 0.101 | 0.168 | 0.168 |

Diagnosis:
* The planner was effectively off: 1,884 of 1,931 replies gave no usable ops (server stats), average 2.15 s
  per reply with 4 games sharing one model. The fast and planner columns are therefore almost identical (same
  seeds, same fast-layer behaviour). Suspected cause: replies cut off at 80 new tokens before the JSON closed;
  the parser now salvages complete ops and logs raw replies (`kaggle/vlm_probe` checks this on the real model).
* The fast layer beats random on train (0.186 vs 0.089) and edge (0.108 vs 0.026) but not on held-out
  (0.222 vs 0.237): random wins lane_dodger, mine_flags, memory_pairs, mystery_clicks. The explorer rewarded
  any screen change, including motion the game makes by itself; it now credits only change above an idle
  baseline and keeps 25% uniform exploration.
* Zero everywhere: below_fold, charge_launch, combo_keys, menu_gauntlet, snake_wasd, text_quest, vault_code,
  dom_bakery: they need reading the screen (codes, text choices, menus) or sustained purposeful control,
  which is the planner's job.

## Run 2: Kaggle, fixed planner parsing (`kaggle/suite_eval` version 5, `logs/kaggle_suite_eval_v5/`)

Same 36 games, 2 minutes, 1 seed; planner runs 2 games at a time. Planner: 1,476 replies, 37 unusable (2.5%), 0.89 s mean.

| game | split | fast | fast + planner |
|---|---|---|---|
| below_fold | suite_edge | 0.060 | 0.060 |
| consent_wall | suite_edge | 0.217 | 0.100 |
| dim_stars | suite_edge | 0.525 | 0.163 |
| dom_bakery | suite_edge | 0.000 | 0.000 |
| hold_steady | suite_edge | 0.178 | 0.050 |
| hover_harvest | suite_edge | 0.071 | 0.029 |
| lap_timer | suite_edge | 0.237 | 0.114 |
| portrait_catch | suite_edge | 0.080 | 0.120 |
| stillness | suite_edge | 0.015 | 0.016 |
| text_quest | suite_edge | 0.250 | 1.000 |
| tutorial_gate | suite_edge | 0.000 | 0.000 |
| vault_code | suite_edge | 0.000 | 0.000 |
| combo_keys | suite_holdout | 0.000 | 0.033 |
| garden_wait | suite_holdout | 0.525 | 0.050 |
| gravity_flip | suite_holdout | 0.273 | 0.318 |
| math_entry | suite_holdout | 0.040 | 0.080 |
| mine_flags | suite_holdout | 0.825 | 0.725 |
| mirror_walk | suite_holdout | 0.067 | 0.000 |
| mystery_clicks | suite_holdout | 0.083 | 0.067 |
| turret_defense | suite_holdout | 0.398 | 0.398 |
| charge_launch | suite_train | 0.000 | 0.000 |
| click_targets | suite_train | 1.000 | 0.537 |
| coin_clicker | suite_train | 0.183 | 0.087 |
| drag_sort | suite_train | 0.000 | 0.033 |
| jump_runner | suite_train | 0.215 | 0.215 |
| lane_dodger | suite_train | 0.330 | 0.330 |
| maze_steps | suite_train | 0.068 | 0.060 |
| memory_pairs | suite_train | 0.125 | 0.062 |
| menu_gauntlet | suite_train | 0.000 | 0.150 |
| paddle_mouse | suite_train | 0.100 | 0.550 |
| rhythm_tap | suite_train | 0.005 | 0.010 |
| scroll_finder | suite_train | 0.100 | 0.100 |
| simon_colors | suite_train | 0.100 | 0.100 |
| slide_puzzle | suite_train | 0.167 | 0.167 |
| snake_wasd | suite_train | 0.000 | 0.000 |
| typing_words | suite_train | 0.117 | 1.000 |
| **mean suite_train** | | 0.157 | 0.213 |
| **mean suite_holdout** | | 0.276 | 0.209 |
| **mean suite_edge** | | 0.136 | 0.138 |
| **mean all 36** | | 0.176 | 0.187 |

Diagnosis:
* The planner wins where the screen must be read: text_quest 0.25 -> 1.0, typing_words 0.12 -> 1.0,
  menu_gauntlet 0 -> 0.15, math_entry 0.04 -> 0.08.
* It loses fast games: click_targets 1.0 -> 0.54, dim_stars 0.53 -> 0.16, garden_wait 0.53 -> 0.05. While it
  drove, the fast layer skipped 60% of turns, and after each plan the agent waited for a 3 s timeout
  before asking again (38 plans per 2-minute game everywhere).
* Fix (next run): one request always in flight, and per game the agent alternates 12 s blocks of
  planner-driven and fast-driven play, then keeps whichever raises the score the model reads faster.

## Run 3: continuous planner requests + score-rate arbitration (`logs/kaggle_suite_eval_v6/`, `logs/kaggle_suite_eval_b1/`)

42 games (6 new edge games), 2 minutes, 1 seed. Planner: 3,580 replies (was ~38 per game), 91 unusable,
0.72 s generation per reply (865 input tokens, 39 output tokens on average).

| split | fast only (kernel B) | fast + planner, score-rate arbitration |
|---|---|---|
| train (16) | 0.145 | 0.189 |
| held-out (8) | 0.197 | 0.193 |
| edge (18) | 0.257 | 0.232 |
| all 42 | 0.203 | 0.208 |

* Kernel B's own planner run used the earlier code (one plan per ~15 s): 0.149, discarded.
* Single-seed noise is large: the fast layer alone scored mine_flags 0.825 and 0.500, garden_wait 0.525 and
  0.300 in two runs of the same code.
* Arbitration by trial blocks costs points: in click_targets a planner block lets ten targets escape, the life
  ends, and the best single life is what counts (0.30 vs 1.0). Replaced by the model's own judgement of the
  game's pace (fast: reflexes, slow: reading/choosing/typing, menu): majority of its last 5 replies picks who drives.
