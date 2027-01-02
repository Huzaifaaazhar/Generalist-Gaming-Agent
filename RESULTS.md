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

## Run 4: driver chosen by the model's pace judgement (`logs/kaggle_suite_eval_v7/`, `logs/kaggle_suite_eval_b2/`)

Same 42 games plus the 4 sample games, 2 minutes, 1 seed. Planner: 3,226 replies, 37 unusable.

| split | fast only (kernel B) | fast + planner, pace judgement |
|---|---|---|
| train (16) | 0.145 | 0.169 |
| held-out (8) | 0.197 | 0.087 |
| edge (18) | 0.257 | 0.145 |
| all 42 | 0.203 | 0.143 |

* The fast-only run reproduced run 3 exactly, game by game (`python eval.py --compare` on the two JSONs: diff
  +0.000 on all 42). With the same salt the fast layer is deterministic on Kaggle, so differences between
  fast-only and planner runs are the planner's, not noise in the fast layer.
* The model calls almost every game "slow": it drove 31 of 46 games, at about 0.6 actions per second.
  Losses: double_tap 1.0 -> 0, dim_stars 0.86 -> 0.14, four_in_row 0.5 -> 0, mine_flags 0.5 -> 0.04.
  Wins stay where reading matters: text_quest 0.25 -> 1.0, typing_words 0.12 -> 0.58, lane_dodger 0.38 -> 0.75.
* Replaced (next run) by a measured rule: the fast layer starts every game. A game whose screen moves by
  itself (mean change per idle decision >= 0.5) stays with it, unless the brief asks for typed text. A game
  that waits for the player gets 15 s blocks of each driver; the faster score gain drives, ties go to the
  fast layer. Local check with the mock planner (1 min, CPU): click_targets 0.58, dim_stars 0.87, lane_dodger
  1.4-2.0 stayed fast-only; four_in_row 0.21, mine_flags 0.06, text_quest 0.0 got planner blocks.

## Run 5: measured driver choice, two runs (`logs/kaggle_suite_eval_v8/`, `logs/kaggle_suite_eval_b3/`)

Both kernels ran the same planner code (same salt), compared with the fast-only run 4 (0.203).

| | fast only | planner run A | planner run B |
|---|---|---|---|
| all 42 | 0.203 | 0.214 | 0.204 |
| games better than fast only | | 18 | 15 |

* Consistent planner wins (both runs): text_quest 0.25 -> 0.875, typing_words 0.12 -> 0.58 / 1.0,
  memory_pairs 0 -> 0.19, scroll_finder 0 -> 0.2 / 0.1, paddle_mouse 0.18 -> 0.58 / 0.32.
* The losses are mostly not the planner's: foreign_menu 1.0 -> 0.43 / 0.22, four_in_row 0.5 -> 0.25 and
  dim_stars 0.86 -> 0.78 with zero planner actions. The fast layer is deterministic only under identical
  conditions; with a planner running, timing differs and it plays a different game. Its spread across
  conditions is as large as the planner effect, so one seed cannot decide.
* Next: fast only with 3 seeds and the planner with 2 seeds (`SE_SEEDS`), to compare means against the
  fast layer's own spread.

## Run 6: multi-seed check (`logs/kaggle_suite_eval_v9/`, `logs/kaggle_suite_eval_b4/`)

Fast only, 3 seeds: 0.203, 0.203, 0.203, identical on every game. Planner, 2 seeds: 0.191, 0.214 (mean 0.203).

* The seeds did nothing: the practice games seeded their RNG from a constant and ignored the harness's page
  seed (`globalThis.__ggaSeed`, from `GGA_SEED`). Every "seed" replayed the same game, and the fast layer
  is deterministic, so the fast-only runs had no spread to measure. Fixed in `suite/assets/suite/_lib/suite.js`
  (`S.seed`): the page seed is mixed in. Check: the same random agent on mine_flags shows different screens
  from step 20 for salts eval0 and eval1 (`evals/*_seedcheck`).
* Planner vs fast at equal means (0.203 vs 0.203). Consistent planner wins: text_quest 0.25 -> 0.88 / 1.0,
  typing_words 0.12 -> 1.0 / 0.57, memory_pairs 0 -> 0.19 / 0.19. Consistent losses: lap_timer 0.24 -> 0 / 0,
  double_tap 1.0 -> 0.72 / 0.73, foreign_menu 1.0 -> 0.43 / 0.32. In foreign_menu the planner made only 9
  moves, all on the start menu (plans labelled "menu" run in any mode); the game then went another way.
