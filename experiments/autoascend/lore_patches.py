"""LORE intervention layer: runtime patches over the frozen AutoAscend base.

We do not edit AutoAscend's source. We wrap it from outside. First intervention:
the Sokoban solver crashes with a bare AssertionError when the real board
diverges from its precomputed solution (boulder destroyed/displaced). That kills
~10% of runs, disproportionately the deepest ones. AutoAscend already has a
graceful abandon path (log 'sokoban_dropped' -> advance milestone -> raise
AgentPanic). We route the desync into that path instead of letting it crash.
"""
import functools
from autoascend.strategy import Strategy
from autoascend import global_logic as _gl
from autoascend.exceptions import AgentPanic

_Milestone = _gl.Milestone

# Reliable telemetry: AutoAscend's StatsLogger.log_event raises KeyError on
# unknown names (fixed dict), so we count intervention firings here instead.
COUNTERS = {}


def _bump(name):
    COUNTERS[name] = COUNTERS.get(name, 0) + 1


def apply_crash_recovery(max_recover=300):
    """PEAK lever: AutoAscend's deepest runs die to its OWN AssertionError crashes
    (5 of the top-10 deepest seeds). Convert any non-panic crash into a recovery
    MOVE -- relocate + advance a turn so the deterministic crash path isn't
    immediately re-selected and the cyclic-panic guard never trips. Keeps the
    peak runs alive through the base's bugs. Cap prevents true infinite spin."""
    import random as _random
    from autoascend.agent import Agent
    from autoascend.exceptions import AgentPanic, AgentFinished

    # IDEMPOTENT: aa_profile.py calls apply_crash_recovery multiple times (lines 28/51/135), the LAST of which
    # is AFTER apply_antistuck (line 82) -- without this guard that re-wrap CLOBBERS antistuck's outer handler,
    # so antistuck can't break the 'Monster on a next tile' cyclic-panic loop and the run dies with the char
    # ALIVE (death forensics: 17/100 games). Applying crash_recovery once keeps antistuck the OUTERMOST handler.
    if getattr(Agent, "_lore_crashrec", False):
        return ["crash_recovery (already applied -- kept idempotent so antistuck stays outermost)"]

    orig = Agent.handle_exception
    Agent._lore_crashrec = True
    dirs = ["n", "s", "e", "w", "ne", "nw", "se", "sw"]

    def _recover_move(self):
        c = self.__dict__.get("_lore_crash", 0)
        order = dirs[c % 8:] + dirs[:c % 8]  # rotate escape dir by crash count
        for d in order:
            try:
                self.move(d)
                return True
            except Exception:
                continue
        try:
            self.search(1)
            return True
        except Exception:
            return False

    def safe_handle(self, exc):
        if isinstance(exc, (KeyboardInterrupt, AgentFinished, SystemExit)):
            raise exc
        # The env is finished (agent died): stepping it again raises this
        # RuntimeError. Recovering from it just re-steps the dead env -> the
        # cyclic-panic guard trips and masks the real death. Treat as terminal.
        if isinstance(exc, RuntimeError) and "finished" in str(exc):
            raise AgentFinished()
        if isinstance(exc, AgentPanic):
            return orig(self, exc)
        # non-panic crash -> recover instead of dying
        d = int(getattr(self.blstats, "depth", 0)) if getattr(self, "blstats", None) else 0
        if self.__dict__.get("_lore_crash_depth") != d:
            self.__dict__["_lore_crash_depth"] = d
            self.__dict__["_lore_crash"] = 0  # reset per depth (progress made)
        c = self.__dict__.get("_lore_crash", 0) + 1
        self.__dict__["_lore_crash"] = c
        _bump("crash_recover")
        if c > max_recover:
            raise exc
        try:
            self.all_panics.append(exc)
        except Exception:
            pass
        _recover_move(self)

    Agent.handle_exception = safe_handle
    return ["crash_recovery (recover-move, cap=%d)" % max_recover]


def apply():
    # Operate on the Strategy object the original method returns, not its
    # internals -- robust to however many decorators are stacked on it.
    orig_method = _gl.GlobalLogic.solve_sokoban_strategy

    def patched(self, *a, **k):
        orig_strat = orig_method(self, *a, **k)        # a Strategy
        orig_factory = orig_strat.strategy             # callable -> generator

        def safe_factory():
            gen = orig_factory()
            try:
                cond = next(gen)                       # condition yield
            except StopIteration as e:
                return
            yield cond
            if not cond:
                return
            try:
                next(gen)                              # run body
            except StopIteration as e:
                return e.value
            except AssertionError:
                # Sokoban solver desynced from the real board. Abandon via
                # AutoAscend's own recovery: advance milestone, panic.
                try:
                    self.agent.stats_logger.log_event("sokoban_desync_lore")
                except Exception:
                    pass
                try:
                    self.milestone = _Milestone(int(self.milestone) + 1)
                except Exception:
                    pass
                raise AgentPanic("sokoban solver desync (LORE patch)")

        return Strategy(safe_factory, getattr(orig_strat, "config", None))

    _gl.GlobalLogic.solve_sokoban_strategy = patched
    try:
        patch_reveal_walkable()            # self-gated on LORE_REVEALWALK
    except Exception:
        pass
    return ["safe_solve_sokoban (Strategy-wrap)"]


def patch_reveal_walkable():
    """LORE_REVEALWALK (fair-play Gehennom stair-REACHING; OFF by default).

    In Gehennom dig-down is dead ("the floor here is too hard to dig in") so the char
    must take STAIRS, but AA's `walkable`/`bfs` refuse to traverse cells that ^F /
    magic-map REVEALED but the char has not physically stepped on -> a CONNECTED
    downstair stays `downstair_reachable=False` and the descent loops EXPLORE to the
    iter cap (descents=0, the DL27-30 cap). Monkeypatch Agent.update_level to mark
    revealed FLOOR/CORRIDOR/DOORWAY/STAIR glyphs walkable AFTER AA's own update, so
    bfs paths the REAL connected corridors the map already revealed.

    This is fair-play stair-reaching (walk the corridors magic-mapping showed), NOT
    the walled-pocket dig: WALL glyphs are never marked, so a genuinely WALLED-off
    downstair stays correctly unreachable (that case still needs dig-across). Mirrors
    patch_water_walkable; AA stays frozen; persistent (re-applied every update_level).
    """
    import os as _os
    if _os.environ.get("LORE_REVEALWALK") != "1":
        return []
    from autoascend.agent import Agent
    from autoascend.glyph import G
    from autoascend import utils as _u
    if getattr(Agent, "_lore_revealwalk_patched", False):
        return []
    _orig = Agent.update_level

    def _patched(self):
        _orig(self)
        try:
            mask = _u.isin(self.glyphs, G.FLOOR, G.STAIR_UP, G.STAIR_DOWN)
            if mask.any():
                self.current_level().walkable[mask] = True
        except Exception:
            pass
    Agent.update_level = _patched
    Agent._lore_revealwalk_patched = True
    return ["reveal_walkable"]


# --- Intervention #2: oracle melee veto on knowledge-dependent instadeaths ---
# AutoAscend melees cockatrices (not in its never-melee set) -> petrification
# deaths, including its deepest runs. We intercept melee_monster_priority: when
# the target is a flagged-dangerous monster, query the oracle; if it says not to
# melee, return a strongly negative priority so AutoAscend falls back to ranged
# or avoidance. Only flagged monsters trigger a query, so queries stay rare.

# Knowledge-gated threats: meleeing these barehanded/at-melee is an instant or
# near-instant death the wiki warns about but a damage-greedy bot may walk into.
_DANGEROUS = ("cockatrice", "chickatrice", "floating eye")
_NON_MELEE_ACTIONS = {"RANGED", "AVOID", "FLEE", "ELBERETH", "PRAY"}


