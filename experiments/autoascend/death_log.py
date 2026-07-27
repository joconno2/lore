"""DEATH FORENSICS (2026-07-24, Jim: fine-grained step-by-step death logging). Runs the full committed stack
(food_planner+corridor_fight+wear_safe) as a real Val-Dwa (character= forced, the role bug that bit the gear
probe), and records for each game:
  - a ROLLING BUFFER of the last N env-steps: (turn, action, message, HP/maxHP, AC, depth, x, y, hunger,
    #adjacent monsters, #visible monsters) -- the play-by-play into the death.
  - a full FINAL SNAPSHOT (taken each GlobalLogic.update, last-alive kept): all blstats, the full bag (every
    inventory item text), and worn gear per slot.
  - the death: category (parsed from the message tail), killer, the raw death messages.
Dumped as one JSON per seed for offline breakdown.
"""
import os, sys, json
os.environ["LORE_ROLE"]="Val-Dwa-Fem-Law"; os.environ["LORE_MAXTURN"]="50000"
for k in ("LORE_UNSTICK","LORE_NOMELEE","LORE_CRASHREC","LORE_POISONWIS","LORE_ANTISTUCK","LORE_SOKOPATCH","LORE_SOKOFIX","LORE_EATFRESH","LORE_EXCAL"):
    os.environ[k]="1"
import monster_avoid,safe_eat,no_kick_shop,threat_combat,shop_engrave_guard,excalibur_fix,no_melee_petrifiers,hp_discipline,grab_mithril,no_unknown_cloak,wear_now,soko_no_dig,soko_clear_monsters,swarm_chokepoint,excalibur_route,emergency_pray,low_hp_emergency,food_planner,descent_timer,focus_fire,corridor_fight,wear_safe
for m in (monster_avoid,safe_eat,no_kick_shop,threat_combat,shop_engrave_guard,excalibur_fix,no_melee_petrifiers,hp_discipline): m.apply()
import lore_patches; lore_patches.apply_wear_body_upgrade(); no_unknown_cloak.apply(); wear_now.apply(); grab_mithril.apply(); soko_no_dig.apply(); soko_clear_monsters.apply(); swarm_chokepoint.apply(); excalibur_route.apply(); emergency_pray.apply(); low_hp_emergency.apply(); food_planner.apply(); descent_timer.apply(); focus_fire.apply(); corridor_fight.apply(); wear_safe.apply()
# the ENV-FLAG levers aa_profile.py applies from LORE_* -- death_log builds the env directly so it MUST apply
# them by hand or it runs a crippled stack (missing crash_recovery/antistuck/unstick/eat_fresh -> inflates
# crashes+starvation). Order matters: apply_antistuck LAST so it is the OUTERMOST handle_exception.
lore_patches.apply_unstick_dl1(); lore_patches.apply_crash_recovery(); lore_patches.apply(); lore_patches.apply_sokoban_fix(); lore_patches.apply_petrifier_avoidance(); lore_patches.apply_poison_wisdom(); lore_patches.apply_eat_fresh(); lore_patches.apply_antistuck()

import gym, nle
import nle.nethack as nh
from autoascend import global_logic as _gl
from autoascend.item import flatten_items

seed=int(sys.argv[1]); OUT=sys.argv[2]; N=int(sys.argv[3]) if len(sys.argv)>3 else 30
# blstats index map (NetHackChallenge order)
IX=dict(x=0,y=1,str=3,dex=4,con=5,score=9,hp=10,mhp=11,depth=12,gold=13,energy=14,ac=16,xl=18,time=20,hunger=21)

env=gym.make("NetHackChallenge-v0", character="Val-Dwa-Fem-Law")
try: env.seed(seed,seed)
except Exception: pass
ACTIONS=None
for _src in (lambda: env.unwrapped.actions, lambda: env.actions, lambda: env._actions):
    try:
        ACTIONS=[a.name if hasattr(a,'name') else str(a) for a in _src()]; break
    except Exception: pass

