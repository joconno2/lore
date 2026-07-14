"""LORE standalone lever: never kick a shop door (angers the shopkeeper -> death).

Grounded (probe_anger, seed 13): safe_eat now gets the char to shops/Minetown, and the #1
'combat' death there is angering the shopkeeper. Pinned cause: AA's door-opening KICKS a
closed door when open_door fails (exploration_logic.py:283-289) -- but for a SHOP door that
enrages the shopkeeper: "As you kick the door, it shatters to pieces! 'How dare you break my
door?'" -> the shopkeeper zaps a wand of striking -> dead. A veteran never kicks a shop door
(they're unlocked -- you walk in).

Fix: patch Agent.kick to refuse (raise AgentPanic to abort the kick-loop, so AA re-plans and
explores elsewhere / opens normally) when a shopkeeper is present or the target is a shop
door. Standalone (collision-safe). Import and call apply().
"""
from autoascend.agent import Agent
from autoascend.glyph import G
from autoascend import utils as U
from autoascend.exceptions import AgentPanic


def apply():
    if getattr(Agent, "_lore_nokickshop", False):
        return ["no_kick_shop (already applied)"]
    _orig = Agent.kick

    def _recent_msg(self):
        parts = []
        for attr in ("message", "single_message"):
            try:
                v = getattr(self, attr, None)
                if v:
                    parts.append(str(v))
            except Exception:
                pass
        try:
            pop = getattr(self, "popup", None)
            if pop:
                parts.append(" ".join(pop))
        except Exception:
            pass
        return " ".join(parts).lower()

    def kick(self, y, x=None):
        # Shop doors are NEVER locked, so the only legit reason to KICK a door is that it is
        # LOCKED. AA is bugged into kicking non-locked doors it failed to open (exploration_
        # logic.py:283-285), which for a shop door enrages the shopkeeper -> death. Refuse to
        # kick unless the recent message says the door is locked, AND never when a shopkeeper
        # is visible.
        try:
            msg = _recent_msg(self)
            shk = False
            try:
                shk = bool(U.isin(self.glyphs, G.SHOPKEEPER).any())
            except Exception:
                pass
            if shk or "locked" not in msg:
                _bump_safe()
                raise AgentPanic("refuse to kick a non-locked/shop door (would anger shopkeeper)")
        except AgentPanic:
            raise
        except Exception:
            pass
        return _orig(self, y, x)

    Agent.kick = kick
    Agent._lore_nokickshop = True
    return ["no_kick_shop"]


def _bump_safe():
    try:
        import lore_patches as _lp
        _lp._bump("no_kick_shop")
    except Exception:
        pass
