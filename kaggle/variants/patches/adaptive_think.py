"""Adaptive coach thinking, ported from dosjannazirbayev's v34 agent (via flexonafft and alexchilton's
0.410 notebook, Apache 2.0) into kaliden's cycle-memory agent. Applied after score_stagnation.

Routine coach calls think for 1,300 tokens instead of 2,000, so their replies come back sooner:
- a follow-up move in a turn-based game (turn mode, at least one earlier reply, no run just ended), or
- a running coach-written controller when nothing calls for a rethink.
A full 2,000 tokens is kept when the run just ended or the screen changed completely, the score is
stagnant, the screen has been frozen for 3+ steps, the inputs are looping, the controller reported a
problem, an input was refused, or this is the game's first coach call. Fast calls also ask the coach
to keep its reasoning short. Each entry is (old, new); old must occur exactly once."""

PATCHES = [
    ("COACH_THINK = 2000", "COACH_THINK_FAST = 1300   # routine coach calls (v34 adaptive thinking)\nCOACH_THINK = 2000"),
    ("            return self._converse(convo, system, images, text, prefill, max_new)\n",
     "            return self._converse(convo, system, images, text, prefill, max_new, think_budget=budget)\n"),
    ("    def _converse(self, convo, system, images, text, prefill, max_new):",
     "    def _converse(self, convo, system, images, text, prefill, max_new, think_budget=None):"),
    ("'max_tokens': COACH_THINK + int(max_new),",
     "'max_tokens': (int(think_budget) if think_budget is not None else COACH_THINK) + int(max_new),"),
    ("        bb = self.big_before\n        if bb is not None and (self.plan_t is None or bb[2] > self.plan_t):",
     "        bb = self.big_before\n"
     "        _bb_due = bb is not None and (self.plan_t is None or bb[2] > self.plan_t)\n"
     "        if bb is not None and (self.plan_t is None or bb[2] > self.plan_t):"),
    ("        return (SYSTEM_PLAN, [im for _, im in imgs], '\\n'.join(text), 'SCREEN:', T('PLAN_MAX_TOKENS'), 'plan',\n"
     "                None, self.convo)",
     "        _turns_now = bool(self.turn_hold and not (self.ctl is not None and self.ctl.on))\n"
     "        _stagnant = (not _turns_now and self.flat_score_turns >= SCORE_STAGNANT_TURNS\n"
     "                     and self.last_score_val is not None and el - self.last_score_up_t >= SCORE_STAGNANT_S\n"
     "                     and not coach_reads_menu(self.notes))\n"
     "        _has_turns = bool(self.convo.turns)\n"
     "        _deep = (not _has_turns or _bb_due or _stagnant or self.frozen >= 3 or self._looping()\n"
     "                 or bool(self.ctl_note) or bool(refused))\n"
     "        _fast = ((_turns_now and _has_turns and not _bb_due)\n"
     "                 or (not _deep and self.ctl is not None and self.ctl.on))\n"
     "        if _fast:\n"
     "            text.append('Keep reasoning concise and decisive so you answer quickly.')\n"
     "        COACH_STATS['fast'] = COACH_STATS.get('fast', 0) + int(_fast)\n"
     "        return (SYSTEM_PLAN, [im for _, im in imgs], '\\n'.join(text), 'SCREEN:', T('PLAN_MAX_TOKENS'), 'plan',\n"
     "                COACH_THINK_FAST if _fast else COACH_THINK, self.convo)"),
]
