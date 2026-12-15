"""Build our variant of goodpjw2008's "GGA | Digit-Key Fix + LB Noise Study" (B14, Apache 2.0; based on
lightningv08's, lopure's and ozertuu's public notebooks) with the four sample-game solvers removed.

Usage: python3 build.py SOURCE.ipynb  -> writes gga-qwen-general-b.ipynb next to this file."""
import json, sys
from pathlib import Path

src = json.load(open(sys.argv[1]))
cells = src["cells"]
assert len(cells) == 34, len(cells)

def md(s): return {"cell_type": "markdown", "metadata": {}, "source": s}

header = md("""# GGA general agent B: Qwen3.8-Flash-Next actor + coach + repaired controllers, no game-specific code

Every game, the four practice games included, is played by one general agent. Nothing reads a game's id, title or genre.

**Source.** goodpjw2008's public notebook [GGA | Digit-Key Fix + LB Noise Study](https://www.kaggle.com/code/goodpjw2008/gga-digit-key-fix-lb-noise-study-lb-0-388)
(Apache 2.0), itself built on lightningv08's, lopure's and ozertuu's notebooks; all credits are kept in the cells below.
Our changes:
1. Removed the scripted solvers for the four practice games and their dispatcher; a small router gives every game a fresh general agent.
2. The prompt no longer includes the game's title or genre.
3. The commit run starts the model and plays one short check game through the general agent.

**Model.** Qwen3.8-Flash-Next W4A16 (Qwen Community License 1.0) with its MTP drafter, served by SGLang (Pennyroyal v2.5.3).""")

router = '''StartStepAgent = Agent


class Agent:
    """Every game -> a fresh start step + MODEL_AGENT. No game-specific solvers."""
    def __init__(self):
        self.player_agent = StartStepAgent()
        self.last_elapsed = float('inf')
        self.steps = 0

    def step(self, obs, tools):
        new_game = self.steps > 0 and (obs.elapsed_s < self.last_elapsed
                                       or (obs.elapsed_s == self.last_elapsed and not obs.last_action))
        if new_game:
            self.player_agent = StartStepAgent()
            if hasattr(self.player_agent, 'reset_game'):
                self.player_agent.reset_game()
        self.last_elapsed = obs.elapsed_s
        self.steps += 1
        try:
            return self.player_agent.step(obs, tools)
        except Exception as e:   # one bad step must not end the game
            print(f'agent step failed: {e!r}', flush=True)
            return Action('skip', {})

    last_action = property(lambda self: getattr(self.player_agent, 'previous', None))
    thought_s = property(lambda self: getattr(self.player_agent, 'step_s', 0.0))
'''

out = [header]
for i, c in enumerate(cells):
    if i in (0, 1, 30) or 20 <= i <= 28:
        continue
    c = dict(c, outputs=[], execution_count=None) if c["cell_type"] == "code" else dict(c)
    s = "".join(c["source"])
    if i == 4:
        assert "FULL_COMMIT = False" in s
        s = s.replace("FULL_COMMIT = False", "FULL_COMMIT = True", 1)
    if i == 8:
        old = "for key in ('title', 'genre'):"
        assert s.count(old) == 1
        s = s.replace(old, "for key in ():   # title and genre are not used (practice games only)")
    if i == 29:
        s = router
    c["source"] = s
    out.append(c)

nb = dict(src, cells=out)
dst = Path(__file__).with_name("gga-qwen-general-b.ipynb")
dst.write_text(json.dumps(nb, indent=1))
print("wrote", dst, len(out), "cells")
