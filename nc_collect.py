"""Low-volume read-only NC public character lookup. No credentials, proxies or retries.
Stop on access restrictions or invalid upstream data. Preserve all ATool history.
"""
import json, re, time, urllib.request, urllib.parse, urllib.error, sys, os
from pathlib import Path
from datetime import datetime, timezone, timedelta
from nc_import import normalize
from nc_tuning import details as fetch_details, plan

ROOT=Path(__file__).resolve().parent
STATE=ROOT/"docs/state.json"
HISTORY=ROOT/"nc_observations.json"
BASE="https://aion2.plaync.com"
SEARCH="/ko-kr/api/search/aion2/search/v2/character"
API="/api/character/"
KST=timezone(timedelta(hours=9))
NAMES=["쿠아시지","미아","올리브영","아이시스","고려은단","히메지마","안다르"]
def now(): return datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
def write(p,x):
    tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(p)
def get(path,params):
    time.sleep(2)
    url=BASE+path+"?"+urllib.parse.urlencode(params)
    with urllib.request.urlopen(url,timeout=20) as r:
        if r.status!=200: raise RuntimeError("Unexpected HTTP "+str(r.status))
        data=json.load(r)
        if not isinstance(data,dict): raise ValueError("Invalid JSON structure")
        return data
def lookup(name):
    data=get(SEARCH,{"keyword":name,"race":1,"serverId":1012})
    rows=[x for x in data["list"] if re.sub(r"<[^>]+>","",x["name"])==name and x["serverId"]==1012]
    if len(rows)!=1: raise ValueError("Unique character not found: "+name)
    return urllib.parse.unquote(rows[0]["characterId"])
def changes(old,new):
    out=[]
    for field in ("gear","cards"):
        a={x["slot"]:x for x in old.get(field,[])};b={x["slot"]:x for x in new.get(field,[])}
        for k in sorted(a.keys()|b.keys()):
            if a.get(k)!=b.get(k):
                out.append({"kind":field,"target":str(k),"before":a.get(k),"after":b.get(k)})
    for field in ("skills","deva","stat_components"):
        a=old.get(field,{});b=new.get(field,{})
        for k in sorted(a.keys()|b.keys()):
            if a.get(k)!=b.get(k):out.append({"kind":field,"target":k,"before":a.get(k),"after":b.get(k)})
    for field in ("title_count","pet","wing"):
        if old.get(field)!=new.get(field):out.append({"kind":field,"target":field,"before":old.get(field),"after":new.get(field)})
    return out
def tasks(c,n):
    if n["power"]>=1000000:return [{"id":"maintain","title":"1M 목표 달성","desc":"추가 성장 추천 중단 · 유지 관리","priority":"완료"}]
    t=[]
    def add(i,title,desc,priority="후보"):t.append(dict(id=i,title=title,desc=desc,priority=priority))
    cards=n["cards"]
    if n["power"]>=400000 and len(cards)<10:add("new_cards","빈 아르카나 슬롯 확보","게임 내 입장 조건 및 빈 슬롯 확인")
    elif n["power"]<400000:add("gate","400K 이후 신규 아르카나","현재 전투력 "+str(n["power"])+" · 게임 내 조건 확인","잠김")
    if any(x["level"]<5 and not re.search("열쇠|모래시계|주사위|등불",x["name"]) for x in cards):add("cards_upgrade","보유 아르카나 강화","보유 재료로 +5 미만 카드 비교")
    if len(cards)<6:add("basic_cards","기초 아르카나 확보","현재 "+str(len(cards))+"개")
    add("deva","데바니온 보유 재료 확인","마르쿠탄·유스티엘 진행도 및 재료 확인")
    add("god","주신 스탯 점검","현재 "+str(n["stats"]["주신 스탯"])+" · 무료 내실 후보")
    add("nc_tuning_check","조율·영각 세부값 확인","NC 기본 조회에는 미포함. 과거 조율 기록은 참고만 하고 재조율 전 확인")
    return t

def publish_gear_history(state,hist,limit=15):
    """Compact NC-only equipment events for the public dashboard; no additional API calls."""
    obs=hist.get("observations",{})
    by_name={c["name"]:[] for c in state["characters"]}
    for event in reversed(hist.get("events",[])):
        name=event.get("name")
        if name not in by_name or len(by_name[name])>=limit:continue
        equipment=[x for x in event.get("changes",[]) if x.get("kind")=="gear"]
        if not equipment:continue
        rows=[]
        for x in equipment:
            before,after=x.get("before"),x.get("after")
            try:slot=int(x["target"])
            except (KeyError,ValueError,TypeError):continue
            if not (isinstance(before,dict) or isinstance(after,dict)):continue
            rows.append({"slot":slot,"before":before,"after":after})
        if not rows:continue
        by_name[name].append({"at":event["at"],"before":event["before"],"after":event["after"],"delta":event["delta"],"changes":rows,"other_changes":len(event.get("changes",[]))-len(equipment)})
    for c in state["characters"]:
        prior=obs.get(c["name"],[])
        if not prior and not c.get("nc_observation"):continue
        c["nc_gear_history"]={"from":prior[0].get("observed_at") if prior else c.get("nc_observation",{}).get("observed_at"),"events":by_name[c["name"]]}

