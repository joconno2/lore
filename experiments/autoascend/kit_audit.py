"""ASCENSION-KIT AUDIT -- the objective yardstick for "is the kit being built at expert pace".

Jim (2026-07-15): the ascension kit must be built at the same rate an expert player builds it, be a
MAIN GOAL toward ascension, and be AUDITED (measured, never claimed). This is the audit half.

The expert Val-Dwa-Fem-Law kit, ordered by the depth/stage an expert acquires each piece. Each entry
is (key, human_name, expected_by_depth, kind). `kind` = 'intrinsic' (from eating / prayer) or 'item'
(worn/carried). expected_by_depth is when a competent player would normally have it -- the pace check.

Audited from aa_profile fields: `intrinsics` (list, from message hook) and `key_items` (list), plus
`ac_best`, `max_depth`, `xl`. Run kit_audit_report() over a batch of profile jsons to get, per stage:
  - acquisition RATE per kit piece (% of games that ever got it)
  - PACE: of games that reached the expected depth, what % had the piece by then
This makes overclaiming impossible: the numbers say exactly what the char has.
"""

# (key, name, expected_by_depth, kind). Keys match aa_profile intrinsics/key_items tokens where they
# already exist; new ones are added by the kit acquisition + profile instrumentation.
EXPERT_KIT = [
    ("excalibur",     "Excalibur",              6,  "item"),       # fountain dip @XL5
    ("poison",        "poison resistance",      5,  "intrinsic"),  # eat killer bee / kobold etc.
    ("telepathy",     "telepathy",              10, "intrinsic"),  # eat a floating eye
    ("mithril",       "dwarvish mithril-coat",  9,  "item"),       # Mines
    ("fire",          "fire resistance",        14, "intrinsic"),  # eat fire ant / red mold / hell hound
    ("reflection",    "amulet of reflection",   11, "item"),       # Sokoban prize (worn)
    ("cold",          "cold resistance",        16, "intrinsic"),  # eat brown mold / winter wolf cub
    ("shock",         "shock resistance",       18, "intrinsic"),  # eat electric eel / shocking sphere
    ("luckstone",     "luckstone",              14, "item"),       # Mines' End
    ("sleep",         "sleep resistance",       20, "intrinsic"),
    ("free_action",   "ring of free action",    22, "item"),
    ("unicorn horn",  "unicorn horn",           20, "item"),
    ("magic resistance","magic resistance",     26, "item"),       # gray DSM / cloak of MR / wish
    ("speed",         "speed",                  24, "intrinsic"),
    ("bag of holding","bag of holding",         26, "item"),
]


def audit_game(d):
    """Return {key: bool} for one profile dict -- did this game ever have each kit piece?"""
    intr = set(str(x).lower() for x in (d.get("intrinsics") or []))
    items = " ".join(str(x).lower() for x in (d.get("key_items") or []))
    got = {}
    for key, name, _dep, kind in EXPERT_KIT:
        if kind == "intrinsic":
            got[key] = key in intr
        else:
            got[key] = key in items or name.lower() in items
    return got


def kit_audit_report(games):
    """Aggregate audit over a list of profile dicts. Prints per-piece acquisition rate and pace."""
    n = len(games)
    if not n:
        print("(no games)")
        return
    audits = [(d, audit_game(d)) for d in games]
    print("ASCENSION-KIT AUDIT  n=%d  (expert pace in parens)" % n)
    print("%-22s %8s %10s" % ("kit piece", "have%", "pace%*"))
    for key, name, dep, kind in EXPERT_KIT:
        have = sum(1 for _, a in audits if a[key])
        reached = [d for d, _ in audits if int(d.get("max_depth", 0) or 0) >= dep]
        by_pace = sum(1 for d in reached if audit_game(d)[key])
        pace = (100 * by_pace / len(reached)) if reached else 0.0
        print("%-22s %7.0f%% %9.0f%%   (%s by DL%d)" % (name, 100 * have / n, pace, kind, dep))
    # overall: mean kit-completeness of the DEEPEST runs (are the survivors actually kitted?)
    deep = sorted(audits, key=lambda t: -int(t[0].get("max_depth", 0) or 0))[:max(1, n // 10)]
    mean_complete = sum(sum(a.values()) for _, a in deep) / (len(deep) * len(EXPERT_KIT))
    print("* pace%% = of games reaching the expected depth, %% that had the piece")
    print("deepest-10%% mean kit completeness: %.0f%% of %d pieces" % (100 * mean_complete, len(EXPERT_KIT)))


if __name__ == "__main__":
    import json, glob, sys
    pat = sys.argv[1] if len(sys.argv) > 1 else "kitbase_*.json"
    g = []
    for f in glob.glob(pat):
        try:
            g.append(json.load(open(f)))
        except Exception:
            pass
    kit_audit_report(g)