def apply_oracle_veto(mock=True, base_url=None, model=None):
    """The LLM oracle gates AutoAscend's melee decision at knowledge-dependent
    threats. When the oracle (given the real threat + the char's ranged/gloves
    state) says anything but FIGHT, veto the melee so AA falls back to ranged/
    avoid. This is the knowledge-gated decision the descent null pointed us to."""
    import oracle as _oracle
    from autoascend.combat import fight_heur as _fh

    orig = _fh.melee_monster_priority

    def _has_gloves(agent):
        try:
            return agent.inventory.items.gloves is not None
        except Exception:
            return False

    def _has_ranged(agent):
        try:
            from autoascend.item import flatten_items as _fi
            import nle.nethack as _nh
            for it in _fi(agent.inventory.items):
                if getattr(it, "category", None) == _nh.WAND_CLASS:
                    return True
                if hasattr(it, "is_launcher") and it.is_launcher():
                    return True
            return False
        except Exception:
            return False

    import os as _os
    _MINDIV = _os.environ.get("LORE_VETO_MINDIV", "1") == "1"
    # COUNTERFACTUAL mode: fire the veto exactly ONCE (the first petrification-risk
    # melee), then disable. With NLE determinism the game is byte-identical to base
    # until that single decision, so the outcome delta isolates the veto's causal
    # effect at one branch point (no whole-game RNG-divergence confound).
    _ONCE = _os.environ.get("LORE_VETO_ONCE", "0") == "1"
    _fired = {"done": False}

    def patched_melee_priority(agent, monsters, monster):
        try:
            _, y, x, mon, _ = monster
            name = (mon.mname or "").lower()
            if any(p in name for p in _DANGEROUS):
                if _ONCE and _fired["done"]:
                    return orig(agent, monsters, monster)
                bl = agent.blstats
                # MINIMAL-DIVERGENCE gating (LORE_VETO_MINDIV=1, default): only
                # veto when we can substitute a clean RANGED kill -- the monster
                # still dies and the game trajectory barely changes (like
                # crash_recovery's no-op-except-failure profile). If gloved,
                # melee is already safe (no petrification) -> don't veto. If no
                # ranged, vetoing forces high-divergence AVOIDANCE that loses more
                # than it saves (RNG butterfly) -> don't veto. This converts the
                # veto from a noisy routine-changer into a clean additive save.
                if _MINDIV and (_has_gloves(agent) or not _has_ranged(agent)):
                    return orig(agent, monsters, monster)
                state = {
                    "role": str(getattr(agent, "character", ""))[:3],
                    "xl": int(bl.experience_level), "hp": int(bl.hitpoints),
                    "max_hp": int(bl.max_hitpoints), "depth": int(bl.depth),
                    "threat_name": name, "threat_dist": 1,
                    "has_ranged": _has_ranged(agent), "has_gloves": _has_gloves(agent),
                    "can_elbereth": True,
                }
                d = _oracle.query_threat(state, base_url=base_url, model=model, mock=mock)
                _bump("veto_query")
                _bump("veto_query_" + name.replace(" ", "_"))
                if d.get("action") in _NON_MELEE_ACTIONS:
                    _bump("veto_fired")
                    if _ONCE:
                        _fired["done"] = True
                        COUNTERS["veto_fire_turn"] = int(bl.time)
                        COUNTERS["veto_fire_mon"] = name
                        COUNTERS["veto_fire_action"] = d.get("action")
                    return -1000  # veto melee; AutoAscend falls back to ranged/avoid
        except Exception:
            pass
        return orig(agent, monsters, monster)

    _fh.melee_monster_priority = patched_melee_priority
    return ["oracle_melee_veto (mock=%s)" % mock]


def apply_survival_oracle(mock=True, base_url=None, model=None):
    """The 'pro who wouldn't die' intervention. TOP-priority preempt: when death
    is plausible (HP dropping / starving / instant-death threat adjacent), the LLM
    picks the survival action AA misses -- usually DISENGAGE (flee/Elbereth) rather
    than trade blows to death (AA dies to ponies/dwarves/cockatrice this way).
    Executes via AA primitives; yields FIGHT back to AA when it's safe to fight."""
    import oracle as _oracle
    from autoascend import global_logic as _gl
    from autoascend.strategy import Strategy
    from autoascend.glyph import Hunger, G, MON
    from autoascend import utils as U
    from autoascend import objects as O
    from autoascend.item import flatten_items
    from autoascend.exceptions import AgentPanic, AgentFinished, AgentChangeStrategy
    import nle.nethack as nh

    HEALERS = [O.from_name('healing', nh.POTION_CLASS),
               O.from_name('extra healing', nh.POTION_CLASS),
               O.from_name('full healing', nh.POTION_CLASS)]
    orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        agent = self.agent

        def _threat_adjacent():
            try:
                y, x = agent.blstats.y, agent.blstats.x
                for ny, nx in agent.neighbors(y, x):
                    g = int(agent.glyphs[ny, nx])
                    if nh.glyph_is_monster(g):
                        try:
                            return MON.permonst(g).mname
                        except Exception:
                            return "monster"
            except Exception:
                pass
            return None

        def _find_healing():
            try:
                for it in flatten_items(agent.inventory.items):
                    if it.is_unambiguous() and any(it.object == h for h in HEALERS):
                        return it
            except Exception:
                pass
            return None

        @Strategy.wrap
        def survival():
            bl = agent.blstats
            hp_frac = bl.hitpoints / max(1, bl.max_hitpoints)
            hunger = int(bl.hunger_state)
            threat = _threat_adjacent()
            instant = threat and any(p in threat.lower() for p in
                                     ("cockatrice", "chickatrice", "floating eye"))
            # danger = losing a fight (hurt + threat), starving, instant-death
            # threat, or critical HP. NOT merely hurt-and-safe (let AA rest then).
            # LORE_SURV_HP_ONLY=1 drops the hunger trigger to ISOLATE the combat-
            # disengage hypothesis from the food-pursuit confound (which increased
            # starvation 7->11 and was the food oracle's downfall).
            import os as _os
            _hp_only = _os.environ.get("LORE_SURV_HP_ONLY", "0") == "1"
            in_danger = (hp_frac < 0.35 and threat) or hp_frac < 0.12 or instant \
                or (hunger >= Hunger.WEAK and not _hp_only)
            # gates: skip the early game (AA's domain), and COOLDOWN -- after
            # intervening, hand control back so AA can rest/heal/move; re-firing
            # every tick loops (Elbereth spam -> 'turn inactivity' death).
            now = int(bl.time)
            last = agent.__dict__.get("_lore_surv_last", -999)
            if not in_danger or int(bl.experience_level) < 4 or (now - last) < 8:
                yield False
                return
            agent.__dict__["_lore_surv_last"] = now
            heal = _find_healing()
            state = {"hp": int(bl.hitpoints), "max_hp": int(bl.max_hitpoints),
                     "hp_frac": round(hp_frac, 2),
                     "hunger": {2: "hungry", 3: "weak", 4: "fainting"}.get(hunger, "ok"),
                     "threat_name": threat, "threat_adjacent": bool(threat),
                     "has_healing": heal is not None,
                     "prayer_safe": bool(agent.is_safe_to_pray()),
                     "depth": int(bl.depth), "xl": int(bl.experience_level)}
            dec = _oracle.query_survival(state, base_url=base_url, model=model, mock=mock)
            _bump("surv_query")
            action = dec.get("action", "FLEE")
            if action == "FIGHT":
                yield False
                return
            yield True
            _bump("surv_" + action)

            def _elbereth():
                try:
                    if (agent.inventory.engraving_below_me or "").lower() != "elbereth":
                        agent.engrave("Elbereth")
                except (AgentFinished, AgentChangeStrategy):
                    raise
                except Exception:
                    pass

            def _safe_flee():
                # walking-flee can panic (monster on next tile) and spiral into a
                # cyclic panic. Engraving Elbereth is the pro's in-place disengage
                # -- prefer it; fall back to it if flee-walk panics.
                try:
                    _flee(agent, U, G)
                except AgentPanic:
                    _elbereth()
                except (AgentFinished, AgentChangeStrategy):
                    raise
                except Exception:
                    _elbereth()

            try:
                if action == "HEAL" and heal is not None:
                    agent.inventory.quaff(heal)
                elif action == "ELBERETH":
                    _elbereth()
                elif action == "PRAY":
                    if agent.is_safe_to_pray():
                        agent.pray()
                    else:
                        _elbereth()
                elif action == "EAT":
                    st = agent.eat_corpses_from_ground(only_below_me=False)
                    if st.check_condition():
                        st.run()
                    else:
                        st2 = agent.eat_from_inventory()
                        if st2.check_condition():
                            st2.run()
                        elif agent.is_safe_to_pray():
                            agent.pray()
                else:  # FLEE -- prefer Elbereth disengage, panic-safe walk
                    _elbereth()
            except (AgentFinished, AgentChangeStrategy):
                raise
            except AgentPanic:
                _elbereth()
            except Exception:
                pass

        return orig_gs(self).preempt(agent, [survival()])

    _gl.GlobalLogic.global_strategy = patched_gs
    return ["survival_oracle (mock=%s)" % mock]


