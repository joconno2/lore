# LORE Ascension Gameplan — Lawful Dwarven Valkyrie

A step-through plan to legitimately ascend NetHack 3.6.x as a **lawful dwarven Valkyrie**,
built from the KB (`data/wiki/pages/*`, the bot repos, and NetHack source). It is written
so a human can follow it turn by turn, and it doubles as the target behavior spec for our
agent: take the symbolic base (AutoAscend), retarget it from score/depth to **long-term
winnability**, and build capability phase by phase. No teleport, no wizard mode, no wishing
outside a real wand of wishing found in the game. No shortcuts, ever.

The yardstick is not depth or score. It is the veteran's read: *if I showed this game to a
strong player, would they say it is on track to win?* Every phase below lists the things a
veteran checks.

---

## 0. Why this class (grounded, not assumed)

- Consensus (`Role difficulty`, `Valkyrie`): "Most agree that (dwarven) valkyries are the
  strongest roles"; Valkyries are "often considered the easiest roles available, if not the
  easiest outright."
- The one objective table for players actually trying to win (nethack.alt.org streak-of-3
  games): **Valkyrie 62.55% win rate, #1**, ahead of Barbarian 61.0% and Samurai 53.9%. The
  other public table (all games, Valk 1.7%) counts throwaway/startscummed games and measures
  who-plays-the-role, not the role's ceiling; the wiki flags its own caveats.
- Dwarf + lawful specifically: dwarves are always lawful, giving a near-peaceful Gnomish
  Mines, strong HP growth, and infravision; the role has innate **cold resistance**; melee
  stats mean non-cursed armor is worn freely (no spell penalty to weigh); lawful **sacrifice
  gifts include Grayswandir**.
- The "gnome cannibal" alternative is a different, weaker class per the win data. The races
  *exempt* from cannibalism penalty are **orc and caveperson** (`Cannibalism`), not gnome;
  and Valkyrie can only be human or dwarf, so "gnome Valkyrie" does not exist.

### The one real wrinkle to plan around
The **Mysterious Force** in Gehennom pushes you back up, scaled by alignment: **lawful up to
3 levels, neutral up to 2, chaotic only 1** (`Mysterious force`). So the class that is best
early/mid is the worst for grinding down Gehennom. The KB's standard answer for dwarven-Valk
runs: carry a **helm of opposite alignment** to flip chaotic while descending Gehennom, then
switch back for the Astral Plane. Obtain it legitimately (found, or a real wand-of-wishing
wish). Plan for this from the mid game on.

### Excalibur — demoted
For a Valkyrie, dipping for Excalibur is "much less reliable to obtain unless the hero is a
Knight" (`Valkyrie`). Our reliable artifact path is lawful **sacrifice gifts** (Grayswandir,
or an artifact long sword). Excalibur is nice-to-have (drain resistance), not load-bearing;
drain resistance can come from other sources. Do not build the plan around it.

---

## 1. The character

**Lawful dwarven Valkyrie, female (Valkyries are always female).**

Starting kit (3.6.x): a **long sword**, a **dagger**, a **small shield**, and some food.
Starts with intrinsic **cold resistance**. Does **not** start with poison resistance (unlike
Barbarian/Healer/orc) — acquiring poison resistance is an explicit early goal.

Weapon plan over the game:
- Long Sword skill to **Expert** (Valk can). The long sword is the spine weapon and the
  gateway to artifact long swords.
- **Dagger** thrown, skill toward Expert, as the early/mid ranged answer (floating eyes,
  casters, softening approaching packs).
- Endgame melee: **Grayswandir** (lawful sacrifice gift: silver, double damage, halves
  physical damage taken, cures blindness) is the target. Alternatively an artifact long sword.
- **Mjollnir** + **gauntlets of power** is the classic Valk throw combo (returns to hand);
  a strong option if gifted/found.

---

## 2. Survival doctrine (applies every phase)

These are the always-on rules a veteran keeps. Our agent enforces them as reflexes.

1. **HP discipline.** If HP drops below half of max, disengage and heal before re-engaging.
   Never fight down to single digits when retreat is available.
2. **Prayer (the emergency valve, not a crutch).** Praying is safe only when the prayer
   timeout is 0, Luck is not negative, and your god is not angry. Early strategy: when HP is
   at or below 5 (or Weak from hunger, or a major trouble like being turned to stone in
   progress), and prayer is safe, `#pray`. A successful prayer restores HP to max and can
   raise max HP by 1d5 (while max HP is under 5*level+11). First safe prayer is at turn 301
   (possible from 101). Do not pray with a timeout still running unless the trouble is major
   (safe up to ~200 for major, ~100 for minor). Conventional escape items must carry most of
   the load; prayer is unreliable because of the long timeout.
