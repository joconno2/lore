"""Large-scale behavioral profile of base AutoAscend. One full real game ->
rich record of WHAT it did and WHERE it fell short, for a macro-strategy gap
analysis vs expert play. Captures: outcome, dungeon/branch coverage, depth+XL
trajectory (dawdle vs dive), time-per-level, resource economy (food/prayer/HP),
key-item acquisition, death cause + whether fighting at death, and AA's own
internal event counters. Designed to aggregate over hundreds of seeds."""
import sys, json, gym, nle, time, os
seed = int(sys.argv[1]); OUT = sys.argv[2]

if os.environ.get("LORE_MACRO") in ("mock", "llm"):
    import lore_patches
    lore_patches.apply_macro_director(mock=os.environ.get("LORE_MACRO") == "mock")
elif os.environ.get("LORE_UNSTICK") == "1":
    import lore_patches
    lore_patches.apply_unstick_dl1()
elif os.environ.get("LORE_UNSTICK_LLM") in ("1", "mock"):
    import lore_patches
    lore_patches.apply_unstick_llm(mock=os.environ.get("LORE_UNSTICK_LLM") == "mock")
if os.environ.get("LORE_DGATE") in ("1", "mock", "llm"):
    # dive-readiness gate: hold '>' descent (consolidate XP/gear) until strong
    # enough for the depth. Composes ON TOP of the macro director -- macro sets
    # the deep objective, the gate paces the actual descent to cut the combat
    # deaths from rushing under-leveled. mock=fixed rule; llm=oracle judges.
    import lore_patches
    lore_patches.apply_descent_gate(mock=os.environ.get("LORE_DGATE") != "llm")
if os.environ.get("LORE_CRASHREC") == "1":
    import lore_patches
    lore_patches.apply_crash_recovery()
if os.environ.get("LORE_SOKOPATCH") == "1":
    import lore_patches
    lore_patches.apply()   # route Sokoban solver desync -> graceful abandon (survive past)
if os.environ.get("LORE_SOKOFIX") == "1":
    import lore_patches
    lore_patches.apply_sokoban_fix()   # structural: strip 4-col map indent (unblocks the solve)
if os.environ.get("LORE_ELBFIX2") == "1":
    import elbereth_fix2
    elbereth_fix2.apply()
if os.environ.get("LORE_EMERG") == "1":
    import emergency_boost
    emergency_boost.apply()
if os.environ.get("LORE_ELBFIX") == "1":
    import elbereth_fix
    elbereth_fix.apply()
if os.environ.get("LORE_SURV") in ("1", "mock", "llm"):
    import lore_patches
    lore_patches.apply_survival_oracle(mock=os.environ.get("LORE_SURV") != "llm")
if os.environ.get("LORE_CRVETO") in ("1", "mock", "llm"):
    # crash_recovery + knowledge-gated instadeath veto (petrification etc.) --
    # the two things that kill the high-score TAIL. veto isolated on top of CR.
    import lore_patches
    lore_patches.apply_crash_recovery()
    lore_patches.apply_oracle_veto(mock=os.environ.get("LORE_CRVETO") != "llm")
if os.environ.get("LORE_FOOD") in ("1", "mock", "llm"):
    # opportunistic food economy -- cut the ~27% starvation deaths (proper-descent
    # metric = depth, not score, so a score-costing food fix is fine if it survives).
    import lore_patches
    lore_patches.apply_food_oracle(mock=os.environ.get("LORE_FOOD") != "llm")
if os.environ.get("LORE_ANTISTARV") == "1":
    # emergency at WEAK (before FAINTING): quaff fruit juice / pray-for-food when
    # safe-to-pray -> refills nutrition. Targets the ~25-30% starvation deaths that
    # persist across roles (a food-SUPPLY problem, per FIRST_ASCENSION_PLAYBOOK).
    import lore_patches
    lore_patches.apply_anti_starvation()
if os.environ.get("LORE_NOMELEE") == "1":
    # instadeath-avoidance (playbook s4): heatmap-repel never-melee monsters
    # (floating eye -> paralysis, cockatrice -> petrify, gas spore -> explode).
    # Targets the floating-eye paralysis deaths that appear once the char survives
    # long enough to reach them.
    import lore_patches
    lore_patches.apply_petrifier_avoidance()
