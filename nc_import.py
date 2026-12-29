"""Offline import of NC profile/equipment JSON supplied by the owner.
No network calls. Does not mix NC observations with historical ATool model.
Usage: python nc_import.py info.json equipment.json --observed-at "2026-12-14 10:29:31"
"""
import argparse,json
from pathlib import Path
from datetime import datetime
from collections import Counter

GODS={"Justice","Freedom","Illusion","Life","Time","Destruction","Death","Wisdom","Destiny","Space"}
def read(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def normalize(info,eq,observed_at):
    datetime.strptime(observed_at,"%Y-%m-%d %H:%M:%S")
    p=info["profile"]
    assert p["serverId"]==1012 and type(p["combatPower"]) is int and p["combatPower"]>=0
    stat=info["stat"]["statList"]
    by={x["type"]:x for x in stat}
    assert GODS<=by.keys(), "Incomplete god stats"
    rows=eq["equipment"]["equipmentList"]
    assert rows and len({x["slotPos"] for x in rows})==len(rows)
    skills=eq["skill"]["skillList"]
    assert skills and len({x["id"] for x in skills})==len(skills)
    def item(x): return {"name":x["name"],"level":x["enchantLevel"],"breakthrough":x["exceedLevel"],"slot":x["slotPos"],"grade":x["grade"]}
    return {"source":"NC official profile (owner supplied)","observed_at":observed_at,"name":p["characterName"],"role":p["className"],"power":p["combatPower"],
       "stats":{"아이템 레벨":by["ItemLevel"]["value"],"주신 스탯":sum(by[k]["value"] for k in GODS)},
       "stat_components":{x["name"]:x["value"] for x in stat},
       "item_icons":{str(x["slotPos"]):x["icon"] for x in rows if isinstance(x.get("icon"),str)},
       "stat_effects":{x["name"]:x.get("statSecondList") for x in stat if isinstance(x.get("statSecondList"),list)},
       "gear":[item(x) for x in rows if x["slotPos"]<41],
       "cards":[item(x) for x in rows if x["slotPos"]>=41],
       "skills":{x["name"]:x["skillLevel"] for x in skills},
       "deva":{x["name"]:x["openNodeCount"] for x in info["daevanion"]["boardList"]},
       "title_count":info["title"]["ownedCount"],"title_total":info["title"]["totalCount"],
       "pet":eq["petwing"]["pet"]["name"],"wing":eq["petwing"]["wing"]["name"],
       "pet_info":{k:eq["petwing"]["pet"].get(k) for k in ("level","icon")},"wing_info":{k:eq["petwing"]["wing"].get(k) for k in ("enchantLevel","grade","icon")},
       "missing":["개별 장비 조율·영각 실제 값","최종 공격력·피증·무피증·전속·강타","스티그마 샤드"]}
def apply(state,n):
    c=next(c for c in state["characters"] if c["name"]==n["name"])
    assert c["role"]==n["role"]
    prior=c.get("nc_observation")
    if prior and n["observed_at"]<prior["observed_at"]: raise ValueError("Older observation")
    c.setdefault("legacy_atool",{"power":c["power"],"updated_after":c["updated_after"],"details":c["details"]})
    c["nc_observation"]=n
    hist=c.setdefault("nc_series",[])
    if not hist or hist[-1]["at"]!=n["observed_at"]:
        hist.append({"at":n["observed_at"],"power":n["power"]})
    else: hist[-1]["power"]=n["power"]
    c["power"]=n["power"]
    c["updated_after"]=n["observed_at"]
    c["previous_power"]=hist[-2]["power"] if len(hist)>1 else None
    c["last_attempt"]="NC 원본 확인 (수동 제공)"
    # Historical ATool details and learned observations are intentionally not overwritten.
    state["message"]="NC 원본 확인 "+str(sum(bool(x.get("nc_observation")) for x in state["characters"]))+"/7명 · 자동 수집 미활성"
    state["paused"]=True
    state["next_run"]=None
    return state
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("info");a.add_argument("equipment");a.add_argument("--observed-at",required=True)
    a.add_argument("--state",default="docs/state.json")
    args=a.parse_args()
    s=apply(read(args.state),normalize(read(args.info),read(args.equipment),args.observed_at))
    p=Path(args.state);tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(p)