3. **Elbereth.** `E` then `-` then `Elbereth` engraves in dust; most monsters will not attack
   or will flee while it stays intact. Dust wears fast; burning it (wand of fire/lightning)
   or engraving in stone lasts. It does **not** work in Gehennom and is ignored by `@`, `A`,
   minotaurs, `&` blind, and a few others.
4. **Corpse safety.** Do not eat: kobold/other poisonous corpses without poison resistance;
   any corpse dead more than ~50 turns (rot → fatal food poisoning) except lichen and lizard
   (never rot); a floating eye by melee (paralysis); cockatrice/chickatrice by touch
   (petrify — need gloves). Eat fresh kills of safe corpses to avoid starvation.
5. **BUC before wear/wield.** Never wear or wield an item of unknown beatitude if it might be
   cursed. BUC-test at an altar (drop on altar: amber flash = blessed, black flash = cursed,
   no flash = uncursed). A dwarven Valk does not have priest BUC-sense, so altars (Minetown
   temple) are the tool.
6. **Flee > fight when it does not serve the plan.** We are not farming XP or points. Fights
   raise your level, which raises monster difficulty. Take the fights that clear the path or
   train needed skill; route around the rest with speed/stealth/ranged.
7. **Identify carefully.** Price-ID in shops (Minetown), formal-ID with scrolls when spare,
   engrave-test wands (`E` with a wand: "the wand glows", specific messages ID many wands).

Veteran's check each phase: *are you keeping a marginally-viable character alive and building,
or are you gambling the character for a one-time gain?* Metastrategy pages call out the second
as a beginner tell.

---

## 3. Phase 1 — Early Dungeons of Doom (DL1 to ~DL4)

The early game is where characters die. Every rule here exists to not die. We are a
Valkyrie, which is strong, so we do **not** need the risky pure protection racket: we play a
patient, solid game, BUC everything, lock poison resistance, and reach Minetown with the pet
alive. Prime directive: keep a viable character alive and building. Do not gamble it.

**3.1 The opening (DL1).**
- Move deliberately: `_`, `g`, `G` down corridors; never key-repeat; use diagonals. Take your
  time. Full-explore each level, then take the down stair.
- Keep the starting pet adjacent and let it fight, especially anything you do not recognize.
  Do not outrun it. It is your damage and your meat shield early.
- If you cannot find stairs or a way on, search walls: `s` about ten times per spot to reveal
  hidden doors and passages. Kick a locked door only if you have no unlock tool and must pass.
- Pick up: all food, ammo (daggers above all), potions, scrolls, rings, wands, and wearable
  armor. Leave heavy junk. BUC-test armor before wearing it.

**3.2 HP and retreat discipline (the single most important rule).**
- Disengage at **half max HP**. Never trade blows below half when retreat exists; heal by
  walking or resting (`.`). Do not wait until 1 HP.
- Cornered and low: engrave **Elbereth** (`E`, `-`, `Elbereth`) to make most monsters flee,
  step away, then heal. Elbereth in dust wears fast; re-engrave as needed.

**3.3 Prayer (exact rules).**
- Safe only when the prayer timeout is 0 (first safe at turn ~301, possible from 101), Luck is
  not negative, and your god is not angry.
- Pray when HP is at or below 5, or you are Weak from hunger, or a major trouble is in progress
  (turning to stone, sliming, fatal food poisoning). Success restores full HP and can raise
  max HP by 1d5 early. Roughly once per 1000 turns; do not lean on it, escape items carry the
  load.

**3.4 The early death list — the killer, then the rule.**
- **Floating eye** `e`: never melee (its gaze paralyzes you for hundreds of turns, then
  something eats you). Throw a dagger, zap it, or simply walk around. Its corpse gives
  telepathy and is safe to eat.
- **Ant packs (soldier/giant ant)** `a`: fast, poisoned bite, arrive in numbers, a top early
  killer. Fight in a corridor so only one reaches you at a time, retreat, or Elbereth. Poison
  resistance defuses the poison.
- **Old / tainted corpse**: never eat a corpse dead more than ~50 turns (fatal food poisoning;
  if unlucky you cannot pray it off). Only lichen and lizard never rot.
- **Poison with no resistance**: do not eat kobolds or poisonous corpses until poison-resistant
  (or with a unicorn horn / sustain ability staged). Poisoned darts and stingers can instakill
  until you have the resistance.
- **Nymph** `n`: steals an item and teleports away. Kill at range or avoid; do not let one
  strip your kit.
- **Gnome / dwarf packs with wands** (Mines): a gnome lord or king may carry a wand (striking,
  sleep, etc.). Corridor them and watch for ranged; kill the wand-carrier first if you can.
