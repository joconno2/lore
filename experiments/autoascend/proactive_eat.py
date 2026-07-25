"""FOOD ECONOMY fix (2026-07-24). early_game levels the char so it survives the DL5 combat wall -> it now
reaches Sokoban and dies DEEPER of STARVATION instead (the next wall). The char kills plenty (enough corpses
to feed itself) but corpses ROT in ~50 turns while it fights/explores the next thing -> "starves amid its own
kills" (safe_eat docstring). AA's eat only fires when already HUNGRY, by which time the fresh corpses are gone.

This banks food PROACTIVELY: when a fresh edible corpse is bfs-reachable within `dist` AND the char is not
already full (< SATIATED) and no hostile is adjacent (don't eat mid-melee), go eat it now -- before it rots.
Drives AA's own eat_corpses_from_ground generator (which handles editability/freshness/cannibalism). Low-
priority preempt (below combat/emergency/early_game), so it only fires in the lulls. Turning kills into stored
nutrition is what a veteran does; it makes the leveling affordable. [[aa-search-loop-starvation]]
[[lore-veteran-pace-stack]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.glyph import Hunger


def apply(dist=5):
    if getattr(_gl.GlobalLogic, "_lore_proactive_eat", False):
        return ["proactive_eat (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def proactive_eat(agent):
        try:
            bl = agent.blstats
            if int(bl.hunger_state) >= int(Hunger.SATIATED):
                yield False; return           # already full -> eating more chokes
            py, px = int(bl.y), int(bl.x)
            if any(max(abs(m[1] - py), abs(m[2] - px)) == 1 for m in agent.get_visible_monsters()):
                yield False; return           # hostile adjacent -> fight, don't eat
            lvl = agent.current_level()
            cte = getattr(lvl, "corpses_to_eat", None)
            if not cte:
                yield False; return
            dis = agent.bfs()
            # is there a reachable, editable corpse within dist?
            found = False
            for (y, x), mapping in list(cte.items()):
                if lvl.shop[y, x] or dis[y, x] == -1 or dis[y, x] > dist:
                    continue
                for mid, age in mapping.items():
                    if agent._is_corpse_editable(mid, age):
                        found = True; break
                if found:
                    break
            if not found:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
            _lp._bump("proactive_eat_fire")
        except Exception:
            pass
        try:
            gen = agent.eat_corpses_from_ground(only_below_me=False)
            if next(gen):
                try:
                    next(gen)
                except StopIteration:
                    pass
        except StopIteration:
            pass
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [proactive_eat(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_proactive_eat = True
    return ["proactive_eat (eat fresh kills before they rot -- feed the leveling)"]