def _flee(agent, U, G):
    """Retreat toward a reachable up-stair; else step to the neighbor maximizing
    distance from adjacent monsters."""
    import nle.nethack as nh
    lvl = agent.current_level()
    bfs = agent.bfs()
    try:
        ups = list(zip(*((U.isin(lvl.objects, G.STAIR_UP)) & (bfs != -1)).nonzero()))
        if ups:
            agent.go_to(int(ups[0][0]), int(ups[0][1]))
            return
    except Exception:
        pass
    # no reachable upstair: step away from nearest monster
    try:
        y, x = agent.blstats.y, agent.blstats.x
        mons = []
        for ny in range(max(0, y - 6), y + 7):
            for nx in range(max(0, x - 6), x + 7):
                if nh.glyph_is_monster(int(agent.glyphs[ny, nx])):
                    mons.append((ny, nx))
        if mons:
            best, bestd = None, -1
            for ny, nx in agent.neighbors(y, x):
                if not lvl.walkable[ny, nx]:
                    continue
                d = min((abs(ny - my) + abs(nx - mx)) for my, mx in mons)
                if d > bestd:
                    bestd, best = d, (ny, nx)
            if best:
                agent.move(best[0], best[1])
    except Exception:
        pass


def apply_food_oracle(mock=True, base_url=None, model=None, query_every=15):
    """LLM manages the food economy -- AA's #1 real death (35% starve). Adds a
    TOP-priority preempt to AA's real global_strategy: when Hungry+, the LLM
    decides EAT (proactively bank corpses) / PRAY (emergency, reserve it) /
    CONTINUE, from wiki knowledge AA's heuristic lacks. Throttled to ~1 query /
    query_every turns. This is the knowledge-driven angle, executed via AA's own
    eat/pray primitives."""
    import oracle as _oracle
    from autoascend import global_logic as _gl
    from autoascend.strategy import Strategy
    from autoascend.glyph import Hunger
    from autoascend.item import flatten_items
    from autoascend.exceptions import AgentPanic, AgentFinished, AgentChangeStrategy

    orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        agent = self.agent

        @Strategy.wrap
        def food_oracle():
            h = int(agent.blstats.hunger_state)
            if h < Hunger.HUNGRY:
                yield False
                return
            now = int(agent.blstats.time)
            cache = agent.__dict__.setdefault("_lore_food", {})
            if cache.get("turn") is None or now - cache.get("turn", 0) >= query_every \
                    or cache.get("h") != h:
                try:
                    has_food = any(it.is_food() and not it.is_corpse()
                                   for it in flatten_items(agent.inventory.items))
                except Exception:
                    has_food = False
                try:
                    corpse = agent.eat_corpses_from_ground(only_below_me=False).check_condition()
                except Exception:
                    corpse = False
                state = {"hunger": {2: "hungry", 3: "weak", 4: "fainting"}.get(h, "hungry"),
                         "hp": int(agent.blstats.hitpoints),
                         "max_hp": int(agent.blstats.max_hitpoints),
                         "has_inv_food": bool(has_food), "corpse_on_level": bool(corpse),
                         "prayer_safe": bool(agent.is_safe_to_pray()),
                         "depth": int(agent.blstats.depth), "turn": now}
                dec = _oracle.query_food(state, base_url=base_url, model=model, mock=mock)
                cache.update(turn=now, h=h, action=dec.get("action", "CONTINUE"))
                _bump("food_query")
            action = cache.get("action", "CONTINUE")
            if action == "CONTINUE":
                yield False
                return
            yield True
            _bump("food_" + action)
            try:
                if action == "EAT":
                    st = agent.eat_corpses_from_ground(only_below_me=False)
                    if st.check_condition():
                        st.run()
                    else:
                        st2 = agent.eat_from_inventory()
                        if st2.check_condition():
                            st2.run()
                elif action == "PRAY":
                    if agent.is_safe_to_pray():
                        agent.pray()
            except (AgentFinished, AgentPanic, AgentChangeStrategy):
                raise
            except Exception:
                pass

        return orig_gs(self).preempt(agent, [food_oracle()])

    _gl.GlobalLogic.global_strategy = patched_gs
    return ["food_oracle (mock=%s, every=%d)" % (mock, query_every)]


# --- Intervention #3: oracle-gated descent timing -------------------------
# AutoAscend leaves DL1 at XL8 then rushes to DL4-5 and dies to fast hitters
# (unicorns: all XL8-9 on DL4-5). move() is the single choke point for stair
# traversal. On a '>' descent we ask the oracle DESCEND vs BUILD. BUILD holds
# the descent (the agent levels/explores instead). Re-queried per (level, XL)
# so rising XP eventually flips to DESCEND; a per-level hold cap guarantees no
# deadlock. Queries are at most ~once per level per XP gain, so cheap.

def apply_descent_gate(mock=True, base_url=None, model=None, max_holds_per_level=6):
    import oracle as _oracle
    from autoascend.agent import Agent
    from autoascend.exceptions import AgentPanic

    orig_move = Agent.move

    def gated_move(self, y, x=None):
        try:
            d = self.calc_direction(self.blstats.y, self.blstats.x, y, x) if x is not None else y
        except Exception:
            d = y
        # Never gate leaving DL1 -- that is the OPPOSITE failure (DL1 deadlock);
        # we always want to descend off DL1. Only pace descent at depth >= 2.
        if d == ">" and int(getattr(self.blstats, "depth", 1)) >= 2:
            try:
                bl = self.blstats
                key = self.current_level().key()
                cache = self.__dict__.setdefault("_lore_descent_cache", {})
                holds = self.__dict__.setdefault("_lore_descent_holds", {})
                ck = (key, int(bl.experience_level))
                dec = cache.get(ck)
                if dec is None:
                    state = {"role": "Val", "xl": int(bl.experience_level),
                             "hp": int(bl.hitpoints), "max_hp": int(bl.max_hitpoints),
                             "depth": int(bl.depth),
                             "hunger": int(getattr(bl, "hunger_state", 1))}
                    dec = _oracle.query_descent(state, base_url=base_url, model=model, mock=mock).get("decision", "DESCEND")
                    cache[ck] = dec
                    _bump("descent_query")
                if dec == "BUILD":
                    holds[key] = holds.get(key, 0) + 1
                    if holds[key] <= max_holds_per_level:
                        _bump("descent_hold")
                        # Vary the message by hold count so AA's cyclic-panic
                        # guard does not trip; the per-level cap bounds the thrash.
                        raise AgentPanic("lore: build before descending DL%d (XL%d) #%d"
                                         % (int(bl.depth), int(bl.experience_level), holds[key]))
                    _bump("descent_cap_reached")
                else:
                    _bump("descent_go")
            except AgentPanic:
                raise
            except Exception:
                pass
        return orig_move(self, y, x)

    Agent.move = gated_move
    return ["oracle_descent_gate (mock=%s, cap=%d)" % (mock, max_holds_per_level)]


# --- Intervention #4: petrifier avoidance via movement heatmap ------------
# ACTION INJECTION (not veto). AutoAscend's movement heatmap drives where the
# agent steps; cockatrice falls into the generic "engage" branch (attraction ->
# walks adjacent -> petrified by the monster's own attack). We rewrite its
# heatmap contribution to pure repulsion (+ ranged if available) so the agent
# keeps distance. The player (speed 12) outruns a cockatrice (speed 6), so
# fleeing actually works. fight_heur imports the draw_* names directly, so we
# patch fight_heur's bound references, not the movement_priority module.

# MELEE-INSTADEATH monsters: never melee these (heatmap repulsion + ranged).
# cockatrice/chickatrice -> petrify; floating eye -> passive paralysis up to 127
# turns then nibbled to death (the fair-play paralysis deaths); gas spore ->
# explodes on death when adjacent. Per FIRST_ASCENSION_PLAYBOOK s4.
_PETRIFIERS_AV = ("cockatrice", "chickatrice", "floating eye", "gas spore")


def apply_petrifier_avoidance():
    from autoascend.combat import fight_heur as _fh
    from autoascend.combat import movement_priority as _mp

    orig_pos = _fh.draw_monster_priority_positive
    orig_neg = _fh.draw_monster_priority_negative

    def pos(agent, monster, priority, walkable):
        _, y, x, mon, _ = monster
        if any(p in (mon.mname or "").lower() for p in _PETRIFIERS_AV):
            priority[y, x] = float("nan")  # never step onto it
            try:
                if len(agent.inventory.get_ranged_combinations()):
                    _mp._draw_ranged(priority, y, x, 2, walkable, radius=7, operation="max")
            except Exception:
                pass
            _bump("petrifier_avoid")
            return
        return orig_pos(agent, monster, priority, walkable)

    def neg(agent, monster, priority, walkable):
        _, y, x, mon, _ = monster
        if any(p in (mon.mname or "").lower() for p in _PETRIFIERS_AV):
            _mp._draw_around(priority, y, x, -10, radius=1)
            _mp._draw_around(priority, y, x, -6, radius=2)
            _mp._draw_around(priority, y, x, -3, radius=3)
            return
        return orig_neg(agent, monster, priority, walkable)

    _fh.draw_monster_priority_positive = pos
    _fh.draw_monster_priority_negative = neg
    return ["petrifier_avoidance (heatmap repulsion)"]


