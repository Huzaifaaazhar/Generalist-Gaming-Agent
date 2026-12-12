"""Build kaggle/submission/gga-submission.ipynb: the competition notebook.

Cells: setup (Chromium, Playwright, start the VLM planner server in the background), agent import,
optional short local play (skipped in the competition rerun), and the inference server.
The agent code comes from the private dataset huzaifaazhar05/gga-agent-code (scripts/push_code_dataset.sh).
"""
import json
import sys
from pathlib import Path

FAST = "--fast" in sys.argv   # fast layer only: no model, no GPU (kaggle/submission_fast/)

cells = []
md = lambda s: cells.append({"cell_type": "markdown", "metadata": {}, "source": s})
code = lambda s: cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s})

md("# Generalist Gaming Agent\n\nA fast controller that never blocks (`agent/agent.py`) plus a vision-language planner "
   "(`agent/vlm_server.py`) running in the background on the GPU. Nothing is keyed on a game's id or title.")
code('''import os, subprocess, sys, time, urllib.request
from pathlib import Path

root = Path('/kaggle/input')
harness = next(root.rglob('gga/protocol.py')).parents[1]
kit = next(root.rglob('kit/wheels')).parent
codedir = next(root.rglob('agent/vlm_server.py')).parents[1]
FAST = __FAST__
model = None if FAST else (os.environ.get('GGA_VLM_MODEL') or str(next(p.parent for p in root.rglob('config.json')
                                                   if (p.parent / 'preprocessor_config.json').exists())))
print('harness', harness, '| code', codedir, '| model', model)

subprocess.run(f'cp -r {kit}/browsers /tmp && chmod -R +x /tmp/browsers && dpkg -i {kit}/debs/*.deb > /dev/null 2>&1',
               shell=True)
subprocess.run(f'pip install -q --no-index --find-links {kit}/wheels playwright', shell=True, check=True)
subprocess.Popen(['Xvfb', ':99', '-screen', '0', '1920x1080x24'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.environ.update(GGA_ROOT=str(harness), GGA_SEED='0', DISPLAY=':99', PLAYWRIGHT_BROWSERS_PATH='/tmp/browsers',
                  GGA_VLM_URL='' if FAST else 'http://127.0.0.1:8765')
sys.path.insert(0, str(harness))
sys.path.insert(0, str(codedir / 'agent'))
t0 = time.time()

# warm the page cache in parallel, then start the planner server (it loads the model on the GPU)
if not FAST:
  subprocess.run(f"find {model} -name '*.safetensors' | xargs -P 16 -I{{}} cat {{}} > /dev/null", shell=True)
  server = subprocess.Popen([sys.executable, str(codedir / 'agent/vlm_server.py'), '--port', '8765', '--model', model],
                            stdout=open('/kaggle/working/vlm_server.log', 'w'), stderr=subprocess.STDOUT)
  while time.time() - t0 < 600:
      try:
          print(urllib.request.urlopen('http://127.0.0.1:8765/health', timeout=2).read().decode()); break
      except Exception:
          if server.poll() is not None:
              print('planner server exited; the agent plays without it'); break
          time.sleep(2)
print('setup', round(time.time() - t0), 's')''')
code('''from agent import Agent   # the class the inference server loads (from __main__)''')
md("## Quick local check (skipped in the competition run)")
code('''if not os.getenv('KAGGLE_IS_COMPETITION_RERUN'):
    from collections import Counter
    from gga.game import Game
    game = Game('off_line')
    game.initialize({'minutes': 0.5})
    tools, agent, srcs, refused = game.tools(), Agent(), Counter(), 0
    while not game.is_terminal():
        obs = game.get_observation()
        action = agent.step(obs, tools)
        srcs[(action.meta or {}).get('src', 'skip')] += 1
        result = game.handle_tool(action.tool, action.params)
        refused += 0 if result.get('ok') or game.is_terminal() else 1
    game.stop()
    print('actions by source', dict(srcs), 'refused', refused)''')
md("## Submit")
code('''from kaggle_evaluation.gga.gga_inference_server import GGAInferenceServer

Path('/kaggle/working/agent.py').write_text('from __main__ import Agent\\n')
GGAInferenceServer().run()''')

cells = [dict(c, source=c["source"].replace("__FAST__", str(FAST))) for c in cells]
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
out = (Path(__file__).parent.parent / "submission_fast" if FAST else Path(__file__).parent) / "gga-submission.ipynb"
out.write_text(json.dumps(nb, indent=1))
print("wrote", out)