BUF=[]; MSGS=[]
def _adj_vis(glyphs, x, y):
    adj=vis=0
    H,W=glyphs.shape
    for yy in range(H):
        pass
    for dy in range(-1,2):
        for dx in range(-1,2):
            if dy==0 and dx==0: continue
            yy,xx=y+dy,x+dx
            if 0<=yy<H and 0<=xx<W and nh.glyph_is_monster(glyphs[yy,xx]): adj+=1
    return adj

_orig_step=env.step
def _hook(a):
    r=_orig_step(a)
    try:
        obs=r[0]; b=obs["blstats"]; g=obs["glyphs"]
        msg=bytes(obs["message"]).decode("latin1").strip("\x00").strip()
        if msg and (not MSGS or MSGS[-1]!=msg):
            MSGS.append(msg)
            if len(MSGS)>16: MSGS.pop(0)
        x,y=int(b[IX["x"]]),int(b[IX["y"]])
        rec=dict(t=int(b[IX["time"]]), act=(ACTIONS[a] if ACTIONS and a<len(ACTIONS) else a),
                 msg=msg[:60], hp=int(b[IX["hp"]]), mhp=int(b[IX["mhp"]]), ac=int(b[IX["ac"]]),
                 dl=int(b[IX["depth"]]), x=x, y=y, hs=int(b[IX["hunger"]]), adj=_adj_vis(g,x,y))
        BUF.append(rec)
        if len(BUF)>N: BUF.pop(0)
    except Exception: pass
    return r
env.step=_hook

SNAP={}
_orig_upd=_gl.GlobalLogic.update
def _upd(self):
    r=_orig_upd(self)
    try:
        a=self.agent; b=a.blstats; it=a.inventory.items
        def nm(x):
            try: return x.text if x else None
            except: return None
        bag=[]
        for x in flatten_items(a.inventory.items):
            try: bag.append(x.text)
            except Exception: pass
        SNAP.clear()
        SNAP.update(dict(
            hp=int(b.hitpoints), mhp=int(b.max_hitpoints), ac=int(b.armor_class),
            xl=int(b.experience_level), dl=int(b.depth), hunger=int(b.hunger_state),
            str=int(b.strength), dex=int(b.dexterity), con=int(b.constitution),
            gold=int(b.gold), turn=int(b.time),
            gear=dict(weapon=nm(it.main_hand), off_hand=nm(it.off_hand), suit=nm(it.suit),
                      cloak=nm(it.cloak), helm=nm(it.helm), gloves=nm(it.gloves), boots=nm(it.boots), shirt=nm(it.shirt)),
            bag=bag))
    except Exception: pass
    return r
_gl.GlobalLogic.update=_upd

w=__import__("autoascend.env_wrapper",fromlist=["EnvWrapper"]).EnvWrapper(env,agent_args=dict(panic_on_errors=False,verbose=False))
try: w.main()
except BaseException as e: SNAP["end_exc"]=repr(e)[:100]
s=w.get_summary()

tail=" || ".join(MSGS[-6:]).lower()
cat="other"
if "faint" in tail or "starv" in tail or "lack of food" in tail: cat="starvation"
elif "petrif" in tail or "turn to stone" in tail or "stiffen" in tail: cat="petrification"
elif "drown" in tail: cat="drowning"
elif "killed by" in tail or "you die" in tail or "destroyed by" in tail: cat="combat"
# killer
killer=""
for m in reversed(MSGS):
    ml=m.lower()
    if "killed by" in ml or "destroyed by" in ml:
        killer=m; break

json.dump(dict(seed=seed, death_cat=cat, killer=killer[:80], death_msgs=MSGS[-6:],
               max_depth=s.get("level_num"), turns=s.get("turns"),
               final=SNAP, last_steps=BUF, counters=dict(lore_patches.COUNTERS)), open(OUT,"w"), default=str)
print("DONE")
