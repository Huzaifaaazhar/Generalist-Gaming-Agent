"""Build one of five general-agent variants from a public Apache-2.0 GGA notebook.

Every source notebook shares the same layout (nihilisticneuralnet's QwenFN stack, ozertuu's V21 agent
and later forks): a solvers/dispatch.py that sends the four sample games to scripted solvers by game_id or
by the start of their description, and a Qwen3.8-Flash-Next agent for every other game. For each source
we make the same changes, so the five submissions differ only in the source's general agent:

1. game_of() always returns None, so every game, sample or hidden, goes to the general agent.
   The four scripted solver files are left out.
2. The prompt does not include the game's title or genre.
3. The commit run starts the model and plays one minute of one game through the same Agent
   class as a check (skipped in the competition run).

Usage: python3 build.py VARIANT   (variants in VARIANTS below; source notebooks pulled with
`kaggle kernels pull <ref> -p SRC_DIR/<slug> -m`)."""
import json, re, sys
from pathlib import Path

SRC_DIR = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/claude-0/s/347717467664/scratchpad/pub3")
VARIANTS = {
    "turn-timing": ("dennis6886/gga-agent-qwen-actor-and-background-coach",
                    "ozertuu V21 actor and background coach, turn reply wait 0.82 s plus 2.55 s allowance"),
    "looks": ("goodpjw2008/gga-many-versions-no-clear-gain-lb-0-414",
              "coach-labelled object boxes tracked on the live screen, reflection notes, lab worker"),
    "code-repair": ("lightningv08/0-401-qwen3-8-flash-next-fixes-its-code-mid-game",
                    "learned movement rules and a coach that repairs its own controller code mid-game"),
    "cycle-memory": ("kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next",
                     "visual cycle memory and two-target velocity tracking for aiming"),
    "privtop": ("piloli/gga-privtop1-actor-coach-credited",
                "actor with no added wait (ACT_SECONDS=0), append-only learned notes, brief-driven mode hints"),
    "cm-plus": ("kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next",
                "visual cycle memory and two-target velocity tracking, plus three general patches from "
                "piloli's notebook: no added actor wait, no replay of a program that just did nothing, and "
                "learned notes that accumulate instead of being overwritten"),
    "cm-plus2": ("kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next",
                 "kaliden's latest cycle memory (per-game tactic memory, corrected movement tracking, play from the "
                 "control instructions while the model loads) plus the three cm-plus patches", "pub4"),
    "cm-plus3": ("kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next",
                 "cm-plus2 plus the score-stagnation warning from dosjannazirbayev's v34 agent (via alexchilton's "
                 "0.410 notebook): in a live game, a score flat for 3 coach replies and 45 s makes the coach "
                 "diagnose why and change strategy", "pub4"),
    "cm-plus4": ("kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next",
                 "cm-plus3 plus adaptive coach thinking from the same v34 agent: routine coach calls (a follow-up "
                 "turn-based move, or a running controller with nothing new) think for 1,300 tokens instead of "
                 "2,000", "pub4"),
    "cm-plus5": ("kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next",
                 "cm-plus4 plus failure notes from the same v34 agent: after a run ends the coach writes REFLECT "
                 "(cause and one change for the retry); the last 3 per game go back to the coach and the actor",
                 "pub4"),
    "cm-full": ("kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next",
                "the older cycle-memory version (pulled 2026-12-23; the base of cycle-memory 0.200/0.183 and cm-plus "
                "0.202/0.169) with every cm-plus5 patch: the three cm-plus fixes, score stagnation, adaptive coach "
                "thinking and REFLECT failure notes"),
    "cm-full-s": ("kalidenaiarys/gga-visual-cycle-memory-qwen3-8-flash-next",
                  "cm-full for every new game, and Tong Hui Kang's public scripted solvers (GGA Public Solver, "
                  "Apache 2.0) for the 4 released games"),
}

# Extra patches per variant: (old, new) replaced exactly once in the joined code.
PATCHES = {
    "cm-plus": [
        ("timing = dict(ACT_SECONDS=0.25,", "timing = dict(ACT_SECONDS=0.0,"),
        ("""            good = self._last_good()
            if good:""", """            good = self._last_good()
            if good and (refused or fmt_program(good) in self.noop.get(skey, ())):
                good = None
            if good:"""),
        ("""        notes = [f'{k}: {fields[k][:JOURNAL_NOTE_MAX]}'""", """        # Learned notes accumulate: new LEARNED clauses are appended to the previous ones (piloli).
        prev_learned = (self.journal[-1][1].get('LEARNED', '') or '') if self.journal else ''
        new_learned = (fields.get('LEARNED') or '').strip()
        if new_learned:
            merged = prev_learned.strip()
            for clause in re.split(r'[.;]\\s*', new_learned):
                clause = clause.strip()
                if clause and clause.lower() not in merged.lower():
                    merged = (merged.rstrip('. ') + '. ' + clause).strip('. ') if merged else clause
            fields['LEARNED'] = merged[:JOURNAL_FIELD_MAX]
        notes = [f'{k}: {fields[k][:JOURNAL_NOTE_MAX]}'"""),
    ],
}
PATCHES["cm-plus2"] = PATCHES["cm-plus"]
sys.path.insert(0, str(Path(__file__).parent / "patches"))
import score_stagnation  # noqa: E402
PATCHES["cm-plus3"] = PATCHES["cm-plus"] + score_stagnation.PATCHES
import adaptive_think  # noqa: E402
PATCHES["cm-plus4"] = PATCHES["cm-plus3"] + adaptive_think.PATCHES
import reflection  # noqa: E402
PATCHES["cm-plus5"] = PATCHES["cm-plus4"] + reflection.PATCHES
# The older cycle-memory parses fewer reply fields, so REFLECT joins that shorter list.
KEEP_SOLVERS = {"cm-full-s"}   # variants that play the 4 released games with their public scripted solvers
PATCHES["cm-full"] = [
    (r"(SCREEN|SCORE|LEARNED|PLAN|MODE|ACT)\*{0,2}\s*:", r"(SCREEN|SCORE|LEARNED|REFLECT|PLAN|MODE|ACT)\*{0,2}\s*:")
    if old == "(SCREEN|SCORE|LEARNED|PLAN|MODE|ACT|METRIC|RESULT|TACTIC)" else (old, new)
    for old, new in PATCHES["cm-plus5"]]
