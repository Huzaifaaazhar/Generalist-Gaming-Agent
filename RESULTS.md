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