* Next: the same comparison on seeded games (planner 2 seeds, fast 3 seeds).

## Run 7: seeded games, multi-seed (`logs/kaggle_suite_eval_v10/`, `logs/kaggle_suite_eval_b5/`)

Games now differ per seed. 42 games, 2 minutes.

| | seed 0 | seed 1 | seed 2 | mean | train | held-out | edge |
|---|---|---|---|---|---|---|---|
| fast only | 0.194 | 0.212 | 0.190 | 0.199 | 0.140 | 0.237 | 0.234 |
| fast + planner (measured driver choice) | 0.221 | 0.218 | | 0.220 | 0.186 | 0.266 | 0.230 |

* Both planner seeds score above every fast-only seed; paired by seed the planner is better on 17 and 20
  games, worse on 13 and 10. The planner stays.
* Consistent gains: typing_words +0.74, text_quest +0.48, four_in_row +0.21, paddle_mouse +0.20,
  consent_wall +0.15, mirror_walk +0.12.
* Consistent losses, two general causes found in the step logs:
  * Plans labelled "menu" ran even in fast mode and cleared the opener: 4-11 such moves per game sent working
    fast play elsewhere (foreign_menu 1.0 -> 0.85 / 0.18, double_tap 1.0 -> 0.73, click_targets 0.72 -> 0.35).
    Now in fast mode a plan only runs on a screen frozen for 2 s, after the opener is done.
  * lap_timer (lower is better): the model reads the rising clock as a rising score, so the planner won the
    comparison while never finishing a lap (0 vs 0.24). A brief that says lower/fewer is better (or a best/lap
    time) now keeps the fast layer driving.

## Run 8: plans in fast mode only on frozen screens, lower-is-better gate (`logs/kaggle_suite_eval_v11/`)

Seeded games, 2 seeds, compared with run 7 (same seeds).

| | seed 0 | seed 1 | mean | train | held-out | edge |
|---|---|---|---|---|---|---|
| fast only (run 7) | 0.194 | 0.212 | 0.199 (3 seeds) | 0.140 | 0.237 | 0.234 |
| planner, run 7 | 0.221 | 0.218 | 0.220 | 0.186 | 0.266 | 0.230 |
| planner, run 8 | 0.219 | 0.206 | 0.212 | 0.166 | 0.232 | 0.245 |

* The two fixes worked where aimed: foreign_menu 0.52 -> 1.0 (both seeds), lap_timer 0 -> 0.23,
  double_tap 0.73 -> 0.83, click_targets 0.34 -> 0.54.
* They cost the games where the menu plans had helped: four_in_row 0.38 -> 0, consent_wall 0.37 -> 0.26.
  typing_words fell to 0.12 on seed 1 (the comparison picked the fast layer there).