- **Jackals** `d`: trivial singly, deadly as a pack; fight them in a corridor.
- **Acid blob** `b`: do not melee it with your good weapon (it corrodes); use ammo or an
  expendable weapon. Do not eat the corpse.
- **Gas spore / exploding `e`**: do not stand adjacent when it dies; kill at range.
- **Yellow light** `y`: bursts to blind you on death; kill at range, or accept brief blindness
  and cure with the unicorn horn.
- **Traps**: dart (poison), pit, bear trap, magic trap. Search suspicious floor before
  stepping; poison darts matter until poison resistance is up.
- **Fountains and sinks**: do not quaff or dip early (water moccasins, a demon, cursed rings).
  Leave them for later.
- **Overconfidence**: the real killer. Do not fight a crowd. Corridor it or walk away.

**3.5 Poison resistance — the one intrinsic to lock immediately.**
Valk lacks it, and it removes a whole class of instadeaths. Safe sources (`Poison resistance`):
- Eat **shriekers** `F` (20% each, not poisonous, appear early) until it lands. Blue jelly
  (13%), red/brown mold (3%), cave spider (7%), and naga hatchlings (10–20%) are also safe.
- Or eat a poisonous poison-conferring corpse (killer bee) **with a unicorn horn or ring of
  sustain ability ready** to undo the strength drain (corpse poison cannot instakill, it only
  drains strength and some HP). This is a milestone: mark it done.

**3.6 Food discipline.**
- Eat fresh kills of safe corpses to avoid starvation; do not let hunger stack toward Weak in a
  fight. Carry a couple of rations and keep a lizard or lichen corpse (never rots) as emergency
  food and anti-stoning insurance. Do not eat while Satiated (choke risk).

**3.7 Finding the Mines and pacing.**
- The Gnomish Mines branch (a second down stair) is on DL2–4. As a dwarf, go in: it is our
  armory and mostly peaceful. If you reach DL5 with no Mines branch, you passed it; go back up.
- Do **not** over-level before Sokoban and the Mines. Take clean kills, avoid grinding XP
  (higher level pulls in harder monsters). Being a low level at Sokoban is fine and wanted.
- Optional cheap protection (`Protection racket`, `Metastrategy`): reach the Minetown priest
  with gold and buy a few points of divine protection, even at XL2–3. Do the controlled version
  (some armor and a level or two first, pet doing the killing). Protection costs ~300–500 gold
  per experience level; the first donation gives 2–4 points, then 1 per donation up to 9. It is
  permanent AC, worth it if the gold is there. The pure XL1 racket is too risky and we skip it.

Veteran's check at Sokoban entry: **poison-resistant**, pet alive, AC roughly -3 to -5 from
Mines gear, inventory BUC-sorted, not recklessly over-leveled, a couple of escape options in
hand. If all true, the early game is rock solid and we push into Sokoban.

---

## 4. Phase 2 — Gnomish Mines → Minetown → Mines' End

The Mines are our first real capability build: armor, BUC testing, protection, luckstone.

### Descend to Minetown
- Dwarves make the Mines mostly peaceful; let your pet grab and you collect the dwarvish
  gear (dwarvish mithril-coat is excellent body armor: AC + light). BUC-test before wearing.
- If a level is dark and you lack infravision help, use magic mapping scrolls if you have
  them; otherwise move carefully. (Dwarves have infravision, which helps here.)
- Target roughly **AC -5 by the end of the Mines** (`Valkyrie`) from collected/enchanted
  armor.

### Minetown (the workshop)
Minetown is guaranteed a **temple** and usually shops. Here you:
- **BUC-test everything** on the temple altar. Sort your inventory into blessed/uncursed/
  cursed. Bless key gear with holy water when you have it.
- **Buy divine protection** from the aligned priest if doing the racket (see amounts above).
- **Price-ID** in shops (potions, scrolls, rings, wands by base price).
- Stock consumables: healing potions, useful scrolls (identify, enchant armor, remove curse),
  any wands.
- If the temple altar is **co-aligned (lawful)**, this is also a **sacrifice** altar: offer
  fresh corpses to raise Luck, reset prayer timeout, and roll for an **artifact gift**
  (Grayswandir is a lawful first-gift target). Same-race (dwarf) corpses are a bad sacrifice —
  do not offer them.

### Mines' End (the luckstone)
- Below Minetown, the Mines end in a special level holding a **luckstone**. Carry it (in main
  inventory, not bagged, to get the Luck bonus once Luck is positive). Beware polymorph traps
  and other severe traps en route; do not push below Minetown without a way to handle traps.
- The luckstone is a permanent Luck floor and matters for prayer safety and combat rolls.

Veteran's check: BUC-tested inventory; some protection bought; body armor sorted (mithril or
better), AC around -5; luckstone in hand; a sacrifice altar known.