# --- Intervention #5: generalized oracle override -------------------------
# The contribution, not per-monster patches. One preempting strategy at the top
# of global_strategy. Broad trigger (a non-trivial threat is present); hand the
# full game state to the oracle; execute whatever action it returns. Covers the
# long tail of knowledge-dependent deaths uniformly -- petrification, fast
# hitters, floating eyes, low-HP fights -- with a RANGE of success that is the
# result. EC later tunes the trigger and interface. Real action injection: we
# call AutoAscend's own primitives (pray/engrave/move/fire), not just veto.

_WEAK = ("newt", "lichen", "grid bug", "sewer rat", "jackal", "kobold", "gnome")


def _nearest_threat(agent):
    bl = agent.blstats
    best = None
    for m in agent.get_visible_monsters():
        try:
            _, y, x, mon, _ = m
            name = (mon.mname or "").lower()
            d = max(abs(y - bl.y), abs(x - bl.x))
            if best is None or d < best[0]:
                best = (d, y, x, name, mon)
        except Exception:
            continue
    return best


def _step_away(agent, ty, tx):
    bl = agent.blstats
    dy = (bl.y > ty) - (bl.y < ty)
    dx = (bl.x > tx) - (bl.x < tx)
    d = ("s" if dy > 0 else "n" if dy < 0 else "") + ("e" if dx > 0 else "w" if dx < 0 else "")
    if not d:
        return False
    try:
        agent.move(d)
        return True
    except Exception:
        return False


def apply_oracle_override(mock=True, base_url=None, model=None, trigger_radius=3, hp_trigger=0.5):
    import oracle as _oracle
    try:
        import game_state as _gs
    except Exception:
        _gs = None
    from autoascend.strategy import Strategy
    from autoascend.combat import fight_heur as _fh

    orig_global = _gl.GlobalLogic.global_strategy

    def _risky(agent):
        bl = agent.blstats
        if bl.max_hitpoints and bl.hitpoints < hp_trigger * bl.max_hitpoints:
            t = _nearest_threat(agent)
            return t is not None and t[0] <= trigger_radius + 2
        t = _nearest_threat(agent)
        if t is None:
            return False
        d, _, _, name, _ = t
        return d <= trigger_radius and not any(w in name for w in _WEAK)

    def _make_override(self):
        agent = self.agent

        def factory():
            # CONDITION PHASE: no agent steps allowed here (preempt runs this
            # under disallow_step_calling). Decide whether to take control.
            if not _risky(agent):
                yield False
                return
            # once-per-turn guard: never fire twice on the same game turn, so a
            # non-turn-advancing action can't spin into a turn-inactivity death.
            now = int(agent.blstats.time)
            if agent.__dict__.get("_lore_override_turn") == now:
                yield False
                return
            t = _nearest_threat(agent)
            try:
                if _gs:
                    tm = (0, t[1], t[2], t[4], 0) if t else None
                    state = _gs.extract(agent, threat_monster=tm)
                else:
                    state = {"xl": int(agent.blstats.experience_level), "hp": int(agent.blstats.hitpoints),
                             "max_hp": int(agent.blstats.max_hitpoints), "depth": int(agent.blstats.depth),
                             "threat_name": t[3] if t else "none"}
                act = (_oracle.query_threat(state, base_url=base_url, model=model, mock=mock).get("action") or "FIGHT")
            except Exception:
                act = "FIGHT"
            if act == "FIGHT":
                yield False  # don't preempt; let AutoAscend's own combat handle it
                return
            yield True
            # ACTION PHASE: steps allowed.
            agent.__dict__["_lore_override_turn"] = now
            _bump("override_act_" + act)
            try:
                if act == "PRAY":
                    agent.pray()
                elif act == "ELBERETH":
                    try:
                        _fh.elbereth_action(agent, agent.get_visible_monsters())
                    except Exception:
                        agent.engrave("Elbereth")
                elif act in ("FLEE", "AVOID", "RANGED"):
                    if t is None or not _step_away(agent, t[1], t[2]):
                        try:
                            agent.engrave("Elbereth")
                        except Exception:
                            pass
            except Exception:
                pass

        return Strategy(factory)

    def patched_global(self):
        base = orig_global(self)
        return base.preempt(self.agent, [_make_override(self)])

    _gl.GlobalLogic.global_strategy = patched_global
    return ["oracle_override (mock=%s, radius=%d, hp<%.0f%%)" % (mock, trigger_radius, hp_trigger * 100)]


# --- Intervention #6: anti-starvation (pray/eat at WEAK, before disorientation) -
# Diagnosis (seed 107, 74k run): the #1 killer of deep runs is a starvation
# death-spiral. AutoAscend emergency-eats/prays only at FAINTING, by which point
# it is disoriented ("too disoriented for this") and cannot act -> faint loop ->
# death. We replace emergency_strategy with the same logic fired one hunger stage
# earlier (WEAK), so prayer/quaff succeeds before incapacitation. Keeps the HP
# -potion branch unchanged. Source stays byte-frozen; we own the whole function.

def apply_anti_starvation():
    from autoascend.agent import Agent
    from autoascend.strategy import Strategy
    from autoascend.glyph import Hunger
    import autoascend.agent as _ag
    import nle.nethack as nh
    flatten_items = _ag.flatten_items

    @Strategy.wrap
    def emergency_strategy(self):
        bl = self.blstats
        # HP emergency potions (unchanged from AutoAscend)
        heal = [i for i in flatten_items(self.inventory.items) if i.is_unambiguous()
                and i.category == nh.POTION_CLASS
                and i.object.name in ("healing", "extra healing", "full healing")]
        if (bl.hitpoints < bl.max_hitpoints / 3 or bl.hitpoints < 8) and heal:
            yield True
            self.inventory.quaff(heal[0])
            return

        # LORE: act at WEAK (was FAINTING) so we never reach disorientation
        hungry = int(bl.hunger_state) >= int(Hunger.WEAK)

        juice = [i for i in flatten_items(self.inventory.items) if i.is_unambiguous()
                 and i.category == nh.POTION_CLASS and i.object.name == "fruit juice"]
        if juice and hungry:
            yield True
            _bump("starv_weak_juice")
            self.inventory.quaff(juice[0])
            return

        if ((self.is_safe_to_pray(500) and
             (bl.hitpoints < bl.max_hitpoints / (5 if bl.experience_level < 6 else 6) or bl.hitpoints < 6))
                or (self.is_safe_to_pray(400) and hungry)):
            yield True
            if hungry:
                _bump("starv_weak_pray")
            self.pray()
            return

        yield False

    Agent.emergency_strategy = emergency_strategy
    return ["anti_starvation (emergency at WEAK)"]


def apply_decode_hardening():
    """The deepest runs hit a non-utf8 byte in a message -> bytes.decode() crash
    -> Cyclic Panic (killed the 107k/DL26 run). Sanitize obs byte arrays (clip
    >127 to space) only on the rare decode failure, then re-parse."""
    import numpy as np
    from autoascend.agent import Agent
    orig = Agent.get_message_and_popup

    def safe(self, obs):
        try:
            return orig(self, obs)
        except UnicodeDecodeError:
            o = dict(obs)
            for k in ("message", "tty_chars"):
                if k in o:
                    a = np.array(o[k]); a[a > 127] = 32; o[k] = a
            _bump("decode_sanitize")
            return orig(self, o)

    Agent.get_message_and_popup = safe

    # Per-step status-line decodes (character.py) crash strict-utf8 on a non-utf8
    # byte deep -> this was the real recurring crash (Cyclic Panic ['utf-8']).
    try:
        from autoascend.character import Character
        def _mk(tok):
            return property(lambda self: tok in bytes(
                self.agent.last_observation["tty_chars"][-1]).decode("utf-8", "replace"))
        for nm, tok in [("confusion", "Conf"), ("stun", "Stun"),
                        ("hallu", "Hallu"), ("blind", "Blind")]:
            setattr(Character, nm, _mk(tok))
    except Exception:
        pass
    return ["decode_hardening (msg + status utf8 sanitize)"]


