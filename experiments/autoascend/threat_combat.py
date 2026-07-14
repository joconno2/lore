"""LORE standalone: THREAT-AWARE crit-HP response -- the real combat-wall crack.

Diagnosis (aa-combat-wall): combat = 71% of early deaths, mostly to TRIVIAL monsters
(grid bug/kitten/bat). At crit HP the char FLAILS through look/travel/menu commands instead
of fight/flee (action-traced). Both prior levers get half wrong: combat_emergency (always
force-fight) helps vs weak but dies vs tough (70->86%); survival_emergency (always
pray/Elbereth) is a no-op vs weak.

Fix: at crit HP + adjacent hostile, be THREAT-AWARE --
  - all adjacent hostiles WEAK/killable  -> fight2 (attack; one hit kills the grid bug)
  - any adjacent hostile TOUGH/faster    -> disengage (Elbereth if can, else pray-if-safe)
Two conditional preempts on global_strategy (reusing AA's own fight2 for the kill). Apply LAST.
"""
from autoascend import global_logic as _gl
from autoascend import utils
from autoascend.strategy import Strategy
try:
    from autoascend.combat.monster_utils import is_dangerous_monster, is_monster_faster, WEAK_MONSTERS
except Exception:
    is_dangerous_monster = lambda m: False
    is_monster_faster = lambda a, m: False
    WEAK_MONSTERS = ()


def apply(crit_frac=0.4, crit_abs=12, pray_limit=800):
    if getattr(_gl.GlobalLogic, "_lore_threatcombat", False):
        return ["threat_combat (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def _adj_hostiles(agent):
        try:
            py, px = int(agent.blstats.y), int(agent.blstats.x)
            return [m for m in agent.get_visible_monsters() if utils.adjacent((py, px), (m[1], m[2]))]
        except Exception:
            return []

    def _crit(agent):
        try:
            bl = agent.blstats
            return bl.hitpoints < max(crit_abs, crit_frac * bl.max_hitpoints)
        except Exception:
            return False

    def _is_tough(agent, m):
        try:
            return is_dangerous_monster(m) or is_monster_faster(agent, m) or (m[3].mname not in WEAK_MONSTERS)
        except Exception:
            return True  # unknown -> treat as tough (disengage is safer)

    @Strategy.wrap
    def disengage(agent):
        # tough adjacent hostile at crit HP: Elbereth (free) then pray as last resort.
        adj = _adj_hostiles(agent) if _crit(agent) else []
        tough = adj and any(_is_tough(agent, m) for m in adj)
        on_elbereth = False
        try:
            on_elbereth = agent.inventory.engraving_below_me.lower() == "elbereth"
        except Exception:
            pass
        if not tough or on_elbereth:
            yield False
        yield True
        # Elbereth ONLY. NO pray here: is_safe_to_pray checks only the timeout, not the god's
        # mood, so praying under threat can backfire into a "prayer" death (A/B: 3 such deaths).
        # Elbereth can never kill you; a bad prayer can. Reserve prayer for AA's own food/HP logic.
        try:
            if agent.can_engrave():
                agent.engrave("Elbereth")
        except Exception:
            pass

    def _crit_all_weak(agent):
        adj = _adj_hostiles(agent) if _crit(agent) else []
        return bool(adj) and not any(_is_tough(agent, m) for m in adj)

    def patched_gs(self):
        agent = self.agent
        kill = agent.fight2().condition(lambda: _crit_all_weak(agent))
        flee = disengage(agent)
        # disengage (tough) has priority over kill (weak); both above normal strategy.
        return _orig_gs(self).preempt(agent, [flee, kill])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_threatcombat = True
    return ["threat_combat (crit HP: kill-if-weak / disengage-if-tough)"]