---

## 5. Phase 3 — Sokoban (do it clean)

Sokoban branches off the main dungeon; its up-stair is on DL6–10, always one floor below the
Oracle. It is no-teleport and fully mapped on arrival.

Prize (top level, `Sokoban`): **4a has 75% chance a bag of holding, 4b has 75% chance an
amulet of reflection.** Both are core kit. A bag of holding cuts weight and protects items; an
amulet of reflection is one of only four reflection sources.

Rules to respect (or take a Luck penalty until the level is solved):
- Push boulders orthogonally only; never pull, break, or squeeze past a boulder; do not jump
  (press Escape if prompted); do not use scroll of earth / stone-to-flesh / polymorph on
  boulders. Every one of these is a **-1 Luck** hit until solved. We solve legitimately.
- Boulders cannot be pushed diagonally here, but wands/throws still work diagonally.

Approach each of the 8 maps as the push-puzzle it is: plan the boulder order so none get
stuck. The KB has full solutions per level (`Sokoban Level 1a` … `4b`) if needed.

Veteran's check: Sokoban solved with no Luck penalty; prize claimed (bag of holding or amulet
of reflection); it is fine to be relatively low level here.

---

## 6. Phase 4 — Mid Dungeons: Oracle, altar work, Medusa, the Quest

Now push the rest of the Dungeons of Doom toward the Castle, building the kit.

### Sacrifice for a weapon and Luck
Find a co-aligned (lawful) **altar** in the Dungeons (or reuse Minetown's if lawful). Sacrifice
fresh corpses:
- Raises Luck and resets prayer timeout (makes prayer safe again).
- Rolls for **artifact gifts**. Our target is **Grayswandir** (lawful). Keep sacrificing
  valuable corpses on your co-aligned altar; do not offer same-race (dwarf) or your own
  unicorn's-alignment unicorn.
- Convert cross-aligned altars only deliberately; a mistaken sacrifice can anger your god.

### Reach experience level 14 (Quest gate)
The Quest requires **XL14**. Getting from 13→14 by kills is slow; use wraiths (eat for a level)
or potions of gain level (found or alchemized) to help. If you cannot reach XL14 yet, it is
normal to clear the Castle and even the Valley first, then return to the Quest.

### Medusa (a hard gate)
Medusa's Island sits low in the Dungeons. Her gaze petrifies. You need **reflection** (bounce
the gaze) or to fight her **blind** (blindfold/towel). Perseus's statue may hold **levitation
boots** or a **shield of reflection** — both valuable (boots help enter the Castle). You can
dig past her island going down but must pass her again coming up.

### The Quest (Valkyrie → Orb of Fate)
Do your Quest. The Valkyrie quest is manageable. Retrieve the **quest artifact, the Orb of
Fate** (Luck + level-teleport control + damage reduction — a strong defensive artifact), and,
critically, you will later need the **Bell of Opening** from your quest nemesis for the
invocation. Complete the Quest at some point; the Bell is mandatory to win.

Veteran's check: artifact weapon gifted or clearly close; XL14 reached or in sight; Medusa
handled without turning to stone; Quest done and Orb of Fate + Bell secured.

---

## 7. Phase 5 — The Castle and the wand of wishing

The Castle sits at the bottom of the Dungeons of Doom, guarding the down-branch to Gehennom
(the Valley of the Dead) and holding a **wand of wishing** in a corner tower.

Entry: cross the moat/drawbridge. Options: levitation (boots/ring/potion), a tonal instrument
(a musical instrument grinds the drawbridge and lets you mash the inhabitants safely), or a
force-bolt/striking method plus jumping/diving. The Castle can spawn arch-liches (teleport,
summon nasties, curse gear, touch of death) — do not enter without **magic resistance**, and
consider genociding liches (`L`) first if you can.

**The wand of wishing** (usually a few charges). Spend wishes on the essentials the kit still
lacks, in priority order. Wishing from this real wand is legitimate. Priority (from
`Ascension kit`, adapted for a Valk who already has cold res and wants MR + reflection + MC):
1. **Gray dragon scale mail** (magic resistance + 9 AC, no spell penalty) — if MR not covered.
2. **Reflection source** if not from Sokoban: shield of reflection, or silver DSM, or amulet
   of reflection. (Have both MR and reflection before the Wizard.)
3. **Speed boots** (if not levitation-locked) / a levitation source for the planes.
4. **Gauntlets of power** (STR 25, +damage, throw Mjollnir) for a Valk.
5. **Bag of holding** if Sokoban gave the amulet instead.
6. Blessed **greased cloak of protection** (MC3 + AC) or a magic-resistance cloak.
7. Fill remaining gates: **unicorn horn**, escape wands (teleport, digging), etc.
Prioritize essentials over luxuries (helm of brilliance, robe) — cover MR, reflection, MC,
free action, resistances, escape first.