def apply_obs_sanitize():
    """Global decode fix: clip >127 bytes in the obs text arrays at the single
    point they enter the agent (Agent.update), so EVERY downstream bytes.decode()
    (message, tty, inv_strs, glyph char map) is safe. The deep 'utf-8' Cyclic
    Panic came from a non-utf8 byte the per-site patches kept missing."""
    import numpy as np
    from autoascend.agent import Agent
    orig = Agent.update
    KEYS = ("message", "tty_chars", "inv_strs", "chars", "inv_letters")

    def safe_update(self, observation, *a, **k):
        try:
            o = observation
            copied = False
            for key in KEYS:
                arr = o.get(key) if hasattr(o, "get") else None
                if arr is not None and getattr(arr, "dtype", None) == np.uint8 and (arr > 127).any():
                    if not copied:
                        o = dict(o); copied = True
                    a2 = arr.copy(); a2[a2 > 127] = 32; o[key] = a2
            if copied:
                _bump("obs_sanitize")
                observation = o
        except Exception:
            pass
        return orig(self, observation, *a, **k)

    Agent.update = safe_update
    return ["obs_sanitize (clip >127 in obs text arrays)"]


def apply_unstick_dl1(min_xl=8):
    """AA's #1 macro flaw (empirical: 42% of games starve on DL1): the
    BE_ON_FIRST_LEVEL milestone gates leaving DL1 on experience_level>=8, but
    many seeds' DL1 can't grant XL8, so AA farms DL1 to starvation. AA's authors
    left a commented-out escape. Re-enable it structurally: once hungry on DL1
    with XL still below the gate, advance the milestone so the agent descends
    instead of farming to death. (Structural probe of the deadlock-break lever;
    the LLM version makes the 'stop farming, move on' call with judgment.)"""
    from autoascend import global_logic as _gl
    from autoascend.glyph import Hunger
    M = _gl.Milestone
    orig_update = _gl.GlobalLogic.update

    def patched(self):
        orig_update(self)
        try:
            if self.milestone == M.BE_ON_FIRST_LEVEL:
                bl = self.agent.blstats
                if bl.hunger_state >= Hunger.HUNGRY and bl.experience_level < min_xl:
                    self.milestone = M(int(self.milestone) + 1)
                    _bump("unstick_dl1")
        except Exception:
            pass

    _gl.GlobalLogic.update = patched
    return ["unstick_dl1 (min_xl=%d)" % min_xl]


def apply_unstick_llm(mock=False, base_url=None, model=None, query_every=120, min_xl=8):
    """LLM version of the DL1-unstick lever: instead of the blunt hungry+below-gate
    rule, the LLM judges 'keep farming DL1 vs descend now' from XL/hunger/turn.
    Hooks GlobalLogic.update (per-step); only active while milestone is
    BE_ON_FIRST_LEVEL; throttled to ~1 query / query_every turns (so queries
    happen only during the DL1 phase, then stop once it descends)."""
    import oracle as _oracle
    from autoascend import global_logic as _gl
    M = _gl.Milestone
    orig_update = _gl.GlobalLogic.update

    def patched(self):
        orig_update(self)
        try:
            if self.milestone != M.BE_ON_FIRST_LEVEL:
                return
            bl = self.agent.blstats
            if bl.experience_level >= min_xl:
                return  # AA will advance on its own
            now = int(bl.time)
            last = self.agent.__dict__.get("_lore_unstick_q", -99999)
            if now - last < query_every:
                return
            self.agent.__dict__["_lore_unstick_q"] = now
            try:
                from autoascend.item import flatten_items as _fi
                has_food = any(it.is_food() and not it.is_corpse()
                               for it in _fi(self.agent.inventory.items))
            except Exception:
                has_food = False
            try:
                corpse = self.agent.eat_corpses_from_ground(only_below_me=False).check_condition()
            except Exception:
                corpse = False
            xl = int(bl.experience_level)
            state = {"depth": int(bl.depth), "xl": xl,
                     "hunger": {0: "satiated", 1: "ok", 2: "hungry", 3: "weak",
                                4: "fainting"}.get(int(bl.hunger_state), "ok"),
                     "hp_frac": round(bl.hitpoints / max(1, bl.max_hitpoints), 2),
                     "has_food": bool(has_food), "corpse_on_level": bool(corpse),
                     "turn": now, "xp_per_1k_turns": round(1000.0 * xl / max(1, now), 2)}
            dec = _oracle.query_unstick(state, base_url=base_url, model=model, mock=mock)
            _bump("unstick_query")
            if dec.get("action") == "DESCEND":
                self.milestone = M(int(self.milestone) + 1)
                _bump("unstick_llm_fired")
        except Exception:
            pass

    _gl.GlobalLogic.update = patched
    return ["unstick_llm (mock=%s, every=%d)" % (mock, query_every)]


def apply_macro_director(mock=True, base_url=None, model=None, query_every=400):
    """LLM drives AutoAscend's long-horizon GAME PLAN. AA's macro is its rigid
    Milestone order (grind DL1 to XL8 -> starves; fixed branch sequence). We let
    the LLM set the active objective (mapped to AA's own Milestone machinery) at
    low frequency, so it directs strategy not tactics: e.g. leave food-scarce DL1
    for the food-rich Mines EARLY (fixing starvation at the root), do Sokoban for
    the kit, build strength before diving. Addresses the macro gap the data found,
    where every per-decision lever was null."""
    import oracle as _oracle
    from autoascend import global_logic as _gl
    from autoascend.level import Level
    M = _gl.Milestone
    OBJ2MS = {"BUILD_DL1": M.BE_ON_FIRST_LEVEL, "GO_MINES": M.FIND_GNOMISH_MINES,
              "FIND_MINETOWN": M.FIND_MINETOWN, "GO_SOKOBAN": M.FIND_SOKOBAN,
              "SOLVE_SOKOBAN": M.SOLVE_SOKOBAN, "MINES_END": M.FIND_MINES_END,
              "DESCEND": M.GO_DOWN}
    MS2OBJ = {v: k for k, v in OBJ2MS.items()}
    orig_update = _gl.GlobalLogic.update

    def patched(self):
        orig_update(self)
        try:
            ag = self.agent; bl = ag.blstats; now = int(bl.time)
            last = ag.__dict__.get("_lore_macro_t", -99999)
            if now - last < query_every:
                return
            ag.__dict__["_lore_macro_t"] = now
            # Do NOT override the plan while a branch task is in progress -- the
            # director set the agent onto Sokoban; yanking the milestone back to
            # FIND_SOKOBAN mid-solve restarts the solver and it never finishes.
            # Hold once solving Sokoban or in the Sokoban/Mines-end branch until AA
            # advances the milestone itself.
            in_soko = ag.current_level().dungeon_number == Level.SOKOBAN
            if self.milestone in (M.SOLVE_SOKOBAN,) or (in_soko and int(self.milestone) >= int(M.FIND_SOKOBAN)):
                _bump("macro_hold_sokoban")
                return
            dnums = {k[0] for k in ag.levels.keys()}
            # Richer readiness/threat state so the LLM can make the dive-vs-
            # consolidate call with info a fixed rule can't use: gear (AC/kit),
            # and live danger (visible hostiles + how close). Lower AC = better.
            try:
                mons = ag.get_visible_monsters()
                threats = len(mons)
                near = min((int(m[0]) for m in mons), default=-1)
            except Exception:
                threats, near = -1, -1
            try:
                from autoascend.item import flatten_items as _fi
                KEY = ("bag of holding", "reflection", "unicorn horn", "wand of",
                       "ring of", "dragon scale", "magic marker", "amulet", "excalibur")
                kit = sorted({k for it in _fi(ag.inventory.items)
                              for k in KEY if k in str(it).lower()})
            except Exception:
                kit = []
            state = {"xl": int(bl.experience_level), "depth": int(bl.depth),
                     "hp_frac": round(bl.hitpoints / max(1, bl.max_hitpoints), 2),
                     "ac": int(getattr(bl, "armor_class", 10)),
                     "gold": int(getattr(bl, "gold", 0)),
                     "visible_hostiles": threats, "nearest_hostile_dist": near,
                     "kit": kit,
                     "hunger": {0: "satiated", 1: "ok", 2: "hungry", 3: "weak",
                                4: "fainting"}.get(int(bl.hunger_state), "ok"),
                     "turn": now, "did_mines": Level.GNOMISH_MINES in dnums,
                     "did_minetown": self.minetown_level is not None,
                     "did_sokoban": Level.SOKOBAN in dnums,
                     "solved_sokoban": int(self.milestone) > int(M.SOLVE_SOKOBAN),
                     "current_objective": MS2OBJ.get(self.milestone, "?")}
            dec = _oracle.query_macro(state, base_url=base_url, model=model, mock=mock)
            _bump("macro_query")
            ms = OBJ2MS.get(dec.get("objective"))
            if ms is not None and ms != self.milestone:
                self.milestone = ms
                _bump("macro_set_" + dec.get("objective"))
        except Exception:
            pass

    _gl.GlobalLogic.update = patched
    return ["macro_director (mock=%s, every=%d)" % (mock, query_every)]


