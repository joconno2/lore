"""LORE standalone: DON'T engrave-ID wands inside a shop -- a healthy-char self-kill AA commits.

Grounded in death data (900-929, base=threat_combat+monster_avoid), NOT a guessed gap. The beam
deaths are all at FULL HP (fragility-independent, so NOT death-shifting -- removing them is net
survival). TWO of three are shopkeeper retaliation:
 - ma2_919 (XL3, DL1, full HP): "Gomel zaps a wand of magic missile!" -- Gomel is the SHOPKEEPER;
   the char angered him, tried Elbereth (useless vs shopkeepers -- they're minions), died.
 - ma2_924 (XL8, ~full HP): "Your spiked wand breaks apart and explodes! Your wand of digging
   breaks apart and explodes! ... someone cursing shoplifters ... bolt of lightning" -- the char
   engrave-tested UNPAID shop wands; the attack wand discharged/broke, destroying unpaid goods ->
   shopkeeper hostile -> zapped the char to death.

Root: AA's wand_engrave_identify (inventory.py:1014) guards on polymorph/blind/floor-tile but has
NO shop check -- it engrave-tests any not-yet-identified wand wherever it stands, including inside
a shop on unpaid merchandise. Using/discharging an unpaid wand (or breaking it) enrages the
shopkeeper (high-level, carries attack wands) -> death. A veteran NEVER engrave-tests shop wands;
do it after leaving the shop.

Fix: gate wand_engrave_identify with .condition(not shopkeeper-visible), reusing no_kick_shop's
shop-presence primitive (G.SHOPKEEPER glyph on screen). Skips engrave-ID while a shopkeeper is
present; resumes normally elsewhere. Collision-safe standalone. Composes under no_kick_shop.
"""
from autoascend.item.inventory import Inventory
from autoascend.glyph import G
from autoascend import utils as U


def _shopkeeper_present(agent):
    try:
        return bool(U.isin(agent.glyphs, G.SHOPKEEPER).any())
    except Exception:
        return False


def apply():
    if getattr(Inventory, "_lore_shop_engrave_guard", False):
        return ["shop_engrave_guard (already applied)"]
    _orig = Inventory.wand_engrave_identify

    def wand_engrave_identify(self):
        # gate the original engrave-ID strategy: refuse while a shopkeeper is present.
        return _orig(self).condition(lambda: not _shopkeeper_present(self.agent))

    Inventory.wand_engrave_identify = wand_engrave_identify
    Inventory._lore_shop_engrave_guard = True
    return ["shop_engrave_guard (no engrave-ID while a shopkeeper is present)"]
