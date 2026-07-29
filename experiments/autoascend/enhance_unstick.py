"""ENHANCE-SCREEN FREEZE FIX (2026-07-24 QA pass). The #2 frozen-turn hang the QA harness peeled off after
wear_loop_fix. Action-sequence logging on the still-hung seeds (fd5, seed 2) caught it dead to rights: at a frozen
game-turn the agent emits `ENHANCE, SPACE, SPACE` forever with no other action. Stock fight2 (agent.py:1135)
calls character.parse_enhance_view() on every entry; parse_enhance_view (character.py:356) runs

    while self.upgradable_skills:
        ... step(ENHANCE, type_letter()) ; step(ENHANCE) ; _parse_enhance_view()
        assert (old_skill_level != self.skill_levels).any()

with select_skill_to_upgrade() always returning the FIRST skill. Two ways this never terminates:
  1. the enhance doesn't clear that skill from upgradable_skills (the parse keeps re-offering a letter for it),
     so it enhances the same skill forever;
  2. the enhance doesn't change skill_levels -> the assert fires -> AgentPanic -> recovery re-enters fight2 ->
     parse_enhance_view -> same loop (a panic-loop the Cyclic-Panic backstop misses because step_count advances).
Either way the game-turn FREEZES until the docker timeout. death_log had no hang detection so these were silently
dropped (survivorship bias). STOCK AutoAscend freeze (parse_enhance_view runs unconditionally at the top of
fight2), not lever-induced. popup_unstick's consecutive-SPACE guard could not catch it -- the ENHANCE between the
SPACE pairs reset the counter every cycle.

THE FIX (bound the loop, never panic on the enhance screen): reimplement parse_enhance_view with (a) a hard cap on
the number of upgrades per call (no character has 16 pending skill upgrades at one turn), (b) `break` instead of
`assert` when an enhance doesn't change skill_levels (non-convergence -> stop, don't panic-loop), (c) a bounded
type_letter that ESCs out if the target letter never appears, and (d) an ESC on early exit so a left-open
"Pick a skill to advance:" menu is closed cleanly. Skill enhancement is a nicety; a stuck enhance screen must
never freeze the game. Verify with qa_smoke. [[lore-qa-harness-and-hangs]]
"""
from autoascend.character import Character
from nle.nethack import actions as A


def apply(max_upgrades=16, max_type_pages=8):
    if getattr(Character, "_lore_enhance_unstick", False):
        return ["enhance_unstick (already applied)"]

    def parse_enhance_view(self):
        # SAME-TURN SPAM GUARD (2026-07-29): fight2 (agent.py:1135) calls parse_enhance_view on every entry.
        # When fight2 is caught in a preempt thrash -- fight2 <-> eat_corpses ping-ponging on an
        # unreachable/fleeing monster, with OR without polymorph -- it re-enters every few steps and the
        # step(ENHANCE) + SPACE-paging of the "Current skills:" popup freezes the game-turn. That is the 38/99
        # frozen-loop (ENHANCE=38, SPACE=99) the pinned-seed QA baseline exposed (seeds 4,7). poly_wait_priority
        # only covers the polymorph trigger. Here we bound it at the source: the enhance screen never changes
        # within a single game-turn, so if we already opened it this turn, skip -- which lets fight2 fall through
        # to its actual fight logic and advance the turn instead of paging the popup forever.
        try:
            t = int(self.agent.blstats.time)
        except Exception:
            t = None
        if t is not None:
            if t == getattr(self, "_lore_enh_turn", None):
                self._lore_enh_n = getattr(self, "_lore_enh_n", 0) + 1
            else:
                self._lore_enh_turn = t
                self._lore_enh_n = 0
            if self._lore_enh_n >= 1:   # already opened the enhance screen once this game-turn -> skip re-opens
                _bump("enhance_same_turn_skip")
                return
        with self.agent.atom_operation():
            self.agent.step(A.Command.ENHANCE)
            self._parse_enhance_view()
            count = 0
            broke_early = False
            while self.upgradable_skills:
                if count >= max_upgrades:
                    broke_early = True
                    _bump("enhance_unstick_cap")
                    break
                count += 1
                to_upgrade = self.select_skill_to_upgrade()
                old_skill_level = self.skill_levels.copy()
                letter = self.upgradable_skills[to_upgrade]

                def type_letter(letter=letter):
                    pages = 0
                    while f'{letter} - ' not in '\n'.join(self.agent.single_popup):
                        pages += 1
                        if pages > max_type_pages:   # the letter never showed -> bail out of the menu
                            yield A.Command.ESC
                            return
                        yield A.TextCharacters.SPACE
                    yield letter

                self.agent.step(A.Command.ENHANCE, type_letter())
                self.agent.step(A.Command.ENHANCE)
                self._parse_enhance_view()
                if not (old_skill_level != self.skill_levels).any():
                    # the enhance did not take -> stop instead of assert -> panic -> re-enter -> spin forever.
                    broke_early = True
                    _bump("enhance_unstick_noconv")
                    break
            if broke_early:
                # close any still-open "Pick a skill to advance:" menu so the next command isn't misread.
                self.agent.step(A.Command.ESC)

    Character.parse_enhance_view = parse_enhance_view
    Character._lore_enhance_unstick = True
    return ["enhance_unstick (bounded parse_enhance_view: cap=%d upgrades, no-panic on non-convergence -- kills the "
            "ENHANCE/SPACE frozen-turn hang)" % max_upgrades]


def _bump(name):
    try:
        import lore_patches as _lp
        _lp._bump(name)
    except Exception:
        pass