def apply_sokoban_fix():
    """STRUCTURAL fix to AutoAscend's OWN Sokoban solver (NOT an LLM thing --
    Sokoban is deterministic; AA solves it correctly modulo this bug). Root cause:
    the vendored `soko_solver/maps.py` map strings carry a 4-space SOURCE
    indentation, but `convert_map` maps ' '->IGNORE without stripping it, so every
    parsed cell is shifted 4 columns right of the coordinate frame the `answer`
    push-sequences use. Result: the very first move of EVERY map's answer lands on
    the wrong cell -> bare AssertionError -> 100% of Sokoban attempts crash here.
    Verified: stripping exactly 4 leading columns makes ALL 8 maps' answers replay
    to boulders_left==0 (fully solved). Patch convert_map to strip 4 columns
    (matching AND solving both go through it, so they stay consistent). Unblocks
    the ascension-kit gateway (bag of holding / amulet of reflection)."""
    from autoascend import soko_solver
    orig = soko_solver.convert_map

    def patched_convert(text):
        stripped = "\n".join(l[4:] for l in text.splitlines())
        return orig(stripped)

    soko_solver.convert_map = patched_convert
    _bump("sokoban_fix_applied")
    return ["sokoban_fix (strip 4-col map indent)"]


def apply_poison_wisdom(min_str=16):
    """Complete AA's own '# TODO: read intrinsics' in _is_corpse_editable. AA refuses
    EVERY poisonous (M1_POIS) corpse unless the char is an orc, so it (a) rarely gains
    poison resistance and (b) wastes a huge food source -- a top cause of the Valkyrie
    starvation deaths. KB wisdom: once poison-resistant, poisonous corpses are safe food
    (cuts starvation); before that, a strong Valkyrie eats a poison-CONFERRING corpse to
    GAIN the intrinsic, accepting the minor strength drain (corpse poison cannot
    instakill). Tracks poison resistance from the givit grant message. Only the poison
    rejection is bypassed; every other AA safety check (acid/were/petrify/age/...) stays."""
    from autoascend.agent import Agent
    from autoascend.character import Character
    from autoascend.glyph import MON
    if getattr(Agent, "_lore_poiswis", False):
        return ["poison_wisdom (already applied)"]
    MR_POISON = 0x20
    _orig_update = Agent.update

    def _update(self, *a, **k):
        r = _orig_update(self, *a, **k)
        try:
            m = (self.message or "").lower()
            if "feel healthy" in m or "especially healthy" in m:
                if not getattr(self, "_lore_poisonres", False):
                    _bump("poisonres_gained")
                self._lore_poisonres = True
        except Exception:
            pass
        return r
    Agent.update = _update

    _orig_edit = Agent._is_corpse_editable

    def _edit(self, monster_id, age_turn):
        try:
            pm = MON.permonst(monster_id)
            if (pm.mflags1 & MON.M1_POIS) != 0:
                resistant = getattr(self, "_lore_poisonres", False)
                conveys = (getattr(pm, "mconveys", 0) & MR_POISON) != 0
                try:
                    strong = int(self.blstats.strength) >= min_str
                except Exception:
                    strong = False
                if resistant or (conveys and strong):
                    # bypass ONLY the poison rejection (the race==ORC path); keep all
                    # other AA safety checks by running its own routine as if orc.
                    _r = self.character.race
                    try:
                        self.character.race = Character.ORC
                        return _orig_edit(self, monster_id, age_turn)
                    finally:
                        self.character.race = _r
        except Exception:
            pass
        return _orig_edit(self, monster_id, age_turn)
    Agent._is_corpse_editable = _edit
    Agent._lore_poiswis = True
    return ["poison_wisdom (min_str=%d)" % min_str]


def apply_antistuck(panic_limit=4):
    """Breaks AA's Cyclic-Panic CRASH: AA's guard raises RuntimeError after 5 loop
    iterations with NO game turn advancing (agent.py:1546) -- the deep-run crash
    'Cyclic Panic: Monster on a next tile when moving'. We detect the same thing AA does
    -- a FROZEN game turn (blstats.time not advancing across consecutive panics = the
    strategy is truly stuck, no action completing) -- and BREAK OUT (a step in a free
    direction, else a search) at panic_limit=4, one before the guard trips at 5, so the
    breakout advances a turn and resets AA's inactivity counter.

    Keying on frozen TIME (not message or position) is what makes it precise: it fires
    ONLY during a real no-progress loop, never on transient panics where actions still
    land between them (those advance time -> counter resets). An earlier msg-based
    panic_limit=3 fired 8-24x/game and regressed depth 6.0->5.0 / Minetown 7->5 by
    derailing normal nav. Apply AFTER crash_recovery so it wraps it."""
    from autoascend.agent import Agent
    from autoascend.exceptions import AgentPanic
    if getattr(Agent, "_lore_antistuck", False):
        return ["antistuck (already applied)"]
    _orig = Agent.handle_exception
    _dirs = ["n", "s", "e", "w", "ne", "nw", "se", "sw"]

    def _breakout(self):
        c = self.__dict__.get("_lore_stuck_n", 0)
        for d in _dirs[c % 8:] + _dirs[:c % 8]:
            try:
                self.move(d); return True
            except Exception:
                continue
        try:
            self.search(1); return True
        except Exception:
            return False

    def handle(self, exc):
        if isinstance(exc, AgentPanic):
            # count CONSECUTIVE panics while the game turn is FROZEN -- the exact
            # condition AA's cyclic guard kills at 5. Time advancing between panics means
            # the char is still acting (normal play) -> reset, do not intervene.
            try:
                t = int(self.blstats.time)
            except Exception:
                t = None
            if t is not None and t == self.__dict__.get("_lore_stuck_time"):
                self.__dict__["_lore_stuck_n"] = self.__dict__.get("_lore_stuck_n", 0) + 1
            else:
                self.__dict__["_lore_stuck_time"] = t
                self.__dict__["_lore_stuck_n"] = 1
            if self.__dict__.get("_lore_stuck_n", 0) >= panic_limit:
                self.__dict__["_lore_stuck_n"] = 0
                _bump("antistuck_breakout")
                if _breakout(self):
                    return  # escaped the loop; swallow this panic
        return _orig(self, exc)

    Agent.handle_exception = handle
    Agent._lore_antistuck = True
    return ["antistuck (panic_limit=%d)" % panic_limit]


def apply_dive_when_stuck(search_cap=40):
    """TESTED DEAD-END (kept gated OFF for the record; do not retry this angle).

    Hypothesis: AA search-loops hunting a downstair and starves; make it descend when
    stuck. Reality (verified, counters telemetry): dive_descend fires ZERO times -- when
    AA is search-looping it is BECAUSE the downstair is not yet found, so there is never a
    reachable downstair to descend to. Both the bound-search (v1, livelocked) and the
    active-descend (v2, this code) variants are no-ops on the real starvers.

    The real starvation root is the FOOD ECONOMY, not navigation: a dwarven Valkyrie
    (Val-Dwa) cannot eat dwarf corpses in the dwarf-heavy Gnomish Mines (cannibalism gate,
    agent.py:1299-1310) and starves amid the corpses it kills. See the class A/B and
    [[aa-search-loop-starvation]].

    (Active-descend v2: hook Agent.search; when Hungry on an over-searched DoD/Mines level
    with a reachable downstair, go_to it and move('>'), else fall through to base search.
    Cannot livelock, but never triggers because the downstair is unfound when stuck.)"""
    from autoascend.agent import Agent
    from autoascend.glyph import Hunger
    from autoascend.level import Level
    from autoascend.exceptions import AgentPanic
    if getattr(Agent, "_lore_dive", False):
        return ["dive_when_stuck (already applied)"]
    _orig_search = Agent.search
    # DoD (hunt the Mines entrance) + Mines (hunt Minetown/mines-end): both descend to
    # progress. Sokoban ascends, so it is excluded.
    _BRANCHES = (Level.DUNGEONS_OF_DOOM, Level.GNOMISH_MINES)

    def _reachable_downstair(self):
        lvl = self.current_level()
        stairs = lvl.get_stairs(down=True)
        if not stairs:
            return None
        dis = self.bfs()
        best = None
        for (y, x) in stairs:
            if dis[y, x] != -1 and (best is None or dis[y, x] < best[0]):
                best = (dis[y, x], y, x)
        return (best[1], best[2]) if best else None

    def search(self, max_count=1):
        try:
            lvl = self.current_level()
            if (lvl.dungeon_number in _BRANCHES
                    and int(self.blstats.hunger_state) >= int(Hunger.HUNGRY)
                    and int(lvl.search_count.sum()) > search_cap):
                tgt = _reachable_downstair(self)
                if tgt is not None:
                    y, x = tgt
                    if (self.blstats.y, self.blstats.x) != (y, x):
                        self.go_to(y, x)
                    self.move('>')
                    _bump("dive_descend")
                    raise AgentPanic("dive descended (LORE)")  # abort stale strategy, re-plan
        except AgentPanic:
            raise
        except Exception:
            pass
        return _orig_search(self, max_count)

    Agent.search = search
    Agent._lore_dive = True
    return ["dive_when_stuck (active-descend, search_cap=%d)" % search_cap]


