"""Failure notes (REFLECT), ported from dosjannazirbayev's v34 agent (via flexonafft and alexchilton's
0.410 notebook, Apache 2.0) into kaliden's cycle-memory agent. Applied after adaptive_think.

Right after a run ends (the screen changed completely, or the coach's SCREEN line reads like a game over),
the coach prompt asks for a REFLECT line: the cause of the failure and the one change for the retry.
Each game keeps its last 3 distinct lessons. The coach sees them on its first call, after its
conversation is trimmed, and whenever a new one is added; the fast actor sees them on every call.
Each entry is (old, new); old must occur exactly once in the cell it is applied to."""

PATCHES = [
    ("JOURNAL_N = ",
     "REFLECT_KEEP = 3     # failure notes kept per game\n"
     "REFLECT_MAX = 220\n"
     "DEATH_RE = re.compile(r'game ?over|you (died|lose|lost)|try again|retry|continue\\?|restart|level failed|failed|'\n"
     "                      r'lost a life|life lost|crash|dead|killed|out of (lives|time)', re.I)\n"
     "JOURNAL_N = "),
    ("and what your last inputs did\nPLAN: the best concrete tactic",
     "and what your last inputs did\n"
     "REFLECT: only right after a game over, lost life, reset or failed level: 'cause: <what ended the run>; "
     "change: <the one concrete change for the retry>'; otherwise none\n"
     "PLAN: the best concrete tactic"),
    ("(SCREEN|SCORE|LEARNED|PLAN|MODE|ACT|METRIC|RESULT|TACTIC)",
     "(SCREEN|SCORE|LEARNED|REFLECT|PLAN|MODE|ACT|METRIC|RESULT|TACTIC)"),
    ("        self.scores = deque(maxlen=6)\n",
     "        self.scores = deque(maxlen=6)\n"
     "        self.reflections = deque(maxlen=REFLECT_KEEP)   # (elapsed, 'cause: ...; change: ...')\n"
     "        self._reflect_dirty = False\n"),
    ("        notes = [f'{k}: {fields[k][:JOURNAL_NOTE_MAX]}'",
     "        rf = fields.get('REFLECT', '').strip().strip('\"').strip(\"'\")\n"
     "        if rf and not re.match(r'(?i)^(none|n/?a|-|no\\b|nothing)', rf):\n"
     "            rf = rf[:REFLECT_MAX]\n"
     "            if all(rf != r for _, r in self.reflections):\n"
     "                self.reflections.append((el, rf))\n"
     "                self._reflect_dirty = True\n"
     "        else:\n"
     "            rf = ''\n"
     "        notes = [f'{k}: {fields[k][:JOURNAL_NOTE_MAX]}'"),
    ("        if kept:\n            self.journal.append((el, kept))",
     "        if rf:\n            kept['REFLECT'] = rf\n"
     "        if kept:\n            self.journal.append((el, kept))"),
    ("        self._convo_trim(info, el)\n        _turns_now = bool(",
     "        _scr = next((l for l in (self.notes or '').splitlines() if l.upper().startswith('SCREEN')), '')\n"
     "        if _bb_due or DEATH_RE.search(_scr):\n"
     "            text.append('If the run just ended (game over, lost life, reset or failed level), fill REFLECT: '\n"
     "                        'cause: <what ended the run>; change: <the one concrete change for the retry>.')\n"
     "        _trims0 = self.convo.trims\n"
     "        self._convo_trim(info, el)\n"
     "        if self.reflections and (not self.convo.turns or self.convo.trims > _trims0 or self._reflect_dirty):\n"
     "            text.append('LESSONS from your earlier failed tries in this game (keep applying the change):\\n'\n"
     "                        + '\\n'.join(f'- {r}' for _, r in self.reflections))\n"
     "            self._reflect_dirty = False\n"
     "        _turns_now = bool("),
    ("            text.append('NOTES from your coach:\\n' + self.notes)\n",
     "            text.append('NOTES from your coach:\\n' + self.notes)\n"
     "        if self.reflections:\n"
     "            text.append('LESSONS from earlier failed tries in this game (apply the change): '\n"
     "                        + ' | '.join(r for _, r in self.reflections))\n"),
    ("parts = [f'{k}: {f[k]}' for k in ('SCREEN', 'SCORE', 'LEARNED', 'PLAN', 'MODE', 'ACT') if f.get(k)]",
     "parts = [f'{k}: {f[k]}' for k in ('SCREEN', 'SCORE', 'LEARNED', 'REFLECT', 'PLAN', 'MODE', 'ACT') if f.get(k)]"),
]
