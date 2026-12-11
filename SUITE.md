# Practice suite

48 small browser games that plug into the competition harness (`scripts/make_suite_root.py`) and score
themselves through `globalThis.__ggaGroundTruthRead`, so `eval.py` gives real normalized scores locally
and on Kaggle. Nothing in the agent may key on these ids: they exist to measure general behaviour.

* `suite_train` (16): common mechanics, used while developing.
* `suite_holdout` (8): rule twists, checked only to confirm a change generalizes.
* `suite_edge` (24): assumptions broken on purpose: no canvas, modal pop-ups, do-nothing scoring,
  lower-is-better, portrait viewport, text reading, flashed information, hidden content, mirrored pointer,
  low contrast with decoys, first-person 3D, a board game against an AI, rules that change mid-game,
  double-click only, a Spanish-only menu, random key prompts, a Shift chord, wheel-only steering,
  mid-game pause notices, drag-to-aim, a tiny canvas in a big page, a score shown only as a bar.

Run: `python eval.py --agent agent/agent.py --suite suite_edge --minutes 2`

| id | split | viewport | tests | reference |
|---|---|---|---|---|
| lane_dodger | suite_train | 1280x720 | lane-change dodging, Enter/click start | 300 |
| click_targets | suite_train | 1600x1000 | precise clicks on shrinking targets | 80 |
| jump_runner | suite_train | 1600x900 | jump timing | 150 |
| memory_pairs | suite_train | 1000x750 | remembering card positions | 16 |
| slide_puzzle | suite_train | 800x800 | multi-step planning | 30 |
| typing_words | suite_train | 1600x900 | typing words shown on screen | 120 |
| drag_sort | suite_train | 1600x1000 | drag and drop | 60 |
| scroll_finder | suite_train | 1000x750 | mouse-wheel scrolling | 10 |
| rhythm_tap | suite_train | 1280x800 | timed taps | 200 |
| coin_clicker | suite_train | 1600x1000 | incremental clicking | 2000 |
| snake_wasd | suite_train | 900x900 | WASD steering | 30 |
| charge_launch | suite_train | 1600x800 | hold-to-charge mouse | 20 |
| maze_steps | suite_train | 900x900 | grid navigation | 5 |
| simon_colors | suite_train | 900x900 | repeat a shown sequence | 10 |
| paddle_mouse | suite_train | 1000x750 | mouse tracking | 60 |
| menu_gauntlet | suite_train | 1600x1000 | multi-step menus before play | 40 |
| mirror_walk | suite_holdout | 900x900 | controls silently mirrored | 15 |
| gravity_flip | suite_holdout | 1600x900 | one key flips gravity | 100 |
| math_entry | suite_holdout | 1280x800 | read a sum, type the answer | 25 |
| mine_flags | suite_holdout | 900x1000 | right-click flagging | 80 |
| garden_wait | suite_holdout | 1600x1000 | reward only after waiting | 40 |
| turret_defense | suite_holdout | 1600x1000 | place and upgrade with clicks | 300 |
| combo_keys | suite_holdout | 1600x1000 | Shift chords, keys not named | 60 |
| mystery_clicks | suite_holdout | 1600x1000 | vague brief, hidden rule | 60 |
| dom_bakery | suite_edge | 1280x800 | no canvas: HTML buttons, layout grows | 3000 |
| consent_wall | suite_edge | 1600x1000 | modal dialog with decoy buttons before play | 60 |
| hold_steady | suite_edge | 1280x800 | long holds (up to 8 s), stop before a line | 500 |
| stillness | suite_edge | 1600x1000 | any input loses points: do nothing after start | 250 |
| portrait_catch | suite_edge | 400x860 | tall narrow viewport, hold-and-drag | 50 |
| text_quest | suite_edge | 1280x820 | read text, pick 1/2/3 (order shuffled) | 80 |
| lap_timer | suite_edge | 1400x520 | lower is better (lap time), brake in zones | 10.5 (min) |
| vault_code | suite_edge | 1200x750 | read a code flashed for 3 s, type it | 60 |
| tutorial_gate | suite_edge | 1600x960 | tutorial pages, then a quiz about it | 60 |
| below_fold | suite_edge | 1280x800 | game hidden below an article in a scrolling panel | 50 |
| hover_harvest | suite_edge | 1600x933 | no clicks, pointer drawn mirrored | 70 |
| dim_stars | suite_edge | 1600x900 | faint targets, bright decoys cost points | 80 |
| raycast_maze | suite_edge | 1280x800 | first-person 3D maze, turn and walk | 30 |
| four_in_row | suite_edge | 1200x933 | turn-based board game against an AI | 40 |
| rule_shift | suite_edge | 1600x1018 | rule shown on screen changes every 15 s | 60 |
| double_tap | suite_edge | 1500x960 | only double-clicks count (not stated) | 60 |
| foreign_menu | suite_edge | 1500x960 | menus only in Spanish, play via JUGAR then difficulty | 60 |
| key_prompt | suite_edge | 1200x746 | press the random key shown (letters, digits, arrows, Tab) | 60 |
| shift_dash | suite_edge | 1600x1000 | modifier chord: only Shift+Right is fast enough to pass the gate | 20 |
| wheel_lanes | suite_edge | 1600x1000 | the mouse wheel is the only steering control | 60 |
| popup_break | suite_edge | 1600x1000 | mid-game pause notices; only the letter named in the notice resumes play | 50 |
| sling_aim | suite_edge | 1600x1000 | drag backwards from the stone to aim and fling (direction and length matter) | 10 |
| tiny_window | suite_edge | 1600x1000 | a small native-size canvas in the page corner; the rest is empty page | 80 |
| bar_score | suite_edge | 1600x1000 | no number on screen: progress shows only as a filling bar | 60 |

Harness facts the suite had to respect (found while building it):
* The harness hides page overflow, so a game is never reached by scrolling the page itself; content can
  still scroll inside a panel (below_fold).
* Minimize metrics need a Reader with aggregation "min" and must report nothing until a result exists,
  or a placeholder value would win the minimum (lap_timer).