def apply_use_light():
    """AA has ZERO light-source handling (verified: no lamp/candle/lantern use; the
    is_light_level milestone is commented out). So it navigates the DARK Gnomish Mines
    blind -- downstairs in dark rooms stay invisible and it wall-search-loops, burning
    hunger to starvation. A veteran lights a lamp so dark rooms (and their stairs) become
    visible within the light radius (brass lantern r3, oil lamp r2). This hooks Agent.search
    -- the moment AA is lost in the dark is exactly when light pays off -- and, if the char
    holds an UNLIT lamp/lantern on a dark level, applies it (once; a lit lamp then stays on
    and illuminates as the char moves, this level and deeper). Candles are skipped (they
    need a candelabrum). If no light source or already lit, falls through to normal search
    (no behavior change) -- so it only ever helps."""
    from autoascend.agent import Agent
    from autoascend.item import flatten_items
    import nle.nethack as _nh
    if getattr(Agent, "_lore_uselight", False):
        return ["use_light (already applied)"]
    _orig_search = Agent.search

    def _unlit_light_source(self):
        for it in flatten_items(self.inventory.items):
            nm = str(it).lower()
            if ("lamp" in nm or "lantern" in nm) and "candle" not in nm \
                    and "(lit)" not in nm and "no oil" not in nm and "broken" not in nm:
                return it
        return None

    def search(self, max_count=1):
        try:
            lvl = self.current_level()
            lit = self.__dict__.setdefault("_lore_lit_levels", set())
            if lvl.key() not in lit and not lvl.is_light_level():
                src = _unlit_light_source(self)
                if src is not None:
                    lit.add(lvl.key())
                    with self.atom_operation():
                        src = self.inventory.move_to_inventory(src)
                        self.step(_nh.Command.APPLY)
                        self.type_text(self.inventory.items.get_letter(src))
                    _bump("use_light")
                    return  # let explore re-evaluate with the now-lit surroundings
        except Exception:
            pass
        return _orig_search(self, max_count)

    Agent.search = search
    Agent._lore_uselight = True
    return ["use_light"]


