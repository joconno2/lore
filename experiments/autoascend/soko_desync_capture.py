"""Diagnostic (not a lever): capture the Sokoban solver DESYNC board state.

Hook SokoMap.move; on the desync AssertionError, log what the internal sokomap actually has
where the precomputed solution expects a BOULDER -- EMPTY(1)=boulder moved/destroyed
(monster hole / mistimed push), WALL(2)=precomputed map mismatched the level, TARGET(4)=
already solved. Writes /workspace/desync_<seed>.log. Apply via the SAME wrapper as the bf
runs so the trajectory matches and the desync reproduces (a separate probe RNG-diverges).
"""
from autoascend.soko_solver import SokoMap

_N = {0: "IGNORE", 1: "EMPTY", 2: "WALL", 3: "BOULDER", 4: "TARGET"}


def apply():
    if getattr(SokoMap, "_lore_desync_cap", False):
        return ["soko_desync_capture (already)"]
    _orig = SokoMap.move

    def move(self, by, bx, dy, dx):
        try:
            return _orig(self, by, bx, dy, dx)
        except AssertionError:
            try:
                import sys, json
                seed = sys.argv[1] if len(sys.argv) > 1 else "x"
                info = {
                    "boulder_yx": [int(by), int(bx)], "dydx": [int(dy), int(dx)],
                    "at_boulder": _N.get(int(self.sokomap[by, bx]), "?"),
                    "behind": _N.get(int(self.sokomap[by - dy, bx - dx]), "?"),
                    "ahead": _N.get(int(self.sokomap[by + dy, bx + dx]), "?"),
                }
                with open(f"/workspace/desync_{seed}.log", "a") as f:
                    f.write(json.dumps(info) + "\n")
            except Exception:
                pass
            raise

    SokoMap.move = move
    SokoMap._lore_desync_cap = True
    return ["soko_desync_capture"]
