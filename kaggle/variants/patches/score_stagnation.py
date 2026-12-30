"""Score-stagnation warning, ported from dosjannazirbayev's v34 agent (via flexonafft and alexchilton's
0.410 notebook, Apache 2.0) into kaliden's cycle-memory agent.

The coach reports a SCORE line in every reply. This tracks the numeric score per game; in a live game
(not turn mode, not on a menu), once the score has not risen for 3 coach replies and 45 s, the next coach
prompt carries a warning to diagnose why and change strategy. The prompt also shows the best score so far.
Each entry is (old, new); old must occur exactly once."""

PARSER = r'''
SCORE_STAGNANT_S = 45.0      # live game: no score rise for this long...
SCORE_STAGNANT_TURNS = 3     # ...and over this many coach replies -> warn the coach to change strategy
_SCORE_KW_RE = re.compile(
    r'(?:score|points?|pts|dollars?|money|cash|gold|wave|solved|sum\s+of\s+levels|'
    r'total\s+levels?|holes?\s+completed|cards?\s+on\s+foundations?|highscore|best)\s*[:=≈~]?\s*\$?\s*'
    r'(-?\d[\d,]*(?:\.\d+)?)\s*([KMB])?(?![a-zA-Z])', re.I)
_SCORE_DOLLAR_RE = re.compile(r'\$\s*(-?\d[\d,]*(?:\.\d+)?)\s*([KMB])?(?![a-zA-Z])', re.I)
_SCORE_LEAD_RE = re.compile(r'^[~≈]?\s*(-?\d[\d,]*(?:\.\d+)?)\s*([KMB])?(?:\s*(?:$|\(|,|solved|cards?|holes?|pts|points?|kills?|waves?|laps?))', re.I)
_SCORE_NOISE_RE = re.compile(
    r'\b(?:P\d+/\d+|(?:hole|stage|floor|level|lives?|hp|enemies|tacadas|strokes?)\s*[:=]?\s*\d+(?:\s*(?:of|/)\s*\d+)?)\b', re.I)


def _parse_score_num(text):
    """The main number in a coach SCORE line (ignores "Hole 1 of 10", "P6/6", "Floor: 300"), or None."""
    if not text:
        return None
    s = str(text).strip()
    if not s or s.startswith('?') or re.match(r'(?i)^(none|unknown|n/?a|-)$', s):
        return None
    def _val(m):
        try:
            v = float(m.group(1).replace(',', ''))
        except ValueError:
            return None
        return v * {'k': 1e3, 'm': 1e6, 'b': 1e9}.get((m.group(2) or '').lower(), 1.0)
    for rx in (_SCORE_KW_RE, _SCORE_DOLLAR_RE):
        m = rx.search(s)
        if m:
            return _val(m)
    m = _SCORE_LEAD_RE.match(_SCORE_NOISE_RE.sub('', s).strip(' ,;:-'))
    return _val(m) if m else None

JOURNAL_N = '''

PATCHES = [
    ("JOURNAL_N = ", PARSER.lstrip("\n")),
    ("        self.scores = deque(maxlen=6)\n",
     "        self.scores = deque(maxlen=6)\n"
     "        self.best_score, self.best_score_str = None, ''\n"
     "        self.last_score_val, self.last_score_up_t, self.flat_score_turns = None, 0.0, 0\n"),
    ("            text.append('Score readings so far: ' + ', '.join(f'{t:.0f}s: {s}' for t, s in self.scores))\n",
     "            text.append('Score readings so far: ' + ', '.join(f'{t:.0f}s: {s}' for t, s in self.scores)\n"
     "                        + (f' (best so far: {self.best_score_str})' if self.best_score_str else ''))\n"
     "        _turns_now = bool(self.turn_hold and not (self.ctl is not None and self.ctl.on))\n"
     "        if (not _turns_now and self.flat_score_turns >= SCORE_STAGNANT_TURNS\n"
     "                and self.last_score_val is not None and el - self.last_score_up_t >= SCORE_STAGNANT_S\n"
     "                and not coach_reads_menu(self.notes)):\n"
     "            text.append(f'WARNING: SCORE STAGNANT for {el - self.last_score_up_t:.0f}s (stuck at '\n"
     "                        f'{self.scores[-1][1] if self.scores else \"?\"}, best {self.best_score_str or \"?\"}). '\n"
     "                        'Your current plan or controller is not raising the score. Diagnose why (a button or '\n"
     "                        'upgrade you have not used? the wrong target? a stuck loop? the wrong mechanic?) and '\n"
     "                        'change strategy now.')\n"),
    ("            self.scores.append((el, sc[:24]))\n",
     "            self.scores.append((el, sc[:24]))\n"
     "            val = _parse_score_num(sc)\n"
     "            if val is not None:\n"
     "                if self.best_score is None or val > self.best_score:\n"
     "                    self.best_score, self.best_score_str = val, sc[:24]\n"
     "                if self.last_score_val is not None and val == self.last_score_val:\n"
     "                    self.flat_score_turns += 1\n"
     "                else:                         # rose, or fell (a new run): restart the clock\n"
     "                    self.last_score_up_t, self.flat_score_turns = el, 0\n"
     "                self.last_score_val = val\n"),
]