def apply_eat_fresh():
    """THE starvation fix (measured bug): AA converts only ~18% of its kills to food --
    130 kills, 24 eats, 12 faints in one game -- because its navigate-to-corpse eat is
    throttled (.every(5)) and sits below exploration, so it wanders off (search-loop) and
    the fresh corpses rot past AA's 50-turn window (rej_rot 43) before it eats them. An
    expert eats the corpse of what it kills, promptly; you only starve by not eating.

    Fix: add a HIGH-priority preempt to global_strategy -- whenever the char is not
    Satiated AND a reachable eatable corpse exists, go eat it NOW (no throttle), before
    resuming exploration. It self-limits: once Satiated the condition is false and normal
    play resumes. This is the expert food loop; measured against KB wisdom (never starve),
    not depth. No class dependency (any class was starving the same way)."""
    from autoascend import global_logic as _gl
    from autoascend.strategy import Strategy
    from autoascend.glyph import Hunger
    if getattr(_gl.GlobalLogic, "_lore_eatfresh", False):
        return ["eat_fresh (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        agent = self.agent

        def not_satiated():
            try:
                return int(agent.blstats.hunger_state) >= int(Hunger.NOT_HUNGRY)
            except Exception:
                return False

        def eat_now():
            _bump("eat_fresh_fire")
            return agent.eat_corpses_from_ground(only_below_me=False)

        # top-priority: eat any reachable eatable corpse the moment we're not Satiated
        eat = Strategy(lambda: eat_now().strategy()).condition(not_satiated)
        return _orig_gs(self).preempt(agent, [eat])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_eatfresh = True
    return ["eat_fresh"]


def apply_eat_smart(radius=4):
    """KB-correct food loop, tuned from apply_eat_fresh. eat_fresh cut starvation but fired
    3000-15000x/game and TANKED the veteran's-check (Sokoban 4->0, Excalibur 6->2) by
    navigating to fetch EVERY reachable corpse whenever merely not-Satiated (the normal
    150-999 nutrition state) -- obsessive eating that derails the run. Expert behavior:
    eat the fresh kill BELOW you promptly whenever not Satiated (cheap, NO navigation, so
    your own kill never rots past the 50-turn window) but only NAVIGATE to fetch a distant
    corpse when actually HUNGRY (getting low). Prevents starvation without the derailment."""
    from autoascend import global_logic as _gl
    from autoascend.strategy import Strategy
    from autoascend.glyph import Hunger
    if getattr(_gl.GlobalLogic, "_lore_eatsmart", False):
        return ["eat_smart (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        agent = self.agent

        def nearest_corpse_dist():
            # bfs distance to the nearest reachable editable corpse (your fresh kills
            # land adjacent, dist 1-3), or None. This is how we tell a nearby kill from
            # a distant corpse we should NOT path across the level for.
            try:
                level = agent.current_level()
                cands = []
                for (y, x), cm in level.corpses_to_eat.items():
                    if level.shop[y, x]:
                        continue
                    for mid, age in cm.items():
                        if agent._is_corpse_editable(mid, age):
                            cands.append((y, x))
                            break
                if not cands:
                    return None
                dis = agent.bfs()
                ds = [dis[y, x] for (y, x) in cands if dis[y, x] != -1]
                return min(ds) if ds else None
            except Exception:
                return None

        def should_eat():
            try:
                h = int(agent.blstats.hunger_state)
            except Exception:
                return False
            if h < int(Hunger.NOT_HUNGRY):   # Satiated -> stop
                return False
            d = nearest_corpse_dist()
            if d is None:
                return False
            if h >= int(Hunger.HUNGRY):      # actually Hungry -> eat nearest at any range
                _bump("eat_smart_hungry")
                return True
            # merely not-Satiated -> only eat a NEARBY corpse (your fresh kill), never
            # path across the level for distant corpses (that's what derailed eat_fresh).
            near = d <= radius
            if near:
                _bump("eat_smart_kill")
            return near

        eat = Strategy(lambda: agent.eat_corpses_from_ground(only_below_me=False).strategy()) \
            .condition(should_eat)
        return _orig_gs(self).preempt(agent, [eat])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_eatsmart = True
    return ["eat_smart"]


def apply_wear_body_upgrade():
    """Foundations AC fix. The now-fed char dies to TRIVIAL monsters at AC 0 (measured:
    8/15 combat deaths at AC 0, killed by fox/jackal/little dog). AA wears its best armor
    but only UNCURSED/BLESSED (get_best_armorset allow_unknown_status=False), so a found
    dwarvish mithril-coat (AC 6, dropped by Mines dwarves -- the biggest early AC jump for
    a dwarf) stays UNWORN until BUC-identified at an altar it may never reach. KB: just
    wear a found body-armor upgrade -- body armor has no trap items (unlike a helm of
    opposite alignment), and even a cursed mithril-coat is a big AC win you keep. Allow
    unknown-BUC for the SUIT slot ONLY (all other slots stay BUC-safe), and only when it is
    a real AC upgrade over the known-safe best."""
    from autoascend.item import inventory as _inv
    from autoascend import objects as O
    Inv = _inv.Inventory
    if getattr(Inv, "_lore_wearbody", False):
        return ["wear_body_upgrade (already applied)"]
    _orig = Inv.get_best_armorset

    def patched(self, items=None, *, return_ac=False, allow_unknown_status=False):
        known_items, known_ac = _orig(self, items, return_ac=True,
                                      allow_unknown_status=allow_unknown_status)
        try:
            unk_items, unk_ac = _orig(self, items, return_ac=True, allow_unknown_status=True)
            s = O.ARM_SUIT
            # take the unknown-allowed pick for the SUIT slot only if it is a real upgrade
            # (lower AC = better). Other slots keep the BUC-safe choice -> no helm trap.
            if unk_ac[s] is not None and (known_ac[s] is None or unk_ac[s] < known_ac[s]):
                known_items[s] = unk_items[s]
                known_ac[s] = unk_ac[s]
                _bump("wear_body_upgrade")
        except Exception:
            pass
        if return_ac:
            return known_items, known_ac
        return known_items

    Inv.get_best_armorset = patched
    Inv._lore_wearbody = True
    return ["wear_body_upgrade (suit-slot unknown-BUC)"]


def apply_noop_preempt():
    """DIAGNOSTIC (not a real lever): wrap global_strategy with a preempt that does NOTHING
    (always yields False), exactly like apply_eat_fresh/apply_eat_smart wrap it, but with no
    eating. If this ALONE tanks reached-Sokoban toward 0 (like both eat levers do at n=24),
    the derailment is a STRUCTURAL bug in wrapping global_strategy with .preempt(), not the
    eating logic. If Sokoban stays ~native, the eating is the cause. Decisive test."""
    from autoascend import global_logic as _gl
    from autoascend.strategy import Strategy
    if getattr(_gl.GlobalLogic, "_lore_noop", False):
        return ["noop_preempt (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        agent = self.agent

        def _never():
            yield False

        noop = Strategy(_never)
        return _orig_gs(self).preempt(agent, [noop])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_noop = True
    return ["noop_preempt (diagnostic)"]


def apply_sokoban_first():
    """Into-Sokoban-strong lever (proven-motivated). AA's Milestone order is
    Mines(2)->Minetown(3)->SOKOBAN(4), so the now-FED char (eat fix) bogs in the Mines and
    dies to combat before the Sokoban milestone -- reached-Sokoban 5->0-1 under any food
    fix, and it is NOT eating diversion (radius=1 and no-op-wrap A/Bs proved that). Do
    SOKOBAN FIRST: a safe deterministic branch with a top prize (bag of holding / amulet of
    reflection), done early with a fed char = a strong entry, and it sidesteps the Mines
    combat that is killing the fed char.

    Reorder the milestone PROGRESSION via a property that remaps '+1' advancement, WITHOUT
    editing AA's frozen source (verified: all gates are name-based, nothing keys on absolute
    milestone values, so the shared source and the concurrent agent are untouched)."""
    from autoascend.global_logic import GlobalLogic, Milestone as M
    if getattr(GlobalLogic, "_lore_sokofirst", False):
        return ["sokoban_first (already applied)"]
    NEXT = {
        M.BE_ON_FIRST_LEVEL: M.FIND_SOKOBAN,
        M.FIND_SOKOBAN: M.SOLVE_SOKOBAN,
        M.SOLVE_SOKOBAN: M.FIND_GNOMISH_MINES,
        M.FIND_GNOMISH_MINES: M.FIND_MINETOWN,
        M.FIND_MINETOWN: M.FIND_MINES_END,
        M.FIND_MINES_END: M.GO_DOWN,
    }

    def _get(self):
        return self.__dict__.get("_lore_ms", M(1))

    def _set(self, value):
        cur = self.__dict__.get("_lore_ms")
        try:
            naive = M(int(cur) + 1) if cur is not None else None
        except Exception:
            naive = None
        # a '+1' advancement from cur -> remap to the Sokoban-first successor
        if cur is not None and value == naive and cur in NEXT:
            self.__dict__["_lore_ms"] = NEXT[cur]
            _bump("sokoban_first_advance")
        else:
            self.__dict__["_lore_ms"] = value

    GlobalLogic.milestone = property(_get, _set)
    GlobalLogic._lore_sokofirst = True
    return ["sokoban_first (milestone remap)"]


def apply_elbereth_emergency():
    """Combat-survival fix (the confirmed frontier: fed char dies to trivial monsters at low
    HP/AC). AA's emergency_strategy has the ELBERETH low-HP escape COMMENTED OUT (agent.py:
    1451-1459), so a low-HP char with no healing potion and prayer on cooldown -- the common
    early case -- has NO escape and just dies. Elbereth engraved in the dust (free, instant)
    scares off almost every early monster (fox/jackal/gnome/...) -- THE classic KB survival
    tool. Re-enable it: at low HP, engrave 'Elbereth' (before burning prayer) and turtle
    briefly to regen, breaking out if the engraving is scuffed (attacked by an ignorer) or
    HP recovers. Replaces emergency_strategy with the original logic + Elbereth restored."""
    from autoascend.agent import Agent
    from autoascend.strategy import Strategy
    from autoascend.glyph import Hunger
    import autoascend.agent as _ag
    import nle.nethack as nh
    flatten_items = _ag.flatten_items
    if getattr(Agent, "_lore_elbemerg", False):
        return ["elbereth_emergency (already applied)"]

    def _eng(self):
        return (self.inventory.engraving_below_me or "").lower()

    @Strategy.wrap
    def emergency_strategy(self):
        bl = self.blstats
        low_hp = bl.hitpoints < 1 / 3 * bl.max_hitpoints or bl.hitpoints < 8
        # 1) heal potion (original)
        heal = [it for it in flatten_items(self.inventory.items) if it.is_unambiguous()
                and it.category == nh.POTION_CLASS
                and it.object.name in ['healing', 'extra healing', 'full healing']]
        if low_hp and heal:
            yield True
            self.inventory.quaff(heal[0])
            return
        # 2) ELBERETH (re-enabled) -- free instant escape, before spending prayer
        try:
            if low_hp and _eng(self) != 'elbereth' and self.can_engrave():
                yield True
                _bump("elbereth_emergency")
                self.engrave("Elbereth")
                for _ in range(6):
                    if _eng(self) != 'elbereth':
                        break
                    if self.blstats.hitpoints >= self.blstats.max_hitpoints:
                        break
                    self.direction('.')
                return
        except Exception:
            pass
        # 3) fruit juice for fainting (original)
        juice = [it for it in flatten_items(self.inventory.items) if it.is_unambiguous()
                 and it.category == nh.POTION_CLASS and it.object.name in ['fruit juice']]
        if juice and bl.hunger_state >= Hunger.FAINTING:
            yield True
            self.inventory.quaff(juice[0])
            return
        # 4) prayer (original)
        if ((self.is_safe_to_pray(500) and
             (bl.hitpoints < 1 / (5 if bl.experience_level < 6 else 6) * bl.max_hitpoints
              or bl.hitpoints < 6))
                or (self.is_safe_to_pray(400) and bl.hunger_state >= Hunger.FAINTING)):
            yield True
            self.pray()
            return
        yield False

    Agent.emergency_strategy = emergency_strategy
    Agent._lore_elbemerg = True
    return ["elbereth_emergency"]


def apply_combat_hp_discipline(crit_frac=0.30, crit_abs=8, boost=60):
    """THE combat-wall fix, in-flow (not a preempt -- preempts hurt progression). AA's fight
    heuristic already CAN Elbereth (fight_heur.elbereth_action, HP<30) but the option's
    priority (~+5) usually loses to melee (fight_heur.py:225/244), so at low HP AA keeps
    attacking a 'killable' monster and dies at ~1 HP if it doesn't kill first -- the observed
    'dies to a fox at 1 HP even holding Excalibur'. When HP is CRITICALLY low, boost the
    Elbereth/disengage priority so it BEATS melee: the char engraves + waits (regens) instead
    of trading to death. A veteran disengages when low; this makes AA do the same, in its own
    combat decision, using its own Elbereth mechanism."""
    from autoascend.combat import fight_heur as _fh
    if getattr(_fh, "_lore_hpdisc", False):
        return ["combat_hp_discipline (already applied)"]
    _orig_elb = _fh.elbereth_action

    def elbereth_action(agent, monsters):
        res = _orig_elb(agent, monsters)
        try:
            bl = agent.blstats
            if res and bl.hitpoints < max(crit_abs, crit_frac * bl.max_hitpoints):
                pri, act = res[0]
                _bump("hp_discipline_boost")
                return [(pri + boost, act)]
        except Exception:
            pass
        return res

    _fh.elbereth_action = elbereth_action
    _fh._lore_hpdisc = True
    return ["combat_hp_discipline (crit_frac=%.2f, boost=%d)" % (crit_frac, boost)]