def gear_history_only():
    state=json.loads(STATE.read_text(encoding="utf-8"))
    hist=json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else {"observations":{},"events":[]}
    publish_gear_history(state,hist)
    state["target_power"]=1000000
    state["milestones"]=[400000,500000,700000,850000,1000000]
    # Rebuild recommendations from cached NC snapshots when UI/goal changes; no network requests.
    for c in state["characters"]:
        if c.get("nc_observation"):
            c["tasks"]=plan(c["nc_observation"],c.get("nc_detail"))
            c["nc_tasks_current"]=True
    write(STATE,state)
    print("Updated NC equipment history and growth recommendations without network requests",flush=True)

def collect():
    s=json.loads(STATE.read_text(encoding="utf-8"))
    if s.get("nc_paused"):
        # Only resume the known parser defect, never an access denial or network error.
        if s.get("message","").endswith("ValueError: Unknown item detail schema") and os.environ.get("GITHUB_EVENT_NAME")=="push":
            s.pop("nc_paused",None)
        else:
            print("NC pause active; no requests");return
    hist=json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else {"observations":{},"events":[]}
    count=0; error=None; detail_count=0
    for name in NAMES:
        c=next(x for x in s["characters"] if x["name"]==name)
        try:
            cid=c.get("nc_character_id") or lookup(name)
            p={"lang":"ko","characterId":cid,"serverId":1012}
            info=get(API+"info",p);eq=get(API+"equipment",p)
            n=normalize(info,eq,now())
            if n["name"]!=name or n["role"]!=c["role"]:raise ValueError("Character identity mismatch")
            n["source"]="NC 공식 홈페이지 원본 조회"
            old=c.get("nc_observation")
            previous_detail=c.get("nc_detail")
            full=os.environ.get("GITHUB_EVENT_NAME")!="schedule" or datetime.now(KST).hour==3
            same_gear=old and old.get("gear")==n["gear"]
            # Active 500K–1M characters need fresh tuning evidence even when equipment is unchanged.
            # Keep the existing hourly schedule and request pacing; refresh their detail at most every 12h absent changes.
            try:
                detail_hours=(datetime.strptime(n["observed_at"],"%Y-%m-%d %H:%M:%S")-datetime.strptime(previous_detail["observed_at"],"%Y-%m-%d %H:%M:%S")).total_seconds()/3600
            except (TypeError,ValueError,KeyError):
                detail_hours=float("inf")
            active_detail_due=500000<=n["power"]<1000000 and detail_hours>=12
            if full or n["power"]<500000 or active_detail_due or not previous_detail or not same_gear:
                detail=fetch_details(get,API,p,eq["equipment"]["equipmentList"],now)
                detail_count+=1
            else:
                detail=previous_detail
            if detail:
                c["nc_detail"]=detail
                n["missing"]=[x for x in n["missing"] if x!="개별 장비 조율·영각 실제 값"]
                if any(g["sub_stats"] is None or g["soul_bind_rate"] is None for g in detail["items"]):
                    n["missing"].append("일부 장비 옵션 미제공")
                n["item_details_observed_at"]=detail["observed_at"]
            c.setdefault("legacy_atool",{"power":c["power"],"updated_after":c["updated_after"],"details":c["details"]})
            c["nc_character_id"]=cid
            c["nc_observation"]=n
            series=c.setdefault("nc_series",[])
            series.append({"at":n["observed_at"],"power":n["power"]})
            c["previous_power"]=old["power"] if old else None
            if old:
                ch=changes(old,n)
                if previous_detail and detail and detail["observed_at"]!=previous_detail["observed_at"]:
                    a={g["slot"]:g for g in previous_detail["items"]};b={g["slot"]:g for g in detail["items"]}
                    for k in sorted(a.keys()|b.keys()):
                        for field in ("soul_bind_rate","sub_stats","magic_stones","god_stones"):
                            v=(a.get(k) or {}).get(field);w=(b.get(k) or {}).get(field)
                            if v!=w:ch.append({"kind":field,"target":str(k),"before":v,"after":w})
                if ch or old["power"]!=n["power"]:
                    hist["events"].append({"name":name,"at":n["observed_at"],"before":old["power"],"after":n["power"],"delta":n["power"]-old["power"],"changes":ch,"status":"NC 관측 · 조율/최종 스탯 미확인, 개별 기여 학습 제외"})
            hist["observations"].setdefault(name,[]).append({**n,"item_details":detail if detail and (not previous_detail or detail["observed_at"]!=previous_detail["observed_at"]) else None})
            c["power"]=n["power"];c["updated_after"]=n["observed_at"];c["last_attempt"]="NC 조회 확인"
            c.setdefault("legacy_tasks",c.get("tasks",[]));c["tasks"]=plan(n,detail)
            c["nc_tasks_current"]=True
            count+=1;print(name,n["power"],"OK",flush=True)
        except Exception as e:
            error=type(e).__name__+": "+str(e)
            c["last_attempt"]="NC 수집 중단: "+error
            s["nc_paused"]=True
            print("STOP",name,error,flush=True);break
    s["nc_last_cycle"]=now();s["nc_count"]=count;s["nc_detail_count"]=detail_count
    s["message"]="NC 원본 조회 "+str(count)+"/7명"+(" · 중단: "+error if error else " · 장비 상세 "+str(detail_count)+"명 확인")
    s["paused"]=bool(error)
    s["next_run"]=None
    publish_gear_history(s,hist)
    write(HISTORY,hist);write(STATE,s)
    print(s["message"],flush=True)
if __name__=="__main__":
    if "--gear-history-only" in sys.argv:gear_history_only()
    else:collect()