if os.environ.get("LORE_POISONWIS") == "1":
    # KB wisdom: complete AA's '# TODO: read intrinsics' -- eat poison-conferring
    # corpses to GAIN poison res (strong Valk absorbs the drain), and once resistant
    # eat poisonous corpses as safe food (cuts starvation). Targets poison-res 40% +
    # starvation ~40% both.
    import lore_patches
    lore_patches.apply_poison_wisdom()
if os.environ.get("LORE_ANTISTUCK") == "1":
    # the #1 turn-bloat/starvation cause: AA panic-LOOPS on an unreachable nav target
    # (500-1600 panics at one tile). Break out of the loop instead of retrying to death.
    import lore_patches
    lore_patches.apply_antistuck()
if os.environ.get("LORE_DIVE") == "1":
    # traced starvation root: AA search-loops hunting the Mines entrance, fixating on one
    # level. Bound the search under starvation pressure so AA's own nav moves on / descends.
    import lore_patches
    lore_patches.apply_dive_when_stuck()
if os.environ.get("LORE_LIGHT") == "1":
    # AA has zero light-source handling -> navigates the dark Mines blind -> search-loops
    # to starvation. Apply a held lamp/lantern on dark levels so stairs become visible.
    import lore_patches
    lore_patches.apply_use_light()
if os.environ.get("LORE_EATFRESH") == "1":
    # THE starvation fix: AA eats only ~18% of its kills (throttled/deprioritized eat ->
    # corpses rot). Eat any reachable eatable corpse promptly whenever not Satiated.
    import lore_patches
    lore_patches.apply_eat_fresh()
if os.environ.get("LORE_EATSMART") == "1":
    # tuned eat_fresh: eat the kill BELOW you when not Satiated (no rot, no nav), but only
    # NAVIGATE to fetch when actually Hungry -- fixes starvation without derailing Sokoban/Excalibur.
    import lore_patches
    lore_patches.apply_eat_smart(radius=int(os.environ.get("LORE_EATRADIUS", "1")))
if os.environ.get("LORE_WEARBODY") == "1":
    # AC foundation: wear a found dwarvish mithril-coat (biggest early AC jump for a dwarf)
    # even if BUC-unknown -- suit slot only, KB-safe. Fed char dies to trivial monsters at AC 0.
    import lore_patches
    lore_patches.apply_wear_body_upgrade()
if os.environ.get("LORE_NOOP") == "1":
    import lore_patches
    lore_patches.apply_noop_preempt()   # diagnostic: does wrapping global_strategy alone derail?
if os.environ.get("LORE_ELBEMERG") == "1":
    # combat-survival: re-enable AA's commented-out Elbereth low-HP escape -- the char dies to
    # trivial monsters at low HP with no heal/prayer; Elbereth (free, instant) scares them off.
    import lore_patches
    lore_patches.apply_elbereth_emergency()
if os.environ.get("LORE_EXCAL") == "1":
    # kit foundation (concurrent agent's excalibur_fix.py): dip for Excalibur at XL5+ unthrottled
    # -> 8%->58%. Excalibur ends early fights fast -> helps the combat-survival wall.
    import excalibur_fix
    excalibur_fix.apply()
if os.environ.get("LORE_HPDISC") == "1":
    # THE combat-wall fix (in-flow, not a preempt): at critically low HP, boost the Elbereth
    # disengage priority so it BEATS melee. Standalone module (avoids shared-file collision).
    import hp_discipline
    hp_discipline.apply()
if os.environ.get("LORE_SOKOFIRST") == "1":
    # into-Sokoban-strong: do Sokoban BEFORE the deep Mines (the fed char bogs in the Mines
    # and dies before the Sokoban milestone). Milestone-progression remap, no AA source edit.
    import lore_patches
    lore_patches.apply_sokoban_first()