Veteran's check: MR and reflection both secured; AC deeply negative; escape stack forming;
wand-of-wishing charges spent on gates, not toys.

---

## 8. Phase 6 — The Ascension Kit (complete this before the Wizard)

Assemble the full kit from real sources (found, enchanted, sacrificed, or wished from the
Castle wand). Cover every attribute below (`Ascension kit`); items in a slot are alternatives.

- **Body:** gray DSM (magic resistance) or silver DSM (reflection). 9 AC, no spell penalty.
- **Shield:** shield of reflection (if body is gray DSM / for non-spellcasters). 2 AC, no
  rust. Or none, if two-weaponing.
- **Cloak:** cloak of magic resistance (MR + MC1), or cloak of protection (MC3 + 3 AC,
  erodeproofed), or a robe (MC2) if pairing GDSM + amulet of reflection. Grease it to stop
  grabs/drowning.
- **Helm:** helm of telepathy (sense monsters), or elven leather helm (+7 AC, light, no spell
  penalty). Plus a separate **helm of opposite alignment** carried for Gehennom (flip chaotic
  to dodge the Mysterious Force) and the Astral Plane (match the high altar).
- **Gloves:** gauntlets of power (Valk: STR 25, throw Mjollnir) or well-enchanted leather
  gloves. Gloves let you handle a cockatrice corpse safely.
- **Boots:** speed boots (dodge/outrun) or a levitation source for the Plane of Air. Water
  walking boots are guaranteed in Vlad's Tower.
- **Shirt:** T-shirt/Hawaiian shirt under the body armor for one more enchantable AC layer.
  (Note for the agent: wearing a shirt after body+cloak requires stripping to layer it;
  handle that order, or skip the +1.)
- **Amulet:** amulet of life saving (last-resort revive) or amulet of reflection (frees the
  shield hand for two-weapon / a robe).
- **Rings:** ring of free action (anti-paralysis, essential), plus situational rings carried:
  ring of levitation (Plane of Air / Water dilution), ring of conflict (scatter hordes),
  ring of teleport control.
- **Tools:** blessed **unicorn horn** (cure blind/confuse/stun/sick/stat-drain — an absolute
  must), blessed towel/blindfold (blind for ESP or against Archon gaze), a tonal instrument
  (scare low-MR monsters), bag of holding, magic markers if any, a light source, and later
  the **7 candles + Candelabrum + Bell + Book of the Dead** for the invocation.
- **Wands:** teleportation (escape, works on no-teleport levels), death (kills most endgame
  foes — never at Death itself), several digging (Plane of Earth), cancellation (uncurse
  BoH, blank scrolls, neuter casters), fire (burn Elbereth / cure sliming), secret-door
  detection (Sanctum secret door, Water portal), probing (altar alignment on Astral).
- **Scrolls:** gold detection (one for the vibrating square, four for the plane portals; read
  confused to ID traps too), magic mapping, blessed remove curse, blessed charging, scare
  monster (single-turn panic button; the Gehennom Elbereth substitute), a couple blanks.
- **Resistances to have (intrinsic where possible, gear where not):** magic resistance,
  reflection, poison (eaten), cold (innate for dwarven Valk), fire, shock, sleep, disint,
  drain. Elemental intrinsics come from eating the right corpses on the way down; fire/shock
  are the common gaps to close before Gehennom.

Veteran's check: every gate above covered by a real item; unicorn horn in hand; escape stack
full; resistances mostly intrinsic; the character could survive a Wizard fight now.

---

## 9. Phase 7 — Gehennom (the long descent)

Enter Gehennom via the down-branch at the Valley of the Dead (last usable altar — do final
BUC/sacrifice/holy-water here). Gehennom is mostly mazes and is where the class wrinkle bites.

Doctrine:
- **Prayer and Elbereth are dead here** (prayer → Moloch; Elbereth ignored). Substitutes:
  blessed **unicorn horn** for status, **scroll of scare monster** as the panic button,
  potions of full healing for HP.
- **Mysterious Force:** as a lawful hero it can push you back up to 3 levels. Wear the **helm
  of opposite alignment** to become chaotic (max 1-level pushback) for the descent. Digging a
  direct upstair→downstair path per maze level also cuts pushback pain and Rodney visits.
- **Descend stair-to-stair, do not clear levels.** Magic-map or search for stairs; dig short
  paths at choke points (a wand of digging digs one square per zap on Gehennom maze levels).
