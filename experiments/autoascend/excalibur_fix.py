"""LORE standalone lever: get Excalibur early (the Valkyrie kit foundation).

Grounded gap: AA gets Excalibur only ~2/16 games. Its dip_for_excalibur INTERNAL
checks are already right (lawful + XL>=5 + a plain long sword + a reachable fountain,
global_logic.py:362-401), but current_strategy only invokes it at XL>=7, throttled
.every(10), and passively -- so it dips too late and too seldom, and misses the XL5-6
window. A veteran dips at XL5 whenever a fountain is reachable, until Excalibur.

Fix: add dip_for_excalibur as a HIGH-priority, unthrottled preempt on global_strategy.
It self-gates (yields False unless lawful + XL>=5 + plain long sword + reachable
fountain), so it fires exactly when a veteran would -- the moment the char is eligible
on a level with a fountain. No cheat: this is AA's own legit dip, just done promptly.

Kept as a separate module (not lore_patches.py) to avoid colliding with concurrent
work in the shared files. Import and call apply().
"""
from autoascend import global_logic as _gl


def apply():
    if getattr(_gl.GlobalLogic, "_lore_excalibur", False):
        return ["get_excalibur (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        agent = self.agent
        # dip_for_excalibur() self-gates internally; as a top preempt with no throttle it
        # fires whenever the char is eligible on a fountain level (XL>=5, not XL>=7).
        return _orig_gs(self).preempt(agent, [self.dip_for_excalibur()])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_excalibur = True
    return ["get_excalibur (dip at XL5+, unthrottled preempt)"]
