"""CONTAINER-CHECK FROZEN-LOOP FIX (2026-07-29 deep QA pass). Third instance of the gather_items().repeat()
non-convergence class (after wear_loop_fix and enhance_unstick). The reproducible 24-seed sweep surfaced it as
seed 14: at FULL HP (98) with a hostile adjacent, the char freezes the game-turn (turn 10577) cycling
APPLY -> select bag -> "The bag is empty" ~250x, instead of fighting.

Root: check_container_content (inventory.py:278) persists item.content (marking the container CHECKED, so
is_possible_container() -> False) only past `assert item.container_id is not None` (line 394); the overload
early-return (line 361, "You can't do that while carrying so much stuff.") and a None container_id skip it. A
container that never gets marked checked stays is_possible_container()=True, so gather_items().repeat()
(inventory.py:836) re-checks it every pass forever. Opening a container is a menu interaction that does NOT
advance the game-turn, so the turn FREEZES.

THE FIX: wrap check_container_content with a same-turn guard. If the SAME container is checked repeatedly within
one (frozen) game-turn, it is not converging -> force-mark it checked (item.content = empty ContainerContent) so
is_possible_container() returns False and the repeat stops re-finding it, letting fight2 take over and the turn
advance. Worst case we skip looting one uncooperative container -- far better than a hang. In normal play a
container is checked once (then is_container() skips it), so the guard never triggers. Verify with the pinned
QA sweep. [[lore-qa-harness-and-hangs]]
"""
from autoascend.item.inventory import Inventory
from autoascend.item import ContainerContent


def apply(same_turn_cap=3):
    if getattr(Inventory, "_lore_container_loop_fix", False):
        return ["container_loop_fix (already applied)"]

    _orig = Inventory.check_container_content

    def check_container_content(self, item):
        try:
            t = int(self.agent.blstats.time)
        except Exception:
            t = None
        key = getattr(item, "container_id", None)
        if key is None:
            key = id(item)
        d = self.__dict__.setdefault("_lore_cc", {"turn": None, "counts": {}})
        if t is not None and d.get("turn") != t:
            d["turn"] = t
            d["counts"] = {}
        n = d["counts"].get(key, 0)
        if n >= same_turn_cap:
            # re-checking this container many times in one frozen game-turn -> it never persists as checked.
            # force-mark it so is_possible_container() -> False and gather_items().repeat() stops spinning.
            try:
                if item.content is None:
                    item.content = ContainerContent()
            except Exception:
                pass
            try:
                import lore_patches as _lp
                _lp._bump("container_loop_capped")
            except Exception:
                pass
            return
        d["counts"][key] = n + 1
        return _orig(self, item)

    Inventory.check_container_content = check_container_content
    Inventory._lore_container_loop_fix = True
    return ["container_loop_fix (same-turn guard on check_container_content -- kills the empty-container "
            "frozen-loop; force-marks a non-converging container checked)"]