- **Instadeath counters (from the descent playbook):**
  - Mind flayers `h`: tentacle drains INT → brainless death; never melee — kill at range
    (daggers, wand of death). A worn helm blocks most tentacle hits; sustain ability / unihorn
    fixes INT. Any `h` on ESP in Gehennom is a mind flayer (no dwarves spawn here).
  - Giant eels / krakens `;`: grab near water → drown (bypasses HP). Kill at range; cold
    strands them; greased/oilskin armor prevents the grab.
  - Green slime `P`: touch → sliming → death in ~9 turns; never melee; fire cures/kills.
  - Demon lords (Orcus gates nasties, incl. Demogorgon): instakill the demon before it
    summons (wand of death with reflection up, or wielded cockatrice with gloves); scroll of
    scare monster vs a gated horde; ring of conflict scatters them.
  - Vampires/Vlad `V`: bite drains XP level; silver (Grayswandir) and drain resistance answer.
  - Covetous liches/demons: warp adjacent, hit-and-flee to heal at upstairs; block/own the
    upstairs, paralyze, or snipe from >5 tiles.
  - Fire traps: cut max HP, boil unbagged consumables; bag everything; fire res + MC.
- **Vlad's Tower** (upstair Geh 9–13; not Gehennom, so prayer works there): top holds Vlad +
  the **Candelabrum of Invocation** (needed for the ritual), an **amulet of life saving**, and
  guaranteed **water walking boots**. Attach 7 candles to the Candelabrum.
