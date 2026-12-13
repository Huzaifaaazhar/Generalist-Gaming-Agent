"""Every brief in the suite root, steering on and off: the agent must never hit an internal error.

    .venv/bin/python tests/test_agent_briefs.py
"""
import importlib, io, json, os, random, sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "suite_root"))
sys.path.insert(0, str(REPO / "agent"))
from PIL import Image  # noqa: E402


def frame(rng, w, h):
    im = Image.new("RGB", (w, h), tuple(rng.randrange(256) for _ in range(3)))
    for _ in range(6):
        x, y = rng.randrange(w - 40), rng.randrange(h - 40)
        im.paste(tuple(rng.randrange(256) for _ in range(3)), (x, y, x + rng.randrange(8, 40), y + rng.randrange(8, 40)))
    b = io.BytesIO(); im.save(b, "JPEG"); return b.getvalue()


def main():
    games = json.loads((REPO / "suite_root" / "games.json").read_text())["games"]
    bad = 0
    for steer in ("0", "1"):
        os.environ["GGA_STEER"] = steer
        os.environ.pop("GGA_VLM_URL", None)
        import agent as A
        A = importlib.reload(A)
        for gid, row in games.items():
            rng, ag = random.Random(gid), A.Agent()
            w, h = 640, 400
            for i in range(60):
                obs = SimpleNamespace(image=frame(rng, w, h), elapsed_s=i * 0.2, last_action={"tool": "skip"} if i else {},
                                      info={"width": w, "height": h, "description": row.get("description", ""),
                                            "controls": row.get("controls", "")})
                a = ag.step(obs, [])
                if (a.meta or {}).get("error"):
                    print(f"steer={steer} {gid} step {i}: {a.meta['error']}"); bad += 1; break
    print("errors:", bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