if os.environ.get("LORE_FULL") == "1":
    # full stack, perfect-knowledge where applicable: structural robustness +
    # food-aware unstick + pro-survival disengage. The combined ceiling test.
    import lore_patches
    lore_patches.apply_crash_recovery()
    lore_patches.apply_unstick_dl1()
    lore_patches.apply_survival_oracle(mock=True)

# obs decode robustness (always on): clip >127 bytes at the single entry point so
# no bytes.decode() ever crashes the agent (the 'utf-8' Cyclic Panic). Pure safety.
try:
    import lore_patches as _lp0
    _lp0.apply_obs_sanitize()
except Exception:
    pass

from autoascend.agent import Agent as _Ag
_orig_pray = _Ag.pray
_PRAY = {"n": 0, "turns": []}
def _cpray(self):
    _PRAY["n"] += 1
    try: _PRAY["turns"].append(int(self.blstats.time))
    except Exception: pass
    return _orig_pray(self)
_Ag.pray = _cpray

# LORE_ROLE as a full character spec (e.g. "Val-Dwa-Fem-Law") is the legitimate
# character-select: NetHackChallenge honors `character=` and keeps the full 113-action
# space AA needs (verified). This is not a cheat and not start-scumming. A bare role
# name (e.g. "valkyrie") falls back to the older reseed-until-role method below.
_role = os.environ.get("LORE_ROLE", "")
_char = _role if "-" in _role else "@"
_kw = {"character": _char}
if os.environ.get("LORE_NPT") == "1": _kw["no_progress_timeout"] = 1000
env = gym.make("NetHackChallenge-v0", **_kw)
try: env.seed(seed, seed)
except Exception: pass
if _role and "-" not in _role:
    _want=_role.lower()
    import nle.nethack as _nh
    from autoascend import agent as _al
    _s2=seed
    for _ in range(300):
        env.seed(_s2,_s2); _o=env.reset()
        _bl=_al.BLStats(*_o["blstats"]); _g=_o["glyphs"][_bl.y,_bl.x]
        try: _mn=_nh.permonst(_nh.glyph_to_mon(_g)).mname.lower()
        except Exception: _mn=""
        if _want in _mn: break
        _s2+=10**9
    env.seed(_s2,_s2)

_MSGS, _TRAJ = [], []
_max_depth = [1]
# KB-wisdom markers (the veteran's-check, not depth): poison res + key intrinsics
# acquired, best AC reached, when the char left DL1 (over-farming proxy).
_ac_min = [99]; _ac_last = [None]; _intr = set(); _dl1exit = [0]; _gold = [0]
import collections as _col
import nle.nethack as _nhg
_DLOG = _col.deque(maxlen=50)   # death forensics: the last ~50 turns (t,dep,hp,mhp,ac,adj_mons,action,msg)
def _adj_mons(o, y, x):
    try:
        g = o["glyphs"]; c = 0
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if (dy or dx) and 0 <= y + dy < g.shape[0] and 0 <= x + dx < g.shape[1]:
                    if _nhg.glyph_is_monster(int(g[y + dy, x + dx])): c += 1
        return c
    except Exception:
        return -1
