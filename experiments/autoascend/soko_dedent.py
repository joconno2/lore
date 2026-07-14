"""LORE fix: dedent Sokoban maps before convert_map builds the model.

Frozen-AA's soko_solver/maps.py stores each map as a triple-quoted string with the
Python source indentation (4-5 leading spaces) baked in. convert_map keeps that indent
as IGNORE columns, but the precomputed answer move-lists are authored against the
DEDENTED map. So SokoMap.move gets answer coords that are shifted left of the model by
the indent width -> the very first push reads the TARGET/WALL cell instead of a boulder
-> `assert sokomap[by,bx]==BOULDER` fires and the solver crash-loops. Latent in frozen
AA (it optimized score and rarely reached Sokoban); LORE surfaced it by arriving reliably.

Static proof (map 0, the variant our seeds hit): padded replay fails at move 0 exactly
as captured in-game; dedented replay runs all 253 moves clean. Fix = textwrap.dedent the
map text at the top of convert_map. The strategy's offset (real_min_wall - model_min_wall)
absorbs the coordinate shift, so map-match and real pushes stay aligned.
"""
import textwrap
from autoascend import soko_solver


def apply():
    if getattr(soko_solver, "_lore_dedent", False):
        return ["soko_dedent (already)"]
    _orig = soko_solver.convert_map

    def convert_map(text):
        return _orig(textwrap.dedent(text))

    soko_solver.convert_map = convert_map
    # global_logic imported `soko_solver` as a module and calls soko_solver.convert_map,
    # so patching the module attribute is enough; no need to touch global_logic.
    soko_solver._lore_dedent = True
    return ["soko_dedent"]
