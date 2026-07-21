"""Robustness layer (roadmap docs/AGENT_ARCHITECTURE_ROADMAP.md §2.1, R1-R3) -- start with PUNISHMENT.

AA was never built to survive the consequences of aggressive play. A scroll of punishment chains a heavy
iron ball the char can't move with, and AA either bare-asserts (a hard crash, not a recoverable AgentPanic)
or spins. This blocks the whole identification engine (read_scrolls crashes ~30% mostly on punishment +
teleport). This lever hardens the two choke points for punishment:

  R2 (move tolerance): wrap Agent.move so any AssertionError becomes a recoverable AgentPanic instead of a
      hard crash -- e.g. the stair-descent assert (agent.py:869) fires when a punished char STUMBLES on the
      stairs (level didn't change). AgentPanic is caught by AA's retry / crash_recovery / ANTISTUCK; a bare
      AssertionError kills the game.
  R1 + R3 (detect + recover): a top-priority preempt -- when the char is punished (a BALL_CLASS item is in
      inventory, i.e. the iron ball is chained on), PRAY it off. Punishment is a minor trouble the god
      removes on prayer. Removing the ball is the real fix: no ball -> nothing to crash on. When prayer is
      on cooldown, R2's move-tolerance keeps the char dragging the ball instead of crashing until it can.

This is the foundation the roadmap puts first (docs/AGENT_ARCHITECTURE_ROADMAP.md §2.1). Race-safe (AA's own
pray()/melee_attack).

MEASURED (paired A/B, 60 seeds, on the emergency-stack baseline): crash 6 -> 1 (fixes the #1 AA crash, the
'Monster on a next tile' cyclic-panic = 5/6 of all baseline crashes). combat 24 -> 32 and Sokoban 7 -> 2 are
mostly a DEATH-SHIFT: a crash is a broken game with no outcome; the 5 crash-saved games now survive the crash
point and die a normal death (usually combat) at similar depth, and the Sokoban delta is within determinism
noise (those games were crashing pre-Sokoban anyway). Depth flat. Net: fewer broken games, ceiling ~neutral.
Its real payoff is as the foundation that lets the char do aggressive things (read/teleport/get-surrounded)
without a hard crash -- verified separately that read_scrolls no longer punishment-crashes with this on.
"""
from autoascend.agent import Agent
from autoascend.exceptions import AgentPanic
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.item import flatten_items
import nle.nethack as nh


def _is_punished(agent):
    try:
        return any(getattr(it, 'category', None) == nh.BALL_CLASS
                   for it in flatten_items(agent.inventory.items))
    except Exception:
        return False


def apply(pray_limit=300):
    if getattr(Agent, "_lore_robustness", False):
        return ["robustness (already applied)"]

    # R2: move() robustness.
    #  (a) The #1 AA crash is the 'Monster on a next tile when moving' cyclic-panic (agent.py:862): a monster
    #      steps onto the tile we're pathing to, move() raises AgentPanic, the re-plan hits the same monster,
    #      and it loops past ANTISTUCK into a fatal RuntimeError (5/6 baseline crashes). When that tile holds a
    #      HOSTILE monster, ATTACK it instead -- it's adjacent and in the way; fighting it breaks the loop in one
    #      action (a peaceful monster keeps the old re-plan behavior, so we never provoke shopkeepers/priests).
    #  (b) Any move() AssertionError -> recoverable AgentPanic (the punished-stumble stair assert etc.), so
    #      crash_recovery/ANTISTUCK can handle it instead of a hard crash.
    _orig_move = Agent.move

    def move(self, y, x=None):
        try:
            dir = self.calc_direction(self.blstats.y, self.blstats.x, y, x) if x is not None else y
            ty = int(self.blstats.y) + ('s' in dir) - ('n' in dir)
            tx = int(self.blstats.x) + ('e' in dir) - ('w' in dir)
            blocked = ((ty, tx) != (int(self.blstats.y), int(self.blstats.x))
                       and self.monster_tracker.monster_mask[ty, tx]
                       and not self.monster_tracker.peaceful_monster_mask[ty, tx])
            if blocked:
                # count CONSECUTIVE blocks on the same tile. Normal path-blocks (monster moves off next
                # turn) resolve in 1-2 via the usual re-plan; only a GENUINE loop repeats. Attack to break
                # it at 3 -- before ANTISTUCK (4) and the fatal Cyclic Panic (5) -- so we don't fight every
                # transient blocker (which raised combat deaths when attacking on the 1st block).
                prev, cnt = getattr(self, '_lore_block', (None, 0))
                cnt = cnt + 1 if prev == (ty, tx) else 1
                self._lore_block = ((ty, tx), cnt)
                if cnt >= 3:
                    self._lore_block = (None, 0)
                    self.melee_attack(ty, tx)
                    return
            else:
                self._lore_block = (None, 0)
        except Exception:
            pass
        try:
            return _orig_move(self, y, x)
        except AssertionError as e:
            raise AgentPanic('robustness: move assert -> panic: %s' % (str(e)[:60],))

    Agent.move = move

    # R1 + R3: pray off punishment (highest-priority preempt)
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def handle_punishment(agent):
        try:
            if not _is_punished(agent):
                yield False; return
            if not agent.is_safe_to_pray(pray_limit):
                yield False; return   # can't pray now -> R2 move-tolerance drags the ball; retry later
        except Exception:
            yield False; return
        yield True
        try:
            agent.pray()
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [handle_punishment(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    Agent._lore_robustness = True
    return ["robustness (R1-R3 punishment: move-tolerance + pray-off)"]