# TURN CAP: anti-starvation etc. make the char survive very long -> games exceed
# the wall-clock docker timeout and write NO json (lost data). Cap turns so every
# game ENDS and records; a capped game = "survived to the cap at DL X" (a GOOD
# outcome, not a death). Off (0) = uncapped.
_CAP = int(os.environ.get("LORE_MAXTURN", "0") or 0)
_orig = env.step
def _hook(a):
    r = _orig(a)
    try:
        o = r[0]
        m = bytes(o["message"]).decode("latin1").strip("\x00").strip()
        if m and (not _MSGS or _MSGS[-1] != m):
            _MSGS.append(m)
            if len(_MSGS) > 25: _MSGS.pop(0)
        bl = o["blstats"]
        t, dep, hp, mhp, xl, hung = int(bl[20]), int(bl[12]), int(bl[10]), int(bl[11]), int(bl[18]), int(bl[21])
        if dep > _max_depth[0]: _max_depth[0] = dep
        try:
            _ac = int(bl[16])
            if hp > 0:            # the death-step observation resets AC to 0; only track while alive
                _ac_last[0] = _ac
                if _ac < _ac_min[0]: _ac_min[0] = _ac
        except Exception: pass
        if dep > 1 and _dl1exit[0] == 0: _dl1exit[0] = t
        try:
            if hp > 0: _gold[0] = int(bl[13])   # blstats[13] = gold; was never captured (false 0)
        except Exception: pass
        _ml = m.lower()
        for _ph, _in in (("feel healthy", "poison"), ("especially healthy", "poison"),
                         ("momentary chill", "fire"), ("full of hot air", "cold"),
                         ("wide awake", "sleep"), ("strange mental acuity", "telepathy")):
            if _ph in _ml: _intr.add(_in)
        if _CAP and t > _CAP:
            raise KeyboardInterrupt("turn_cap")
        if not _TRAJ or t - _TRAJ[-1][0] >= 250:
            _TRAJ.append((t, dep, xl, round(hp / max(1, mhp), 2), hung, _ac_last[0]))
        # death forensics: fine-grained last-N-turns log (only record on a new game-turn to stay compact)
        if hp > 0 and (not _DLOG or _DLOG[-1][0] != t):
            _DLOG.append((t, dep, hp, mhp, _ac_last[0], _adj_mons(o, int(bl[1]), int(bl[0])),
                          int(a) if a is not None else -1, m[:38]))
    except Exception: pass
    return r
env.step = _hook

w = __import__("autoascend.env_wrapper", fromlist=["EnvWrapper"]).EnvWrapper(
    env, agent_args=dict(panic_on_errors=False, verbose=False))
t0 = time.time()
try: w.main()
except BaseException as e: w.end_reason = repr(e)[:90]
s = w.get_summary()
ag = w.agent
end = str(s.get("end_reason") or w.__dict__.get("end_reason") or "")
low = end.lower()

killer = ""
if "killed by" in low:
    killer = end[low.find("killed by") + 10:].split(",")[0].split(".")[0].strip()
def cat():
    e = low + " " + " ".join(_MSGS[-6:]).lower()
    if "turn_cap" in low or "keyboardinterrupt" in low: return "survived_cap"
    if "lack of food" in e or "starv" in e or ("faint" in e and "food" in e): return "starvation"
    if "turn to stone" in e or "petrif" in e: return "petrification"
    if "frozen" in e or "paralys" in e: return "paralysis"
    if "drown" in e: return "drowning"
    if "while praying" in e or "smote" in e or "wrath" in e: return "prayer"
    if "killed by" in low or "you die" in low: return "combat"
    if "assert" in low or "panic" in low or "recursion" in low or "runtime" in low: return "crash"
    return "other"

# dungeon/branch coverage from visited levels
DNAMES = {0: "DoD", 2: "Mines", 3: "Quest", 4: "Sokoban"}
branches = {}
try:
    for (dnum, lnum) in ag.levels.keys():
        branches.setdefault(DNAMES.get(dnum, "d%d" % dnum), []).append(lnum)
    branches = {k: {"levels": sorted(v), "max": max(v)} for k, v in branches.items()}
except Exception:
    branches = {}

# key items at death
keyitems = []
try:
    from autoascend.item import flatten_items as _fi
    for it in _fi(ag.inventory.items):
        nm = str(it).lower()
        for tag in ("reflection", "wand of wishing", "excalibur", "magic marker",
                    "bag of holding", "magic lamp", "unicorn horn", "speed boots",
                    "dragon scale", "ring of free action", "amulet of life",
                    # kit body/AC + luck pieces the audit checks (were never captured -> false 0%)
                    "mithril", "luckstone", "crystal plate", "gray dragon scale",
                    "silver dragon scale", "cloak of magic resistance", "cloak of protection",
                    "elven mithril"):
            if tag in nm: keyitems.append(tag)
except Exception:
    pass

