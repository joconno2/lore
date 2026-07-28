"""SUPERSEDED / NOT IN STACK (2026-07-24). This lever was built on a WRONG hypothesis: that the frozen-turn hang
was a runaway SPACE-paging popup, guarded by a consecutive-SPACE counter. Ground-truth action logging disproved
it -- the real freeze was a werejackal fight/eat strategy thrash (see poly_wait_priority) whose ENHANCE steps
reset a consecutive-SPACE counter every cycle, so this guard never fired. Kept as a documented dead-end; the
consecutive-SPACE->ESC substitution also carries a (small) risk of ESCing a legitimate long popup, so it is NOT
in qa_full_stack. Do not re-add without a frozen-TURN (not consecutive-SPACE) trigger.

Original (wrong) rationale below.

POPUP-PAGING FREEZE FIX (2026-07-24 QA pass). The #2 frozen-turn hang the QA harness peeled off after
wear_loop_fix. Call-stack captures on the still-hung seeds (freeze_diag, seeds 2/3) pinned it: stock fight2
(agent.py:1135) calls character.parse_enhance_view() on every entry; parse_enhance_view does step(ENHANCE),
which opens a popup. Agent.update() pages a popup by pressing SPACE (agent.py:410: `self.step(SPACE); return`)
while misc[2] (popup shown) stays set. When a popup will NOT dismiss on SPACE (a malformed/persistent enhance
menu, a selection menu awaiting a letter, etc.) this SPACE-paging recurses forever -- and because that branch
RETURNS at line 411 it never reaches the `_inactivity_counter < 200` guard at line 464, so nothing ever breaks
it. The game-turn freezes until the docker timeout. death_log had no hang detection -> these were silently
dropped (survivorship bias). This is a STOCK AutoAscend freeze (parse_enhance_view is called unconditionally at
the top of fight2), not lever-induced.

THE FIX (escalating unstick at the source): wrap Agent.step and count CONSECUTIVE SPACE-paging presses. Legit
multi-page popups need only a handful; a runaway is pathological. At esc_cap consecutive SPACEs, substitute ESC
(force-dismiss the stuck popup). If ESC also fails and we reach panic_cap, raise AgentPanic -- the stock recovery
path (handle_exception -> ESC ESC -> on_panic re-sync -> retry, with a Cyclic-Panic backstop) then unwinds the
atom_operation and re-syncs cleanly. Any non-paging action resets the counter, so normal play is untouched.
Verify with qa_smoke. [[lore-qa-harness-and-hangs]]
"""
from autoascend.agent import Agent
from autoascend.exceptions import AgentPanic
from nle.nethack import actions as A

_SPACE = A.TextCharacters.SPACE
_ESC = A.Command.ESC


def apply(esc_cap=40, panic_cap=64):
    if getattr(Agent, "_lore_popup_unstick", False):
        return ["popup_unstick (already applied)"]

    _orig_step = Agent.step

    def step(self, action, additional_action_iterator=None):
        is_space = (action is _SPACE or action == _SPACE)
        if is_space:
            n = getattr(self, "_lore_page_n", 0) + 1
            self._lore_page_n = n
            if n >= panic_cap:
                # SPACE and ESC both failed to clear the popup -> full re-sync via the stock panic path.
                self._lore_page_n = 0
                try:
                    import lore_patches as _lp
                    _lp._bump("popup_unstick_panic")
                except Exception:
                    pass
                raise AgentPanic('popup paging stuck (%d consecutive SPACE)' % n)
            if n >= esc_cap:
                # a popup that won't page on SPACE -> try to force-dismiss it with ESC instead.
                try:
                    import lore_patches as _lp
                    _lp._bump("popup_unstick_esc")
                except Exception:
                    pass
                return _orig_step(self, _ESC, additional_action_iterator)
        else:
            self._lore_page_n = 0
        return _orig_step(self, action, additional_action_iterator)

    Agent.step = step
    Agent._lore_popup_unstick = True
    return ["popup_unstick (SPACE-paging guard: SPACE x%d -> ESC, x%d -> AgentPanic re-sync)" % (esc_cap, panic_cap)]
