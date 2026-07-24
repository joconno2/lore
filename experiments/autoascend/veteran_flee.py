"""VETERAN ESCAPE (2026-07-23). The #1 death all session is the char pinned in a surround, dying in place --
it has NO "abandon ship". Retreat fails (a DL5 group keeps pace, adjacency never falls, [[lore-combat-attrition
-wall]]); Elbereth-rest parks it; prayer runs out. The one thing that ENDS a losing encounter is LEAVING THE
LEVEL via the stairs -- monsters don't follow through stairs. A veteran flees to the stairs when a fight is lost.
AA never does this.

Behavior: when the char is LOSING BADLY -- HP < flee_frac, >= min_adj hostiles adjacent (a real surround), and
prayer is NOT available (else the emergency stack heals) -- path to the NEAREST reachable stairs (down or up,
whichever is closer) and TAKE them. Movement is single-step and robustness-protected (agent.move routes through
the committed monster-on-tile attack fix, so pushing through the surround toward the stairs doesn't cyclic-panic
or pile up like go_to did). It commits until it either reaches+takes a stair (escaped) or HP recovers / the
surround breaks. A high-priority preempt (above fight2, below the pray/Elbereth emergency which is cheaper when
available). This is the survival capability that lets a fragile char live through the surrounds that currently
kill it -- and living longer is how it eventually levels. [[lore-veteran-pace-stack]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.glyph import G
from autoascend import utils


def apply(flee_frac=0.40, min_adj=2, pray_limit=300, max_steps=25):
    if getattr(_gl.GlobalLogic, "_lore_vet_flee", False):
        return ["veteran_flee (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def _adj_hostiles(agent):
        py, px = int(agent.blstats.y), int(agent.blstats.x)
        return sum(1 for m in agent.get_visible_monsters()
                   if max(abs(m[1] - py), abs(m[2] - px)) == 1)

    def _nearest_stair(agent):
        lvl = agent.current_level()
        dis = agent.bfs()
        best = None; bd = 1e9
        stairs = {}
        try:
            stairs.update(lvl.get_stairs(down=True)); stairs.update(lvl.get_stairs(up=True))
        except Exception:
            return None
        for (y, x) in stairs:
            d = dis[y, x]
            if d != -1 and d < bd:
                bd = d; best = (y, x)
        return best

    @Strategy.wrap
    def veteran_flee(agent):
        try:
            bl = agent.blstats
            if bl.hitpoints >= flee_frac * max(1, bl.max_hitpoints):
                yield False; return
            if agent.is_safe_to_pray(pray_limit):     # prayer available -> the emergency stack heals, cheaper
                yield False; return
            if _adj_hostiles(agent) < min_adj:        # not actually being surrounded
                yield False; return
            if _nearest_stair(agent) is None:         # no reachable stair to flee to
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
            _lp._bump("veteran_flee_fire")
        except Exception:
            pass
        try:
            for _ in range(max_steps):
                bl = agent.blstats
                if bl.hitpoints >= 0.7 * bl.max_hitpoints:      # recovered -> stop fleeing
                    break
                tgt = _nearest_stair(agent)
                if tgt is None:
                    break
                y0, x0 = int(bl.y), int(bl.x)
                if (y0, x0) == tgt:
                    # on the stair -> take it (down preferred by glyph)
                    glyph = agent.current_level().objects[y0, x0]
                    d = '>' if glyph in G.STAIR_DOWN else '<' if glyph in G.STAIR_UP else ''
                    if d:
                        agent.move(d)
                    break
                agent.move(tgt[0], tgt[1])                       # one robustness-protected step toward it
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [veteran_flee(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_vet_flee = True
    return ["veteran_flee (flee to stairs + change level when a fight is lost)"]