# KIT SNAPSHOT at death: what is actually WORN/WIELDED. worn-vs-carried was untracked, so we could
# not tell whether the char sits on armor it never wears -- the exact question ad-hoc stats can't answer.
# Also list carried-but-unworn armor (a wearing bug) and each worn piece's enchantment.
kit = {}
try:
    import nle.nethack as _nh
    from autoascend.item import flatten_items as _fi2
    ii = ag.inventory.items
    worn = {}
    for slot in ("suit", "cloak", "helm", "gloves", "boots", "shirt", "off_hand"):
        it = getattr(ii, slot, None)
        if it is not None:
            worn[slot] = str(it)[:44]
    mh = getattr(ii, "main_hand", None)
    kit["worn"] = worn
    kit["wielded"] = (str(mh)[:44] if mh is not None else None)
    kit["unworn_armor"] = [str(it)[:44] for it in _fi2(ii)
                           if getattr(it, "category", None) == _nh.ARMOR_CLASS and not it.equipped]
except Exception:
    pass

# PREP/RESOURCES at death: the escape/heal/offense consumables a veteran carries and uses. Untracked
# before -> could not tell if the char dies WITH an unused healing potion / escape wand (usage bug) or
# WITHOUT one (prep gap). Log the full non-armor inventory by category.
inv = {}
try:
    import nle.nethack as _nhi
    from autoascend.item import flatten_items as _fi3
    _CATS = {_nhi.POTION_CLASS: "potions", _nhi.SCROLL_CLASS: "scrolls", _nhi.WAND_CLASS: "wands",
             _nhi.RING_CLASS: "rings", _nhi.AMULET_CLASS: "amulets", _nhi.TOOL_CLASS: "tools",
             _nhi.SPBOOK_CLASS: "spellbooks", _nhi.FOOD_CLASS: "food"}
    for it in _fi3(ag.inventory.items):
        c = _CATS.get(getattr(it, "category", None))
        if c:
            inv.setdefault(c, []).append(str(it)[:40])
except Exception:
    pass

fighting = any(any(v in m.lower() for v in ("hits", "bites", "you hit", "swings", "casts", "you miss"))
               for m in _MSGS[-4:])
try: stats = s.get  # already merged stats_dict in summary
except Exception: stats = lambda k, d=None: d

rec = {"seed": seed, "score": s.get("score"), "turns": s.get("turns"),
       "max_depth": _max_depth[0], "xl": s.get("experience_level"),
       "milestone": str(s.get("milestone")), "death_cat": cat(), "killer": killer,
       "fighting_at_death": fighting, "branches": branches,
       "did_mines": "Mines" in branches, "did_sokoban": "Sokoban" in branches,
       "did_quest": "Quest" in branches,
       # PHYSICAL Minetown reach (global_logic sets minetown_level only on arrival)
       # -- the ladder's milestone-based proxy is contaminated by the macro
       # director setting FIND_SOKOBAN as an objective, so capture the real thing.
       "did_minetown": bool(getattr(getattr(ag, "global_logic", None), "minetown_level", None)),
       "sokoban_dropped": s.get("sokoban_dropped"), "elbereth": s.get("elbereth_write"),
       "agent_panic": s.get("agent_panic"), "prayers": _PRAY["n"],
       "key_items": sorted(set(keyitems)), "gold_last": _gold[0],
       "max_turns_on_position": s.get("max_turns_on_position"),
       # KB-wisdom scorecard (veteran's-check, not depth):
       "poison_res": ("poison" in _intr), "intrinsics": sorted(_intr),
       "ac_best": (None if _ac_min[0] == 99 else _ac_min[0]), "ac_death": _ac_last[0], "kit": kit,
       "inv": inv, "death_log": list(_DLOG),
       "dl1_exit_turn": _dl1exit[0],
       "angered_peaceful": any(k in low for k in ("watch", "shopkeeper", "kops", "guard", "the peaceful", " murder")),
       "traj": _TRAJ, "end_reason": end[:120], "msgs_tail": " || ".join(_MSGS[-5:])[:250],
       "t": round(time.time() - t0)}
try:
    import lore_patches as _lp
    rec["counters"] = dict(_lp.COUNTERS)
except Exception:
    pass
json.dump(rec, open(OUT, "w"), default=str)
print("DONE", flush=True)
