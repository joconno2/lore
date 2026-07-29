"""CYCLIC-PANIC CRASH FIX (2026-07-29 deep QA pass). The reproducible sweep surfaced this once games ran deeper:
seed 21 (dl13, turn 13753) CRASHED with `RuntimeError: Cyclic Panic: ['Monster on a next tile when moving:
(12,36)']`. At hp76 with a killer bee adjacent and stinging, the char navigates (go_to) toward a far tile whose
path's next step is the bee's tile. Agent.move() (agent.py:860) raises AgentPanic('Monster on a next tile when
moving: ...') when the destination tile holds a monster; the navigator repaths, hits the same blocked tile, and
panics again -- forever, until AA's cyclic-panic guard (agent.py:1546) raises RuntimeError and the game crashes.

antistuck misses it: antistuck keys on a FROZEN game-turn, but the bee stings every turn so time slowly advances,
resetting antistuck's counter -- while the step-count-based cyclic guard still trips. The stock move() comment at
agent.py:861 even flags this: "consider handling it in different way, since this situation is sometimes expected".

THE FIX (veteran move): when move() panics because a monster blocks the path's next tile, and that monster is
HOSTILE and adjacent, ATTACK it instead of repathing -- kill the blocker so the path clears. Only for hostiles
(peaceful/pets keep the stock panic so AA can swap). This ends the cyclic panic at the source and is the correct
play: you don't walk around a bee stinging you, you kill it. Verify with the pinned QA sweep.
[[lore-qa-harness-and-hangs]] [[aa-crash-fixes]]
"""
import re
import nle.nethack as nh
from autoascend.agent import Agent
from autoascend.exceptions import AgentPanic
from autoascend.glyph import G, MON
from autoascend import utils

_PAT = re.compile(r'Monster on a next tile when moving: \((\d+),\s*(\d+)\)')
# NEVER bump-attack these: floating eye (gaze paralysis), cockatrice/chickatrice (petrification).
# Meleeing them to "clear the path" is how the char dies -- re-raise the panic so AA routes around instead.
_NO_MELEE = ('floating eye', 'cockatrice', 'chickatrice')


def _is_no_melee(glyph):
    try:
        if not nh.glyph_is_monster(int(glyph)):
            return False
        name = (MON.permonst(int(glyph)).mname or "").lower()
        return any(p in name for p in _NO_MELEE)
    except Exception:
        return False


def apply():
    if getattr(Agent, "_lore_move_attack_blocker", False):
        return ["move_attack_blocker (already applied)"]

    _orig = Agent.move

    def move(self, y, x=None):
        try:
            return _orig(self, y, x)
        except AgentPanic as e:
            m = _PAT.search(str(e))
            if not m:
                raise
            ey, ex = int(m.group(1)), int(m.group(2))
            try:
                mt = self.monster_tracker
                hostile = bool(mt.monster_mask[ey, ex]) and not bool(mt.peaceful_monster_mask[ey, ex])
                adj = utils.adjacent((int(self.blstats.y), int(self.blstats.x)), (ey, ex))
                is_mon = self.glyphs[ey, ex] in G.MONS or self.glyphs[ey, ex] in G.INVISIBLE_MON
            except Exception:
                raise e
            if hostile and adj and is_mon and not _is_no_melee(self.glyphs[ey, ex]):
                try:
                    import lore_patches as _lp
                    _lp._bump("move_attack_blocker")
                except Exception:
                    pass
                self.melee_attack(ey, ex)   # kill the blocker instead of cyclic-panicking around it
                return True
            raise

    Agent.move = move
    Agent._lore_move_attack_blocker = True
    return ["move_attack_blocker (attack a hostile blocking the path's next tile -> kills the cyclic-panic crash)"]