* Overall run 7 and run 8 are within each other's seed spread; both beat the fast layer alone.
* Locked: run 8's code. The 4 real sample games are all real-time, and run 8 is the version that leaves
  working fast play alone. Sample games, read score (model's reading, best per episode), seeds 0 / 1:
  asteroid_capitalist 120 / 10, blarglike 601 / 2, cavebots 79.8 / none, off_line 96.2 / 114.2.

## Submission notebook dry run with the locked agent (`kaggle/submission`, version 2, `logs/kaggle_submission_dry2/`)

RTX Pro 6000, no internet, code from dataset `huzaifaazhar05/gga-agent-code` (the run 8 code), Qwen3-VL 8B.
Setup 20 s; planner server healthy; the local check played Off Line through the Game API (actions by source:
opener 13, macro 26, skip 106, vlm 4; refused 0; the model read the score up to 33, ~1 s per reply);
`GGAInferenceServer` loaded `Agent` and wrote the placeholder `submission.parquet`. No competition submission made.

## Run 9: fast-layer fixes and score credit (`logs/kaggle_suite_eval_b6/`, `logs/kaggle_suite_eval_v12/`)

Fast layer only, 3 seeds, 42-game suite, same seeds as run 7. Fixes: held clicks kept held, letter keys
read from "W to walk" / "A/D", the opener can cut a running program on a frozen screen, score credit
(planner only, inactive here).

| | mean | train | held-out | edge |
|---|---|---|---|---|
| fast only, run 7 (`b5`) | 0.199 | 0.140 | 0.237 | 0.234 |
| fast only, run 9 (`b6`) | 0.197 | 0.140 | 0.235 | 0.231 |

* No net change. charge_launch fired for the first time (0 -> 0.033), paddle_mouse 0.18 -> 0.30,
  mirror_walk 0.044 -> 0.067; hold_steady 0.25 -> 0.17, lane_dodger 0.44 -> 0.37, coin_clicker 0.15 -> 0.12.
* Many practice games give the same screen for every seed, and any code change reshuffles the fast
  layer's random choices, so single-game moves of this size are mostly noise; only the mean is evidence.

Planner (fast layer + Qwen3-VL 8B, score credit active), 2 seeds, same seeds as runs 7 and 8:

| | seed 0 | seed 1 | mean | train | held-out | edge |
|---|---|---|---|---|---|---|
| planner, run 8 (submitted) | 0.219 | 0.206 | 0.212 | 0.166 | 0.232 | 0.245 |
| planner, run 9 | 0.224 | 0.223 | 0.224 | 0.189 | 0.236 | 0.248 |

* Both seeds up; the best planner result so far, but only 0.004 above run 7 (0.220), so a small gain.
* Up: lane_dodger 0.38 -> 0.65, click_targets 0.54 -> 0.79, four_in_row 0 -> 0.13, text_quest 0.69 -> 0.81,
  charge_launch 0 -> 0.075. Down: paddle_mouse 0.49 -> 0.19, dim_stars 0.86 -> 0.69, lap_timer 0.23 -> 0.13.
* Sample games, read score, seeds 0 / 1: asteroid_capitalist 110 / 50, blarglike 2 / 8, cavebots 68.8 / 74.6,
  off_line 114.2 / 117.0 (run 8: 120 / 10, 601 / 2, 79.8 / none, 96.2 / 114.2). Readings, not scores.

## Run 10: 48-game suite, fast layer only (`logs/kaggle_suite_eval_b7/`)

Newest fast layer (Shift+arrow holds, inner search down to 2% regions, drags from objects), 3 seeds.

| | all 48 | shared 42 | shared 42 without foreign_menu | train | held-out | edge (24) |
|---|---|---|---|---|---|---|
| fast, run 9 (`b6`) | – | 0.197 | 0.177 | 0.140 | 0.235 | 0.231 (18) |
| fast, run 10 (`b7`) | 0.174 | 0.182 | 0.186 | 0.160 | 0.238 | 0.161 |

* New edge games: wheel_lanes 0.37, shift_dash 0.15, tiny_window 0.15, bar_score 0.03, popup_break 0.01,
  sling_aim 0. coin_clicker 0.12 -> 0.38, memory_pairs 0 -> 0.10.
* foreign_menu 1.0 -> 0.02 on all seeds: the move chooser locked onto double-clicks (263 of 599 replies).
  Cause: each move was credited the screen change of every decision step it lasted, so in a game that
  moves by itself a 2-step double-click out-scored a 1-step click. Fixed: the reward is now per step.
  Also: inner search of a mid-sized region (2-8% of the screen) only when it is rectangular.

## Run 11: per-step move reward (`logs/kaggle_suite_eval_b8/`)

Fast layer only, 48 games, 3 seeds (0.186 / 0.216 / 0.192).

| | all 48 | shared 42 | train | held-out | edge (24) |
|---|---|---|---|---|---|
| fast, run 9 (`b6`) | – | 0.197 | 0.140 | 0.235 | – |
| fast, run 10 (`b7`) | 0.174 | 0.182 | 0.160 | 0.238 | 0.161 |
| fast, run 11 (`b8`) | 0.198 | 0.211 | 0.189 | 0.247 | 0.187 |

* Best fast-layer result so far; on the shared 42 games it equals the submitted planner (0.212).
* foreign_menu back to 0.81, paddle_mouse 0.18 -> 0.50, lane_dodger 0.41 -> 0.63, jump_runner 0.22 -> 0.31.
  Down: coin_clicker 0.38 -> 0.17, lap_timer 0.25 -> 0.10, consent_wall 0.21 -> 0.15.

## Run 12: planner on the 48-game suite, before the per-step reward fix (`logs/kaggle_suite_eval_v13/`)

Same code as run 10 plus the model, 2 seeds (0.177 / 0.199). All 48: 0.188 (train 0.211, held-out 0.215,
edge 0.164). Shared 42 games: 0.196 against 0.224 in run 9. The same move-chooser lock-in as run 10:
foreign_menu 1.0 -> 0.03, click_targets 0.79 -> 0.39, four_in_row 0.13 -> 0. A planner run with the fix
is `kaggle/suite_eval` version 14.

## Run 13: planner with the per-step reward fix (`logs/kaggle_suite_eval_v14/`)

2 seeds (0.230 / 0.195). All 48: 0.212 (train 0.199, held-out 0.247, edge 0.210), against 0.198 for the
fast layer alone (run 11) and 0.188 for run 12. Shared 42 games: 0.224, the same as run 9.
The model helps on reading and typing games (text_quest 0.33 -> 0.75, typing_words 0.11 -> 0.40) and costs
some real-time games (garden_wait 0.30 -> 0.11, jump_runner 0.31 -> 0.17, click_targets 0.78 -> 0.65).
Given the competition score of 0.048, practice-suite gains of this size say little about the hidden games.

## Competition submission

2026-12-11 06:36 UTC, with the user's approval: notebook `huzaifaazhar05/gga-generalist-agent` version 2
(run 8 code), submission ref 59689315, status PENDING at submit time.

**Scored 2026-12-11 (seen at 12:39 UTC): public score 0.048**, rank about 2,102 of 2,363 teams.
Leaderboard on that day: best 0.588, top 20 all above 0.43, median 0.318, 10th percentile 0.042;
273 teams at or below 0.05, 25 at exactly 0. The public score averages 16 games, 4 of them the sample games,
which many teams solve with game-specific code (not allowed by our rule 1), so the median overstates general play.
Even so, 0.048 is far below what the practice suite (0.21) predicted: the practice games do not predict the
hidden games. No per-game breakdown is available.

## Diagnostic submission: fast layer only (`kaggle/submission_fast`, ref 59746020)

2026-12-12, fast layer with the per-step reward fix, no model: **public score 0.040** (the planner version scored
0.048). The model helps a little on the hidden games; neither version plays them well. Kaggle's scoring server
runs one agent instance over every game in sequence, with 10-minute episodes by default; a local test of one
instance over four games in a row gave the same scores as fresh instances, so sequencing is not the problem.

## Real-game benchmark: two sample games with our own readers (`logs/kaggle_sample_eval_*`)

The organizers' readers are withheld, so we wrote readers for Off Line (its score variable) and Asteroid
Capitalist (dollars from kills). Kaggle RTX Pro 6000, 10-minute episodes as in the competition, 2 seeds.

| agent | off_line (ref 781) | asteroid_capitalist (ref $5,760) |
|---|---|---|
| fast layer | 0.086 / 0.113 (raw 67 / 88) | 0.026 / 0.045 ($150 / $260) |
| fast + Qwen3-VL 8B | 0.069 / 0.068 | 0.028 / 0.026 |
| fast + Qwen3-VL 30B-A3B | 0.097 / 0.096 | 0.026 / 0.030 |

* In both real-time games the model drove under 2% of decisions; replies took about 2.3 s. Model size is not
  the bottleneck here: real-time control is.
* Aim-and-fire (shooter briefs: hold fire on moving objects while flying), local, 3-minute episodes, 2 seeds:
  asteroid_capitalist 0.090 / 0.120 ($520 / $690), about 4x the old fast layer in a third of the time.
* Colour-goal steering (find the player by key probes, steer by "collect blue" / "avoid orange"): the
  colour-region detector merges Off Line's car with the line it drives on, so the player is not found yet.

## Run 14: busy vs calm over all 50 games (local, 2 min, 1 seed)

| Style | Mean over 50 games |
| --- | --- |
| Busy (default) | 0.185 |
| Calm (skip 80% of macro turns) | 0.110 |

Calm won only on 6 games, all dodge/avoid games (off_line 0.06→0.12, lane_dodger 0.33→0.65, gravity_flip 0.20→0.60, paddle_mouse, tutorial_gate, scroll_finder); busy won on 17. The six-game sample that favoured calm was not representative. Busy stays the default; calm is only tried per game when the planner can read a score.

Kaggle run b9 (older code, steering on, fast only, 50 games): 0.190 (b8 was 0.198 on 48).

## Run 15: model version (v15) vs fast-only (b9) on Kaggle, 50 games

| Version | Mean, 50 games | off_line | asteroid_capitalist |
| --- | --- | --- | --- |
| Fast only, b9 (steering on) | 0.177 | 0.105 | 0.139 |
| Fast + 8B model, v15 | 0.193 | 0.040 | 0.132 |

The model version wins on 10 games and loses on 8 (by more than 0.05). It is ahead on the practice games but worse on Off Line and level on Asteroid Capitalist, so it is not clearly better on real games and was not submitted. (Means here are per game over the seeds both runs share; the logs' overall means are 0.194 and 0.190.)

## Competition submission 59791949: 0.044

Fast layer + aim-and-fire + chooser crash fix, no model (gga-fast-agent v2): **0.044**, up from 0.040 for the previous fast-only submission and below 0.048 for the model version. The change is small (+0.004 over the last fast-only submission). Which hidden games it came from is not visible.

## Public notebooks review and new base (2026-12-14)

Leaderboard on 2026-12-14: you were 2,392nd of 2,667 (0.048); leader 0.588, median 0.323; the host's starter scores 0.093 (121 teams share it).

What the public notebooks show:
- The public board averages 16 of 32 games, including the 4 practice games; the private board (final ranking) averages the other 16 and contains no practice game. So scripts for the practice games raise only the public board.
- All top public notebooks route the 4 practice games to hand-written pixel solvers, and every other game to a general agent: a start step that clicks through title screens, a Qwen3.8-Flash-Next (125B MoE, 6B active) actor served by SGLang with an MTP drafter that answers in about 0.4 s with a one-line command program (click/hold/tap/drag/type...), and a background "coach" with thinking on that keeps notes per game. The image is cropped to the game area and overlaid with a 0-999 grid.
- An independent re-run of the 0.429 notebook read 0.361; one board read moves by 0.04-0.06.

New submission: kaggle/qwen_general, ozertuu's "GGA Agent 0.429+" with the four practice-game solvers and the router removed and title/genre dropped from the prompt. Test run: model ready at 510 s, 130 inputs in a 1-minute Off Line check. Submitted as ref 59883389.

## Submission 59883389: 0.137

Qwen3.8-Flash-Next general agent without practice-game solvers: **0.137** (best before: 0.048). Rank 1,800 of 2,708 on the public board on 2026-12-15.

The same code with the four practice-game solvers read 0.36-0.43. Those solvers score near 1.0 on 4 of the 16 public-board games, worth up to about 0.25 of the public score, which accounts for most of the gap. The private board, which decides the ranking, has no practice games, so there the general agent is what counts for both.

## Variant B (submission 59906626)

Built by `kaggle/qwen_general_b/build.py` from goodpjw2008's "Digit-Key Fix + LB Noise Study" notebook (controller-repair agent), with the practice-game solvers and title/genre use removed. Commit test run on the RTX Pro 6000: model ready at 627 s (under the 15-minute limit), 1.5 minutes of asteroid_capitalist through the router with 327 decisions, 4 coach replies, no step failures or tracebacks. Submitted 2026-12-15 06:55 UTC; score pending. The repeat read of v1 (59903776) is also pending.

Scores (2026-12-15 13:58 UTC): v1 repeat read (59903776) **0.163**; variant B (59906626) **0.155**. v1 now has two reads, 0.137 and 0.163 (mean 0.150); B's single read is inside that spread, so the two can't be told apart yet. Best score 0.163, rank 1,730 of 2,754 (leader 0.588, median 0.324). A second read of B was submitted to separate them.

Second read of variant B (59922129): **0.168**. B reads 0.155 and 0.168 (mean 0.162) against v1's 0.137 and 0.163 (mean 0.150). B is slightly ahead, within the noise, and becomes the base for further work.

## Five variants from the top public notebooks (2026-12-23)

Built by `kaggle/variants/build.py`, one per public notebook (all Apache 2.0, all on the same Qwen3.8-Flash-Next stack). The same three changes go into each: every game is routed to the general agent and the four practice-game solvers are left out; the prompt has no title or genre; the commit run plays 1 minute of one game as a check. So the five differ only in the source's general agent:

| Variant | Source | Its general-agent change |
| --- | --- | --- |
| turn-timing | dennis6886/gga-agent-qwen-actor-and-background-coach | ozertuu V21 actor + coach, turn reply wait 0.82 s + 2.55 s |
| looks | goodpjw2008/gga-many-versions-no-clear-gain-lb-0-414 | coach-labelled object boxes tracked live, reflection notes |
| code-repair | lightningv08/0-401-qwen3-8-flash-next-fixes-its-code-mid-game | learned movement rules, coach repairs its controller mid-game |
| cycle-memory | kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next | visual cycle memory, two-target velocity tracking |
| privtop | piloli/gga-privtop1-actor-coach-credited | no added actor wait, append-only learned notes, brief-driven mode hints |

Commit test runs (RTX Pro 6000, 2026-12-23): all five loaded the model in 306–552 s (limit 900 s), then played 1 minute of off_line through the general agent (route `Agent`, i.e. start step + model; about 140 actions each) with no tracebacks or step failures.

| Variant | Model ready | Submission |
| --- | --- | --- |
| turn-timing | 552 s | 60347312, pending |
| looks | 341 s | not yet (daily limit) |
| code-repair | 460 s | not yet |
| cycle-memory | 311 s | not yet |
| privtop | 306 s | not yet |

Kaggle reported "0 submissions remaining today" after the first, and refused the other four (HTTP 400). On 2026-12-15 it allowed 5 a day, so the limit appears to have been lowered. The others go in one per day from the next reset (00:00 UTC).

2026-12-24: variant **looks** submitted at 00:07 UTC (60360787). From 00:10 UTC every Kaggle API call from this account, including listing submissions, returned 429 "rate limited"; still so at 01:58 and 05:59 UTC. Nothing in this container was calling the API in between. code-repair, cycle-memory and privtop are not yet submitted.

2026-12-25: listing submissions and the leaderboard still returns 429, but submitting works: variant **code-repair** submitted at 00:08 UTC (60415750). A second submission 5 minutes later was refused (400), consistent with a limit of 1 a day. cycle-memory and privtop remain.

2026-12-26: scores in. turn-timing **0.168**, looks **0.155**, code-repair **0.168**; cycle-memory submitted (60467453, pending), privtop tomorrow. Every solver-free read so far, five agents in all, lands on one of two values (0.155 or 0.168) apart from v1's 0.137 and 0.163, so the public games don't separate these general agents. Best remains 0.168, rank 2,355 of 3,635 (leader 0.588, median 0.332).

2026-12-27: cycle-memory scored **0.200**, the best solver-free read so far (others 0.155–0.168). privtop submitted (60524431, pending). One read is noisy, so cycle-memory needs a second read before it is taken as better.

2026-12-28: privtop scored **0.181**. Five-way result (one read each):

| Variant | Public score |
| --- | --- |
| cycle-memory | **0.200** |
| privtop | 0.181 |
| turn-timing | 0.168 |
| code-repair | 0.168 |
| looks | 0.155 |

Best 0.200, rank 2,329 of 3,800 (leader 0.588, median 0.333). A second read of cycle-memory was submitted (60584005) to check its lead.

Second read of cycle-memory (60584005): **0.183**. Its two reads are 0.200 and 0.183 (mean 0.192), against privtop 0.181 and turn-timing/code-repair 0.168 (one read each) and variant B's 0.155/0.168. cycle-memory is the best solver-free agent so far by a small margin and becomes the base for further work. Best score stays 0.200.

## Building on cycle-memory: cm-plus (2026-12-28)

`kaggle/variants/build.py cm-plus`: cycle-memory plus three general patches from piloli's notebook (the second-best variant): the actor adds no wait after a reply (ACT_SECONDS 0.25 → 0), a fallback program is not replayed when it has just done nothing on this screen, and the coach's LEARNED notes accumulate across replies instead of being replaced. piloli's A-B-A-B loop detector was left out because cycle-memory rewrote that function. The Kaggle test run finished (COMPLETE); its log could not be downloaded yet because the API was rate-limiting.

2026-12-29: cm-plus submitted (60635933). Its test run finished with status COMPLETE (an error in the smoke game or the server would have stopped it), but the log download was still rate-limited, so model-ready time and per-step errors are not yet checked.

2026-12-30: cm-plus scored **0.202**, the best so far (cycle-memory 0.200 and 0.183). Its test-run log: model ready at 365 s, smoke game played through the general agent (149 actions), no tracebacks or step failures. Rank 2,428 of 3,986 (leader 0.588, median 0.333). A second read of cm-plus was submitted (60689108).

## cm-plus2 (2026-12-30)

`kaggle/variants/build.py cm-plus2`: kaliden's latest cycle-memory notebook (pulled 2026-12-30; adds a per-game memory of which tactics worked, corrected movement tracking, and play from the control instructions while the model loads) with the same three cm-plus patches. Considered and left for later: the score-stagnation warning and adaptive coach thinking from alexchilton's 0.410 notebook, which depend on state that notebook adds in several places.

## cm-plus3: score-stagnation warning (2026-12-30)

`kaggle/variants/build.py cm-plus3` = cm-plus2 plus the score-stagnation warning from dosjannazirbayev's v34 agent, as read in alexchilton's 0.410 notebook (`kaggle/variants/patches/score_stagnation.py`). Per game it parses the coach's SCORE line to a number, keeps the best, and counts replies where it did not rise. In a live game (not turn mode, not on a menu), after 3 flat replies and 45 s the next coach prompt warns that the score is stuck and asks for a diagnosis and a change of strategy. The v34 notebook also gives such calls a larger thinking budget; cycle-memory has no adaptive budget, so that part is left out. Parser checked on sample SCORE lines ("1,250 pts" → 1250, "$3.4K" → 3400, "Hole 3 of 9, strokes 12" → none).

## cm-plus4: adaptive coach thinking (2026-12-30)

`kaggle/variants/build.py cm-plus4` = cm-plus3 plus adaptive coach thinking from the same v34 agent (`kaggle/variants/patches/adaptive_think.py`). Routine coach calls think for 1,300 tokens instead of 2,000 and are asked to keep their reasoning short: a follow-up move in turn mode (when no run just ended), or a running controller when nothing calls for a rethink. The full 2,000 stays for the first call of a game, a just-ended run or full-screen change, a stagnant score, a frozen screen (3+ steps), looping inputs, a controller problem, or a refused input. The count of fast calls is added to the coach statistics in the log.

## cm-plus5: failure notes (2026-12-30)

`kaggle/variants/build.py cm-plus5` = cm-plus4 plus REFLECT failure notes from the same v34 agent (`kaggle/variants/patches/reflection.py`). Cycle-memory only asked the coach to fold causes of lost lives into LEARNED; now, right after a run ends (a full-screen change, or a SCREEN line that reads like a game over, lost life or failed level), the coach is asked for a REFLECT line: what ended the run and the one change for the retry. Each game keeps its last 3 distinct lessons; the coach sees them on its first call, after a conversation trim and when a new one is added, and they appear in its journal; the fast actor sees them on every call. Earlier variants rebuild unchanged.

cm-plus2 test run (2026-12-30): model ready at 505 s, smoke game played through the general agent (165 actions), no tracebacks or step failures. Passed.

cm-plus3 test run (2026-12-30): model ready at 602 s, smoke game played through the general agent (165 actions), no tracebacks or step failures. Passed. (A one-minute smoke game is too short for the 45 s stagnation warning to show reliably, so this checks that the patched code runs, not that the warning fires.)

cm-plus4 test run (2026-12-30): **inconclusive.** The notebook finished with no tracebacks or step failures, but the model's 38 weight files loaded at 20–40 s each (earlier runs about 10 s each), so the model was still loading at the 810 s serving deadline ("serving at 810s, model=starting"). The smoke game was played by the fallback player that runs until the model is ready (57 actions, 0 coach calls), so the adaptive-thinking code did not run. Slow loading happens before any agent code, so it is the machine, not the patch; but in a competition rerun it would leave the first games without the model too. cm-plus5 contains the same patch, and its test run is the next check.

cm-plus5 test run (2026-12-30): **passed.** Model ready at 734 s (slower than the 365–602 s of earlier runs; the serving deadline is 810 s), smoke game played through the general agent (188 actions), 4 coach calls of which 3 took the adaptive fast path (the first call of a game always gets the full budget), no tracebacks or step failures. The REFLECT and stagnation paths need a run to end or a score to sit flat for 45 s, which a 1-minute smoke game does not reliably produce; they ran without errors here but were not seen to fire.

Second read of cm-plus (60689108): **0.169**. cm-plus reads 0.202 and 0.169 (mean 0.186) against cycle-memory's 0.200 and 0.183 (mean 0.192). The two are level within noise; the three cm-plus patches show no measurable gain on the public board. Best single read stays 0.202.

2026-12-31: cm-plus5 submitted (60741531). Next: cm-plus2 on 1 Jan as the baseline without the three ports.

2027-01-01: cm-plus5 scored **0.186**, inside the range of cycle-memory (0.200, 0.183) and cm-plus (0.202, 0.169); one read shows no gain from the three ports. cm-plus2 (same base, no ports) submitted (60791140) for comparison.

cm-plus2 (60791140) scored **0.140**, the lowest of the cycle-memory family. Same newer cycle-memory base, one read each: cm-plus5 (with the three ports) 0.186 against cm-plus2 (without) 0.140. The gap (0.046) is larger than the usual swing between reads of the same code (about 0.03), so the ports may help on the newer base, or the newer base may be weaker than the older one (cm-plus, 0.202/0.169) and the ports only recover it. Each needs a second read to tell.

## cm-full (2027-01-01)

Where the most-voted public notebooks stand in our solver-free tests: ozertuu 0.429 (0.137, 0.163), goodpjw2008 (0.155), dennis6886 (0.168), lightningv08 (0.168), piloli (0.181), kalidenaiarys cycle-memory (0.200, 0.183); dosjannazirbayev's v34 features (via flexonafft and alexchilton) in cm-plus5 0.186 against cm-plus2 0.140 on the newer cycle-memory. So the strongest untried combination is the **older** cycle-memory (the base of 0.200/0.183 and cm-plus 0.202/0.169) plus every cm-plus5 patch: `kaggle/variants/build.py cm-full`. One anchor differs (the older reply parser lists fewer fields), so REFLECT is added to that shorter list. All 22 patches apply; earlier variants rebuild unchanged.

cm-full test run v1 (2027-01-01): **inconclusive**, like cm-plus4: only 8 of 38 weight files had loaded after 11:45, so the model was not ready at the 811 s deadline and the smoke game was played without it (0 coach calls). Model load times across identical setups so far: 3:22, 5:33, 7:16, 9:24 for all 38 files, and twice not done by the deadline. All notebooks pre-read the weights the same way (8 threads), so this is the machine's input disk, the same for every variant; in a competition run a late model leaves the early games to the fallback player, which is likely part of the score noise. Rerun as kernel version 2.

cm-full test run v2 (2027-01-01): **passed.** Weights loaded in 2:34 (model ready at 316 s), smoke game played through the general agent (159 actions), 2 coach calls, one on the adaptive fast path, no tracebacks or step failures. Both coach calls used the fallback reply path (the thinking reply did not arrive in the required format and was re-asked), as some earlier runs also did; not specific to these patches.

2027-01-02: cm-full (kernel version 2) submitted.

## cm-full-s: solvers for the 4 released games (2027-01-02)

The user clarified the goal: excellent play on the released games as well as a general agent for new ones. Rule 1 of the original brief (never key behaviour on the sample games' game_id, title or genre) is lifted for this. `kaggle/variants/build.py cm-full-s` = cm-full for every other game, and Tong Hui Kang's public scripted solvers (Apache 2.0, as bundled in the top notebooks) for Asteroid Capitalist, Blarglike, Cavebots and Off Line, routed by game_id or by the start of the game's description. There are 4 released games (data/games.json). Expected effect: the public board's 16 games include these 4, and solvers alone score about 0.196 on it, so the public score should rise by roughly 0.15–0.2. The private board (the final ranking) contains none of them, so it is unaffected.

## Improving the released-game solvers (2027-01-02)

All 26 public notebooks we downloaded carry the same solver code (Tong Hui Kang's; three copies differ only in stripped comments), so there is no better public version to copy. To improve it we first need per-game numbers:
- `agents/solvers/` holds the solvers, `agents/solver_agent.py` runs them as a standalone agent.
- New score reader for Blarglike (floor × nutrients, from the game's `global.gmlplayer_floor` and `global.gmlplayer_nutrients`) in `suite/overlay/readers_init.py`. Cavebots is compiled WebAssembly, so its survival per battle is read from the solver's own log (battle start to the results screen, or the episode's end).
- `kaggle/solver_eval/`: 4 games × 2 runs × 10 minutes on the RTX machine (this container renders three of the games at 0.2–0.5x speed).

Local 1-minute check (readers work): Off Line 344 (reference 781), Asteroid Capitalist $710 (reference $5,760), Blarglike 24 (reference 902), Cavebots read from its log.

cm-full-s test run (2027-01-02): **passed.** Model ready at 404 s; the smoke game (Off Line) was routed to `solvers.off_line` (299 actions, mostly timed key programs), no tracebacks or step failures. Submits at the next daily reset.

Solver evaluation (Kaggle RTX machine, 2 runs × 10 min per game, our readers):

| Game | Raw, run 1 / run 2 | Reference | Normalized |
| --- | --- | --- | --- |
| Asteroid Capitalist | $7,470 / $7,540 | $5,760 | 1.000 / 1.000 |
| Blarglike | 8,932 / 8,932 | 902 | 1.000 / 1.000 |
| Cavebots | 599 s / 599 s survived | 600 s | 0.999 / 0.999 |
| Off Line | 1,552 / 771 | 781 | 1.000 / 0.987 |

Mean 0.998. The public solvers are at the cap on all 4 games in this measurement; the only shortfall is one Off Line run at 0.987. So there is essentially nothing to gain on these games (at most about 0.001 on the public board), and work on solvers stops here. Caveat: these are our readers, not the organizers' (withheld); they follow the published metric definitions and references. The identical Blarglike reading on both runs suggests the game's map sequence does not depend on our seed.
