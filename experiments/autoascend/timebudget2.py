"""DIAGNOSTIC (not a lever): where do the food-burning TURNS go? Categorize by blstats.time delta (a real
turn = a food-cost tick; menu/instant steps that don't advance time are excluded), and by movement:
  tb2_new    -- moved to a tile not visited before on this level (productive exploration)
  tb2_revisit-- moved to an already-visited tile (re-walking = waste)
  tb2_search -- stationary, search message / no-message no-move (the search-loop)
  tb2_wait   -- stationary otherwise (Elbereth-wait, standoff oscillation, pray, rest)
  tb2_fight  -- an attack/combat message this turn
Settles the conflicting past reads (movement vs search vs parking) so the veteran-pace fix targets the real
sink. Read tb2_* in rec["counters"]. Also tb2_turns (total turns) to normalize.
"""
from autoascend.agent import Agent


def apply():
    if getattr(Agent, "_lore_tb2", False):
        return ["timebudget2 (already applied)"]
    try:
        import lore_patches as _lp
        _bump = lambda k: _lp.COUNTERS.__setitem__(k, _lp.COUNTERS.get(k, 0) + 1)
    except Exception:
        _bump = lambda k: None
    _orig = Agent.step
    state = {"t": None, "pos": None, "visited": {}}

    def step(self, *a, **k):
        r = _orig(self, *a, **k)
        try:
            bl = self.blstats
            t = int(bl.time)
            key = (self.current_level().key(), int(bl.y), int(bl.x))
            if state["t"] is not None and t > state["t"]:
                _bump("tb2_turns")
                m = (self.message or "").lower()
                if any(w in m for w in ("hits", "bites", "misses", "you hit", "you miss", "swing",
                                        "claws", "touches", "you kill", "destroy", "stings")):
                    _bump("tb2_fight")
                elif key[1:] != (state["pos"] or (None, None, None))[1:] or key[0] != (state["pos"] or (None,))[0]:
                    # moved
                    lv = key[0]
                    seen = state["visited"].setdefault(lv, set())
                    if (key[1], key[2]) in seen:
                        _bump("tb2_revisit")
                    else:
                        _bump("tb2_new")
                        seen.add((key[1], key[2]))
                elif "find" in m or "search" in m or m == "":
                    _bump("tb2_search")
                else:
                    _bump("tb2_wait")
            state["t"] = t
            state["pos"] = key
        except Exception:
            pass
        return r

    Agent.step = step
    Agent._lore_tb2 = True
    return ["timebudget2 (turn-based movement/search/wait breakdown)"]