PATCHES["cm-full-s"] = PATCHES["cm-full"]
SOLVER_FILE = re.compile(r"%%writefile /kaggle/working/solvers/(asteroid_capitalist|blarglike|cavebots|off_line)\.py")

SMOKE = '''
# Commit run only: one minute of one game through the same Agent class, to check the general path.
if not RERUN:
    from collections import Counter
    from gga.game import Game
    _game = Game('off_line'); _game.initialize({'minutes': 1.0})
    _tools, _agent, _kinds = _game.tools(), Agent(), Counter()
    while not _game.is_terminal():
        _obs = _game.get_observation()
        _act = _agent.step(_obs, _tools)
        _kinds[_act.tool] += 1
        _game.handle_tool(_act.tool, _act.params)
    _game.stop()
    print('smoke route', type(_agent.solver).__module__, type(_agent.solver).__name__, 'actions', dict(_kinds), flush=True)
'''


def main(variant):
    ref, what, *sub = VARIANTS[variant]
    slug = ref.split("/")[1]
    base = SRC_DIR.parent / sub[0] if sub else SRC_DIR   # a later pull of the source, e.g. scratchpad/pub4
    src = json.load(open(next((base / slug).glob("*.ipynb"))))
    meta = json.load(open(base / slug / "kernel-metadata.json"))
    cells = src["cells"]
    out = [{"cell_type": "markdown", "metadata": {}, "source": f"""# GGA general agent, variant "{variant}"

One general agent plays every game, including the four public practice games; nothing reads a game's id,
title or genre. **Source:** [{ref}](https://www.kaggle.com/code/{ref}) (Apache 2.0), which credits its own
sources in the cells below. Its general agent: {what}.

**Our changes:** (1) the router sends every game to the general agent and the four scripted practice-game
solvers are left out; (2) the prompt leaves out the title and genre; (3) the commit run plays one minute of
one game as a check.

**Model:** Qwen3.8-Flash-Next W4A16 (Qwen Community License 1.0) with its MTP drafter, served by SGLang
(Pennyroyal v2.5.3)."""}]
    done = {"router": 0, "title": 0, "commit": 0, "smoke": 0, "dropped": 0}
    for c in cells:
        if c["cell_type"] != "code":
            continue
        s = "".join(c["source"])
        first = s.split("\n", 1)[0]
        if SOLVER_FILE.match(first):
            done["dropped"] += 1
            if variant not in KEEP_SOLVERS:
                continue
        if first.startswith("%%writefile /kaggle/working/solvers/dispatch.py"):
            old = '    game_id = obs.info.get("game_id")'
            assert s.count(old) == 1, variant
            if variant not in KEEP_SOLVERS:
                s = s.replace(old, "    return None  # every game goes to the general agent (no game-specific solvers)\n" + old)
            done["router"] += 1
        if "for key in ('title', 'genre'):" in s:
            s = s.replace("for key in ('title', 'genre'):", "for key in ():   # title and genre are not used")
            done["title"] += 1
        s, n = re.subn(r"^FULL_COMMIT\s*=\s*False", "FULL_COMMIT = True", s, flags=re.M)
        done["commit"] += n or len(re.findall(r"^FULL_COMMIT\s*=\s*True", s, flags=re.M))
        marker = "Path('/kaggle/working/agent.py').write_text"
        if marker in s and "GGAInferenceServer().run()" in s:
            s = s.replace(marker, SMOKE.strip() + "\n" + marker, 1)
            done["smoke"] += 1
        for old, new in PATCHES.get(variant, []):
            if old in s:
                assert s.count(old) == 1, (variant, old[:40])
                s = s.replace(old, new)
                done["patches"] = done.get("patches", 0) + 1
        out.append(dict(c, source=s, outputs=[], execution_count=None))
    assert done["router"] == 1 and done["title"] >= 1 and done["commit"] >= 1 and done["smoke"] == 1 \
        and done["dropped"] == 4 and done.get("patches", 0) == len(PATCHES.get(variant, [])), (variant, done)
    body = json.dumps(dict(src, cells=out), indent=1)
    if variant not in KEEP_SOLVERS:
        assert not re.search(r'"(asteroid_capitalist|blarglike|cavebots)"\s*:', body), variant
    d = Path(__file__).parent / variant
    d.mkdir(exist_ok=True)
    name = f"gga-var-{variant}"
    (d / f"{name}.ipynb").write_text(body)
    keep = ("dataset_sources", "kernel_sources", "model_sources", "competition_sources", "machine_shape")
    (d / "kernel-metadata.json").write_text(json.dumps(dict(
        id=f"huzaifaazhar05/{name}", title=name, code_file=f"{name}.ipynb", language="python",
        kernel_type="notebook", is_private=True, enable_gpu=True, enable_tpu=False, enable_internet=False,
        **{k: meta.get(k, []) for k in keep}), indent=1))
    print(variant, done, len(out), "cells")


if __name__ == "__main__":
    for v in (VARIANTS if sys.argv[1] == "all" else [sys.argv[1]]):
        main(v)