- **The vibrating square** sits on the penultimate Gehennom level (no downstair until the
  ritual). It is not found by magic mapping — you find it by stepping on it ("You feel a
  strange vibration under your feet"; marked `~` in 3.6.1+). Do this before drawing the
  Wizard's full ire.

Veteran's check: descending stair-to-stair without dying to swarms; helm of opposite alignment
on; Candelabrum + amulet of life saving + water walking boots from Vlad's; vibrating square
found and noted.

---

## 10. Phase 8 — End game: Wizard of Yendor, invocation, the Amulet

1. **Kill the Wizard of Yendor.** His portal is in one of two fake Wizard's Towers. He curses
   inventory, summons nasties or clones himself, uses touch of death, and can steal quest
   artifacts, invocation items, and the Amulet. Have magic resistance and reflection up; a
   **wand of death** kills him (he keeps coming back with maledictions after, so pack for it).
   He carries the **Book of the Dead**.
2. **The invocation ritual** (already de-risked in our tooling). Stand on the vibrating square
   (not on stairs), all three artifacts non-cursed:
   - Apply the **Candelabrum** with all 7 candles attached and lit ("the candles burn
     brightly").
   - Ring the **Bell of Opening** within the last few moves ("unsettling shrill sound").
   - Read the **Book of the Dead** ("You turn the pages…"): the floor shakes and a downstair
     to the Sanctum opens under you. A mis-invocation (uncharged/unlit/cursed/late-bell) raises
     a master lich + undead; uncurse via bagged holy water first.
3. **Moloch's Sanctum** (non-teleport, non-map, undiggable; secret-door temple). Use a wand of
   secret-door detection to find the door. The **High Priest of Moloch** holds the real
   **Amulet of Yendor**. Kill him, take the Amulet (beware a fake Amulet from a cloned
   Wizard — verify). Return to dungeon level 1 and take the upstairs to begin the planes.

Veteran's check: Wizard dead, Book in hand; ritual fired legitimately by feeling the square;
Amulet taken and verified real.

---

## 11. Phase 9 — Elemental Planes and the Astral Plane (ascend)

The Wizard can reappear until the Astral Plane; keep guard up.

- **Portal detection:** read a **scroll of gold detection while confused** to reveal and ID
  the portal/traps on each plane (unicorn horn cures the confusion after), or use a crystal
  ball / wand of secret-door detection.
- **Plane of Earth:** dig through with several **wands of digging** (dug ground spawns earth
  elementals; a pick-axe is too slow).
- **Plane of Air:** you must be **levitating or flying** to move reliably (ring of levitation
  or blessed potions of levitation). Air elementals shred HP; **ring of conflict** and a tonal
  instrument keep them off you.
- **Plane of Fire:** fire resistance mandatory; levitation helps.
- **Plane of Water:** cross via **magical breathing** or **oilskin/water-walking**; the portal
  moves with the bubbles (magic mapping shows its current spot after the first find).
- **Astral Plane:** fight through priests, player-monsters, angels, and the **Riders** to
  reach the high altar that matches your alignment (use a wand of probing to read altar
  alignment from a distance; a **helm of opposite alignment** lets you match a different
  altar if needed). **`#offer` the Amulet of Yendor** on the correct co-aligned high altar to
  ascend. Strategies for the crowd: conflict ring, wand of death on Riders/player-monsters,
  scare monster, expensive camera on Riders.

Ascension.

---

## 12. Appendices

### A. Resistance checklist (how each is gotten legitimately)
- Magic resistance: gray DSM / cloak of MR / Magicbane / quest artifact (worn).
- Reflection: silver DSM / shield of reflection / amulet of reflection / Sokoban prize (worn).
- Poison: eat a safe poison corpse early (Valk lacks it). Barbarian/Healer/orc start with it.
- Cold: innate for dwarven Valkyrie.
- Fire / shock / sleep / disint: eat corpses that convey them on the way down (dragons and
  many Gehennom monsters). Reliability scales with monster level (eat.c givit).
- Drain: Grayswandir does not grant it; Excalibur/Stormbringer do, or intrinsic from sources.
- Free action: ring of free action (worn) — anti-paralysis, essential for Gehennom/planes.

### B. The escape stack (KB priority)
1. wand of teleportation (self or on grabber; works on no-teleport levels)
2. scroll of scare monster (the Gehennom panic button; ignored by @, A, minotaurs, Riders,
   mind flayers, blinded)
3. scroll/spell of teleportation
4. dig down
5. cursed potion of gain level (jump up a level)
6. ring of conflict (scatter a horde)
7. amulet of life saving (last resort; no save vs brainlessness)

### C. Non-negotiable "never" list (our integrity bar)
- Never teleport as a movement/reach shortcut in place of a real descent.
- Never wizard mode, never `^V`/`^F`/`#wizwish`/`#wizidentify`/`#wizintrinsic`, never
  placement teleports.
- Only wish from a **real wand of wishing** found in the game (Castle, etc.).
- The LLM does not enter until we are in genuine greenfield past AutoAscend with the kit in
  hand. Everything above is symbolic + KB wisdom.

### D. Sources (KB pages this is built from)
`Role difficulty`, `Valkyrie`, `Cannibalism`, `Mysterious force`, `Standard strategy`,
`Protection racket`, `Metastrategy`, `Ascension kit`, `Sokoban`, `Prayer`, `Sacrifice`,
`Poison resistance`, plus `docs/GEHENNOM_DESCENT_PLAYBOOK.md` and the NetHack 3.6 source in
`data/source/NetHack/`.

---

## How the agent uses this

The plan is the target policy for retargeting the symbolic base from score to winnability.
Read it as a priority stack (BotHack-style): survival doctrine (section 2) preempts everything;
phase goals (sections 3–11) are the progress objective; each veteran's-check is the
alignment test for "how am I doing." Build capability one phase at a time, expect lower early
scores/depth than AutoAscend's greedy dive, and only reach for the LLM once we are past what
the symbolic agent can carry and standing in the endgame with the kit assembled.

---

## 13. Item and mechanic playbook (the operational layer)

How we handle each item class and mechanic, turn to turn. This is the part the agent runs as
policy and a human runs as habit.

### 13.1 Intrinsics — what we start with, what to build, how to check
- **Start (lawful dwarven Valk):** cold resistance (innate), infravision (dwarf), stealth
  (Valk). Not fast, not poison-resistant.
- **Acquire by eating** (grant chance scales with monster level, per `eat.c` givit):
  - **Poison** — first priority (Valk lacks it); eat a safe poison-conferring corpse with a
    unicorn horn / sustain-ability / restore-ability ready to undo any stat hit.
  - **Telepathy** — eat a **floating eye** (guaranteed intrinsic ESP; the corpse is safe to
    eat, only the melee gaze paralyzes).
  - **Fire / shock / sleep / disint** — from dragons and many Gehennom monsters on the way
    down; fire and shock are the usual gaps to close before the fire/air planes.
  - **Speed (intrinsic)** — from a quantum mechanic; note intrinsic speed and speed boots do
    not stack (both give "Fast"), so with boots the intrinsic is redundant.
- **Check:** quaff a **potion of enlightenment** (or cast it) to list current intrinsics; or
  read the grant message on eating ("you feel a momentary chill" = fire, "wide awake" = sleep,
  "healthy" = poison, "strange mental acuity" = telepathy).

### 13.2 Wands — engrave-test to ID, wrest, charge, keep
- **ID by engrave-test:** press `E` with the wand and write in dust. The message classifies
  it (digging digs a hole; fire/lightning/cold/sleep/etc. give distinct engrave effects; ray
  wands also self-ID on zap when unblind). Cheap and safe; do this on every unknown wand.
- **Charges:** shown as `(recharges:charges)` once known. An empty wand has a **1/121** chance
  to wrest one last zap then crumble; a cancelled wand shows `-1` and always crumbles.
- **Charging:** blessed scroll of charging → 5..max. A wand of wishing gains **exactly one**
  charge from a blessed/uncursed scroll and has a high explosion risk if recharged again, so
  do not over-charge it.
- **Keep (kit):** teleportation, death, digging (several), cancellation, fire, secret-door
  detection, probing; plus striking / sleep / make-invisible / polymorph as found. Break a
  wand only as a desperate area attack (you take the blast too).

### 13.3 Potions — price-ID, quaff-test carefully, holy water, alchemy
- **ID:** price categories (100 / 150 / 200 / 300 zm). Quaff-test only a category that has a
  single bad potion and only with a cure staged (carrot or unicorn horn for blindness).
- **Keep:** full healing, extra healing, healing (HP + cures); gain level (rise a level; save
  a couple **cursed** gain-level to sink down as a Gehennom escape); gain ability (raise
  stats); object detection; enlightenment (audit intrinsics); speed (haste).
- **Holy water:** pray on a co-aligned altar with potions of water sitting on it (success →
  blessed → holy water), or confuse-read a blessed remove-curse over a stack of separated
  waters. Use holy water to bless the ascension kit.
- **Alchemy:** dip/mix to upgrade healing→extra→full; dilute a potion by dipping into water
  (fountain or while wearing water-walking boots), then bless. Water down and re-bless to
  stretch supply.

### 13.4 Gear and enchanting — safe limits, erodeproof, BUC
- **Enchant armor:** safe to **+5** with blessed scrolls; **above +5 risks vaporizing** the
  piece. Read uncursed scrolls up to +5, then a blessed one at +5 to try for +7 (a +6 result
  is recoverable by disenchanting back to +5).
- **Enchant weapon:** same shape. **+5 is the safe ceiling**; at **+6 or higher a non-cursed
  scroll has a 2/3 chance to evaporate** the weapon. Take it to +5 with uncursed, then a
  blessed at +5.
- **Erodeproof:** read a non-cursed enchant scroll **while confused** to erodeproof and repair
  the item (do this on the cloak of protection to protect its natural AC, and on key armor).
- **Always BUC-test at an altar before wearing/wielding**, then bless the kit (holy water or
  blessed remove-curse).

### 13.5 Spells — the Valkyrie is a non-caster, and that is fine
- Metallic body armor plus a shield impose a heavy spellcasting penalty, so a Valk's casts are
  unreliable. Do not build around spells. The role's +2 emergency bonus permits the occasional
  low-level healing cast only if you forgo gauntlets of power and a metal helm, which we do not.
  We lean on **wands, potions, and scrolls** for every effect a caster would use (identify,
  remove curse, teleport, dig, detection). Spellbooks are low priority; do not risk reading an
  unidentified one (a cursed/high-level book can paralyze or blast you).

### 13.6 Blindfold and telepathy — the ESP scan and gaze defense
- Telepathy senses **non-mindless** monsters while you are **blind**. Source it extrinsically
  (helm of telepathy) or intrinsically (eat a floating eye). Extrinsic overrides intrinsic.
- **The scan:** put on a blindfold to blind yourself, read the ESP map (mind flayers `h`,
  packs, ambushers), then take the blindfold off to move by sight. In Gehennom this is how you
  see round corners before a mind flayer or eel sees you.
- **Gaze defense:** wear the blindfold to fight **Medusa** and **floating eyes** blind, dodging
  the petrify/paralyze gaze; it also blunts an **Archon's** blinding gaze. **Bless** the
  blindfold (anti-curse). Keep the **towel** free for wiping your face (creamed/blinded); use a
  separate blindfold for ESP so both are available.

### 13.7 Curse handling — detect, avoid, remove
- **Detect:** altar BUC test (amber flash = blessed, black = cursed, no flash = uncursed);
  Minetown priest; or the tell that a cursed worn item will not come off and a cursed weapon
  welds to the hand. A dwarven Valk has no innate BUC sense (that is the Priest's edge), so
  altars are our tool.
- **Avoid:** never wear or wield unknown-BUC gear that could be cursed. BUC first at the Mines
  or Valley altar.
- **Remove:** a **blessed** scroll of remove curse uncurses the **whole main inventory**
  (~12 items on average); an **uncursed** one only uncurses **worn + wielded** (trick: also
  wield a junk item and quiver projectiles to catch them). Holy water uncurses and blesses.
  Prayer's blue-aura boon mass-uncurses (less reliable). Keep one blessed remove-curse in an
  **oilskin sack outside the bag of holding** for instant access.

### 13.8 Containers — the bag-of-holding rules
- Never nest a bag of holding inside another bag of holding (it destroys the contents). A
  **cursed** bag of holding degrades what is inside, so keep a **wand of cancellation outside
  it** to uncurse it, and keep the emergency **remove-curse and a scroll of scare monster
  outside the bag** so a bad moment does not lock them away. The bag is the weight solution;
  the sack is the fast-access emergency kit.
