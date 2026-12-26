"""NC equipped item detail parser and conservative action ranking.
Guide coverage is partial: https://www.inven.co.kr/board/aion2/6444/2458
No estimate of cost, odds or combat-power gain is fabricated.
"""
import json
from pathlib import Path
GUIDE=json.loads((Path(__file__).resolve().parent/"docs/guide_rules.json").read_text(encoding="utf-8"))
SLOTS={1:"무기",2:"가더",3:"투구",4:"견갑",5:"흉갑",6:"각반",7:"장갑",8:"장화",9:"펜던트",10:"목걸이",11:"귀걸이1",12:"귀걸이2",13:"반지1",14:"반지2",15:"팔찌1",16:"팔찌2",17:"허리띠",18:"브로치1",19:"망토",20:"브로치2",22:"아뮬렛",23:"룬1",24:"룬2",25:"인장1",26:"인장2"}
PASSIVES={"검성":["노련한 반격","살기 파열","충격 적중"],"수호성":["격앙","모욕의 포효","충격 적중"],"치유성":["찬란한 가호","대지의 은총","주신의 은총"],"권성":["위세","폭주 증폭","충격 적중"]}
WEAPON=["전투 속도","무기 피해 증폭","피해 증폭","위력"]
SOURCE="https://www.inven.co.kr/board/aion2/6444/2458"
def compact(rows):
    if rows is None:return None
    if not isinstance(rows,list) or any(not isinstance(x,dict) for x in rows):raise ValueError("Unknown option list schema")
    return [{k:x[k] for k in ("id","name","value","added","minValue","extra","grade","desc","slotPos") if k in x} for x in rows]
def details(get,api,p,rows,stamp):
    out=[]
    for x in rows:
        if x["slotPos"]>=41:continue
        d=get(api+"equipment/item",dict(p,**{k:x[k] for k in ("id","slotPos","enchantLevel","exceedLevel")}))
        if d.get("name")!=x["name"] or str(d.get("id"))!=str(x["id"]):raise ValueError("Equipped item identity mismatch: "+x["name"])
        if not any(k in d for k in ("mainStats","subStats","soulBindRate")):print("No optional detail fields:",x["name"],flush=True)
        # Not all gear supports soul binding or tuning; missing is not zero.
        out.append({"slot":x["slotPos"],"slot_name":SLOTS.get(x["slotPos"],x["slotPosName"]),"name":x["name"],"level":x["enchantLevel"],"breakthrough":x["exceedLevel"],"grade":x["grade"],"soul_bind_rate":d.get("soulBindRate"),"sub_stats":compact(d.get("subStats")),"main_stats":compact(d.get("mainStats")),"magic_stones":compact(d.get("magicStoneStat")),"god_stones":compact(d.get("godStoneStat"))})
    return {"observed_at":stamp(),"items":out,"expected":sum(x["slotPos"]<41 for x in rows),"source":"NC 장착 장비 상세 조회"}

# 500K is an intermediate management checkpoint. High-tier recommendations
# are observational candidates, not assumed combat-power gains.
M1_SOURCES={
    "gear":"https://www.gametoc.co.kr/news/articleView.html?idxno=104668",
    "amulet":"https://m.inven.co.kr/webzine/wznews.php?idx=324029",
    "tuning":"https://www.inven.co.kr/board/aion2/6444/2458",
    "skills":"https://m.inven.co.kr/board/aion2/6444/2484",
    "stigma":"https://m.inven.co.kr/board/aion2/6444/2487",
    "cap":"https://m.inven.co.kr/webzine/wznews.php?idx=323129",
    "cost":"https://m.inven.co.kr/board/aion2/6444/2489"
}
def advanced_plan(n,detail):
    import hashlib
    from datetime import datetime
    p=n["power"]; high=p>=850000; middle=p>=700000
    gear={x["slot"]:x for x in n.get("gear",[])}
    cards={x["slot"]:x for x in n.get("cards",[])}
    skills=n.get("skills",{}); rule=GUIDE["classes"].get(n["role"],{})
    out=[]
    def add(tag,title,act,rank,mode,desc,*,phase="short",slots=(),note="",sign=None,source=None):
        key=hashlib.sha1(json.dumps(sign if sign is not None else [title,act],ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:10]
        out.append(dict(id="m1_"+tag+"_"+key,title=title,act=act,rank=rank,mode=mode,desc=desc,priority="비교",phase=phase,slots=list(slots),slot_notes={str(k):note for k in slots},source=source))
    def names(items):
        return " · ".join(SLOTS.get(g["slot"],str(g["slot"]))+" "+g["name"]+" +"+str(g["level"])+" / "+str(g["breakthrough"])+"돌" for g in items)
    def group_slots(ids):return [gear[k] for k in ids if k in gear]
    def sign_items(items):return [[g["slot"],g["name"],g["grade"],g["level"],g["breakthrough"]] for g in items]
    missing_cards=[k for k in range(41,51) if k not in cards]
    if missing_cards:
        add("cards_farm","아르카나 미착용 슬롯 확보",f"현재 {10-len(missing_cards)}/10 · 빈 슬롯 {len(missing_cards)}개",1,"파밍 우선","입장 가능한 초월 및 실제 획득·연성 조건을 확인. 기존 유효 카드와 세트 효과 보존.",sign=missing_cards,source=M1_SOURCES["skills"])
    low_cards=[g for g in cards.values() if isinstance(g.get("level"),int) and g["level"]<5]
    if low_cards:
        add("cards","보유 아르카나 +5 보완"," · ".join(g["name"]+" +"+str(g["level"])+"→+5" for g in low_cards),2,"보유 재료 우선","기존 아르카나 세트와 주요 스킬 옵션을 보존. 재연성 및 구매는 별도 판단.",sign=sign_items(low_cards),source=M1_SOURCES["skills"])
    empty_special=[k for k in (18,20,25,26) if k not in gear]
    if empty_special:
        add("empty","빈 브로치·인장 채우기"," · ".join(SLOTS[k] for k in empty_special)+" · 가성비 장착품 비교",3,"파밍·가격 비교","빈 슬롯을 먼저 채우되 무스펠 브로치 일괄 구매나 혈투 장비 재사용을 전제로 하지 않음.",slots=empty_special,note="빈 특수 슬롯 · 우선 확보 검토",sign=empty_special)
    for slot,title in ((22,"아뮬렛"),(17,"허리띠")):
        g=gear.get(slot)
        if not g:
            add("special_"+str(slot),title+" 확보",SLOTS[slot]+" 미착용 · 파밍/획득 확인",4 if slot==22 else 8,"획득 조건 확인","공격·생존 목적에 맞는 장비를 확보한 후 단계별 성장 비교.",slots=[slot],note="미착용 · 확보 검토",source=M1_SOURCES["amulet"])
        elif g["name"] in ("계시의 아뮬렛","고결의 허리띠") and (g["grade"]!="Epic" or g["level"]<10):
            add("special_"+str(slot),title+" 영웅 +10 비교",g["name"]+" · "+{"Epic":"영웅","Unique":"유일","Legend":"전승","Rare":"희귀","Common":"일반"}.get(g["grade"],g["grade"])+" +"+str(g["level"])+" → 영웅 +10 검토",4 if slot==22 else 8,"보유 재료·비용 확인","12/1 신규·복귀 가이드의 첫 성장 목표. 등급 전환 및 강화 재료·성공률 확인 후 단계별 진행. 1M 필수 조건 아님.",slots=[slot],note="영웅 +10 비교 후보",sign=sign_items([g]),source=M1_SOURCES["amulet"])
        elif g["grade"]=="Epic" and g["level"]<10:
            add("special_"+str(slot),title+" 유지·강화 비교",g["name"]+" +"+str(g["level"])+" · 현재 세팅 목적 확인 후 +10 후보",6,"현재 세팅 목적 확인","동명/다른 전투 세팅 선택을 확인하고 PvE·PvP 목적에 맞춰 비교. 특정 장비 교체를 지시하지 않음.",slots=[slot],note="+10 또는 목적별 세팅 비교",sign=sign_items([g]),source=M1_SOURCES["amulet"])
    weak_special=[g for g in group_slots([18,20,25,26]) if g["grade"] in ("Common","Rare","Legend")]
    if weak_special:
        add("special_grade","특수 장비 등급 비교",names(weak_special),6,"파밍·가격 비교","현재 낮은 등급의 브로치·인장을 상위 획득품과 비교. 기존 유효 능력치, 장착 수, 비용을 반드시 확인.",slots=[g["slot"] for g in weak_special],note="상위 특수 장비와 비교",sign=sign_items(weak_special))
    rune=[g for g in group_slots([23,24]) if g["level"]<5]
    if rune:
        add("rune","격돌·전념 룬 보완",names(rune)+" · 기존 재료로 +5 후보",9,"보유 재료 우선","같은 계정의 기존 +5~6룬 착용 사례를 기준으로 비교. 교체용 룬 및 실패 위험 확인.",slots=[g["slot"] for g in rune],note="+5 비교 후보",sign=sign_items(rune))
    categories=[("weapon","무기·가더",[1,2],10),("accessory","공격 장신구",list(range(10,17)),15),("armor","방어구",[3,4,5,6,7,8,19],18)]
    for tag,label,ids,rank in categories:
        rows=group_slots(ids)
        lower=[g for g in rows if g["grade"] in ("Common","Rare","Legend","Unique")]
        if lower:
            add(tag+"_transition",label+" 영웅 전환 비교",names(lower),rank if not high else rank+1,"파밍·교체 견적","원정/성역 획득 후보와 현 장비의 강화·돌파·유효 옵션을 함께 비교. 유일 고돌 장비가 영웅 저강화보다 나을 수 있어 등급만으로 즉시 교체하지 않음. 가능한 계승 및 비용 별도 확인.",slots=[g["slot"] for g in lower],note="현 장비 유지 vs 영웅 교체",sign=sign_items(lower),source=M1_SOURCES["gear"])
        lower_epic=[g for g in rows if g["grade"]=="Epic" and g["level"]<20]
        if lower_epic:
            first=[g for g in lower_epic if g["level"]<15]; second=[g for g in lower_epic if g["level"]>=15]
            focus=(first or second); goal=15 if first else 20
            add(tag+"_enhance",label+" 영웅 강화 비교"," · ".join(SLOTS[g["slot"]]+" +"+str(g["level"])+"→+"+str(goal) for g in focus),rank-2 if high else rank+2,"장기 유지 장비만","영웅 장비는 +20 강화가 가능한 장비가 있으며, 이 과제는 교체하지 않을 장비의 중간 목표 비교다. 아이템 레벨별 강화비 계산기와 실제 보유 재료를 확인. 장비별 예외 및 강화 가능 범위 확인.",slots=[g["slot"] for g in focus],note="유지 영웅 +"+str(goal)+" 비교",sign=sign_items(focus),source=M1_SOURCES["gear"])
        breakthrough=[g for g in rows if g["grade"]=="Epic" and g["level"]>=20 and isinstance(g.get("breakthrough"),int) and 0<=g["breakthrough"]<5]
        if breakthrough:
            depth=min(g["breakthrough"] for g in breakthrough); focus=[g for g in breakthrough if g["breakthrough"]==depth]
            add(tag+"_break",label+" 영웅 저단계 돌파 비교"," · ".join(SLOTS[g["slot"]]+" "+str(depth)+"→"+str(depth+1)+"돌" for g in focus),rank+8,"비용·실측 비교","최저 돌파 단계 부위부터 한 부위씩 비교하는 후보. 영웅 일반 돌파 평균 비용표는 계산기에서 확인하고 대상 장비별 예외와 시세, 강화 선행 조건을 확인. 기존 500K 유일 돌파 환산값을 적용하지 않음.",phase="mid",slots=[g["slot"] for g in focus],note="영웅 "+str(depth)+"→"+str(depth+1)+"돌 비용 비교",sign=sign_items(focus),source=M1_SOURCES["cost"])
    # Guide comparisons use observed skill levels, and preserve valid rolls.
    for kind,title,rank in (("passive","직업 핵심 패시브",12 if middle else 19),("active","주력 액티브",23),("stigma","스티그마",24)):
        gaps=[(k,skills[k],v) for k,v in rule.get(kind,{}).items() if isinstance(skills.get(k),int) and skills[k]<v]
        if gaps:
            subset=gaps[:4]
            add("skill_"+kind,title+" 목표 비교"," · ".join(k+" "+str(a)+"→"+str(b) for k,a,b in subset)+(f" 외 {len(gaps)-len(subset)}개" if len(gaps)>len(subset) else ""),rank,"보유 재료·유효 옵션 보호","직업별 확인된 기존 가이드 목표. 실제 장착·스킬 특화·샤드·아르카나·조율의 동일 효과 중복 없이 검토. 데미지·생존 목적에 따라 우선순위 조정.",phase="short" if kind=="passive" else "long",sign=gaps,source=M1_SOURCES["stigma" if kind=="stigma" else "skills"])
    # Avoid suggesting edits against obsolete or mismatched items.
    details=(detail or {}).get("items",[])
    try:detail_age=(datetime.strptime(n["observed_at"],"%Y-%m-%d %H:%M:%S")-datetime.strptime(detail["observed_at"],"%Y-%m-%d %H:%M:%S")).total_seconds()
    except (ValueError,TypeError,KeyError):detail_age=None
    valid_detail={g["slot"]:g for g in details if g["slot"] in gear and all(g.get(k)==gear[g["slot"]].get(k) for k in ("name","grade","level","breakthrough"))}
    detail_stale=detail_age is None or detail_age>86400
    if detail_stale or any(s in gear and s not in valid_detail for s in (1,2)):
        add("detail","최신 조율·영각 확인","세부 장비 확인 "+str((detail or {}).get("observed_at") or "미수집")+" · NC 갱신 후 비교",7,"정보 확인","기본 착용 장비와 상세 데이터 시각은 다를 수 있음. 오래된 옵션을 현재 옵션으로 단정하지 않음.",sign=[(detail or {}).get("observed_at"),[(s,gear[s]["name"],gear[s]["level"]) for s in (1,2) if s in gear]])
    else:
        for slot in (1,2):
            g=valid_detail.get(slot)
            if not g:continue
            opts=g.get("sub_stats")
            if isinstance(opts,list):
                present={v.get("name") for v in opts}; missing=[k for k in WEAPON if k not in present]
                if missing:
                    add("tune_"+str(slot),SLOTS[slot]+" 공격 조율 검토",g["name"]+" · 부족 "+ " / ".join(missing),17,"유효 줄 보호·비용 확인","검증된 무기·가더 공격 옵션 후보. 조율 가능한 옵션 및 잠금·재료 비용 확인 후 한 줄씩 실측. 기존 핵심 옵션 제거 금지.",phase="mid",slots=[slot],note="공격 조율 부족 옵션 확인",sign=[sign_items([g]),missing],source=M1_SOURCES["tuning"])
            try:rate=float(str(g.get("soul_bind_rate")).replace("%",""))
            except (ValueError,TypeError):rate=None
            if rate is not None and 0<=rate<100:
                add("bind_"+str(slot),SLOTS[slot]+" 영각 보완 비교",g["name"]+" · 영각 "+format(rate,"g")+"%",20,"재료·비용 확인","영각 수치가 100% 미만인 현재 장비만 표시. 실제 성장량은 다음 관측으로 확인.",phase="mid",slots=[slot],note="영각 "+format(rate,"g")+"% · 비교",sign=[sign_items([g]),rate],source=M1_SOURCES["tuning"])
    pendant=gear.get(9)
    if pendant and pendant["level"]<20:
        add("pendant","펜던트 성장 비교",pendant["name"]+" +"+str(pendant["level"])+" · 다음 강화 및 등급 전환 조건 확인",27,"보유 재료·비용 확인","펜던트 성장 및 등급 전환은 장기 후보. 정확한 단계별 비용·성공률 및 전투력 적용 확인.",phase="mid",slots=[9],note="펜던트 성장·비용 검토",sign=sign_items([pendant]),source=M1_SOURCES["cap"])
    if high:
        over=[g for g in group_slots([1,2]) if g["grade"]=="Epic" and g["level"]>=20 and 5<=g["breakthrough"]<7]
        if over:
            add("highbreak","무기·가더 6~7돌 후순위 비교",names(over)+" · 다음 1단계만 검토",80,"고비용 · 마지막 후보","7돌파 확장 이후 추가 재료 수급이 필요. 하위 단계 강화·내실·교체 대비 키나 효율을 실측한 뒤 검토. 기본 경로에 합산하지 않음.",phase="long",slots=[g["slot"] for g in over],note="6~7돌 고비용 후순위",sign=sign_items(over),source=M1_SOURCES["cap"])
    titles=n.get("title_count");total=n.get("title_total"); gods=n.get("stats",{}).get("주신 스탯")
    add("inner","내실·타이틀·데바니온 점검",f"주신 스탯 {gods if gods is not None else '미확인'} · 타이틀 {titles}/{total} · 보유 재료와 미완료 항목 확인",14,"무료·보유 재료 우선","만신전·펫 이해도·데바니온은 NC에서 모든 세부 조건이 보이지 않음. 게임에서 실제 미완료 및 증가치를 확인하고 무료·보유 재료부터 진행.",sign=[gods,titles,n.get("deva")])
    add("profile","날개·펫·만신전 성장 확인",f"날개 {n.get('wing','미확인')} · 펫 {n.get('pet','미확인')}",40,"수동 확인","장착 이름만 확인된 항목. 보유 효과와 성장 수치 및 비용을 게임 내에서 확인. 임의의 전투력 증가량을 합산하지 않음.",phase="long")
    return sorted(out,key=lambda t:t["rank"])

def plan(n,detail):
    if n["power"]>=1000000:return [{"id":"maintain","title":"1M 목표 달성","desc":"추가 성장 추천 중단 · 유지 및 실전 세팅 관리","priority":"완료","rank":999,"mode":"완료"}]
    if n["power"]>=500000:return advanced_plan(n,detail)
    t=[]
    def add(i,title,act,rank,mode,desc,priority="후보"):
        t.append(dict(id=i,title=title,act=act,rank=rank,mode=mode,desc=desc,priority=priority))
    power=n["power"];cards=n["cards"];gear={x["slot"]:x for x in n["gear"]};rule=GUIDE["classes"].get(n["role"],{});passives=list(rule.get("passive",{}))[:3]
    if power>=400000 and len(cards)<10:add("nc_new_cards","추가 아르카나 파밍",f"현재 {len(cards)}개 → 빈 슬롯 확보",1,"파밍 우선","400K 통과 후 게임 내 실제 입장 가능 여부 확인.")
    if power<400000:add("gate","400K 이후 추가 아르카나",f"400K까지 {400000-power:,} · 입장 조건 확인",999,"잠김","400K 목표를 먼저 달성.","잠김")
    weak=[x for x in cards if x["level"]<5 and x["slot"]<=46]
    if weak:add("nc_cards_"+"_".join(str(x["slot"])+"-"+str(x["level"]) for x in weak),"기초 아르카나 강화"," · ".join(x["name"]+" +"+str(x["level"])+"→+5" for x in weak),5,"보유 재료 우선","보유 재료가 있을 때 먼저 실행. 재료 구매 전 비용 확인.")
    if len(cards)<6:add("nc_cards_farm","기초 아르카나 파밍",f"현재 {len(cards)}개 · 빈 기초 슬롯 확보",6,"파밍 우선","입장 가능한 던전 확인.")
    dv=n["deva"];pending=[k for k in ("마르쿠탄","유스티엘") if dv.get(k,152)<152]
    if pending:add("nc_deva","데바니온 보유 재료 사용"," · ".join(k+" "+str(dv[k])+"/152" for k in pending),10,"보유 재료 우선","보유 재료 및 실제 열 수 있는 노드 확인. 구매 지시 아님.")
    if passives:
        low=[k for k in passives if k in n["skills"] and n["skills"][k]<rule["passive"][k]]
        if low:add("nc_passive","직업 핵심 패시브 보완"," · ".join(k+" "+str(n["skills"][k])+"→"+str(rule["passive"][k]) for k in low),13,"보유 재료·교체 시","2484 클래스별 최종 목표. 500K 필수조건은 아니며 조율·아르카나 중 실제 부족한 원인을 우선 비교.")
    for kind, label, rank in (("stigma","스티그마",12),("active","주력 액티브",16)):
        low=[(k,v) for k,v in rule.get(kind,{}).items() if k in n["skills"] and n["skills"][k]<v]
        if low:
            add("nc_"+kind+"_"+n["role"],label+" 부족 레벨 확인"," · ".join(k+" "+str(n["skills"][k])+"→"+str(v) for k,v in low[:3]),rank,"보유 재료 우선","가이드의 해당 직업 목표치. 현 장착·특화·샤드 및 실제 비용 확인. "+("2487" if kind=="stigma" else "2484"))
    for slot, target in rule.get("arcana",{}).items():
        card=next((x for x in cards if x["slot"]==int(slot)),None)
        if card and not card["name"].startswith(target["set"]):
            add("nc_set_"+slot,card["name"]+" 세트 비교",target["set"]+" 계열이 가이드 추천 · 기존 카드 옵션과 비용 먼저 비교",40,"교체 보류·비교","2484 해당 클래스 추천 세트. 현 카드 폐기나 재연성 지시 아님.")
    if detail:
        for g in detail["items"]:
            if g["sub_stats"] is None:continue
            present={x.get("name") for x in g["sub_stats"]}
            slot=g["slot"]; target=WEAPON if slot in (1,2) else passives if slot in (3,4,5,6,7,8,19) else []
            miss=[x for x in target if x not in present]
            keep=[x for x in target if x in present]
            rate=g.get("soul_bind_rate")
            try:rate=float(str(rate).replace("%",""))
            except (ValueError,TypeError):rate=None
            if rate is not None and 0<=rate<100 and slot in (1,2):
                add("nc_bind_"+str(slot)+"_"+str(rate),g["slot_name"]+" 영각 점검",f'{g["name"]} · 영각 {rate:g}% → 재료·비용 확인',18,"비용 확인 후","영각율 부족 확인. 성공률·상승량·소모량 미확인.")
            if miss and slot in (1,2):
                add("nc_tune_"+str(slot)+"_"+"-".join(miss),g["slot_name"]+" 공격 조율",g["name"]+" · "+miss[0]+" 확보 후보",20+(0 if slot==1 else 1),"조율 비용 비교","보존: "+(" / ".join(keep) or "확인된 핵심 옵션 없음")+" · 부족: "+" / ".join(miss)+" · 무기/가더 교체 가능성 및 옵션 잠금 비용 먼저 확인.")
            elif miss and slot in (3,4,5,6,7,8,19):
                add("nc_tune_"+str(slot)+"_"+"-".join(miss),g["slot_name"]+" 패시브 조율",g["name"]+" · "+miss[0]+" 비교 후보",55+len(keep),"교체 시 비교","보존: "+(" / ".join(keep) or "—")+" · 다른 후보: "+" / ".join(miss)+" · 등급·제작/던전별 가능 옵션과 비용 확인 전 재조율 금지.")
    else:add("nc_detail_pending","영각·조율 데이터 확인","장비 세부 정보 미수집",90,"검증 대기","예전 옵션을 최신으로 가정하지 않음.")
    weakacc=[g for k,g in gear.items() if k in (10,11,12,13,14) and g["level"]<12]
    if weakacc:add("nc_accessory","저강화 장신구 비용 비교"," · ".join(g["name"]+" +"+str(g["level"]) for g in weakacc),30,"가격 비교 후","보유 재료 또는 저가 대체품 비교. +12는 자체 점검 기준이며 강화 지시 아님.")
    empty=[SLOTS[k] for k in (18,20,25,26) if k not in gear]
    if empty:add("nc_empty_special","빈 특수 장비 슬롯 확인"," / ".join(empty),28,"파밍·가격 비교","직접 제작/파밍과 거래소 가격 비교. 세공 선투자 금지.")
    add("nc_hold","고비용 돌파·방어구 재조율 보류","실측 효율 또는 보유 재료 확인 전 지출 보류",999,"보류","전투력 상승/키나 미확인. 추천 순서는 보유재료·입장 조건·가이드 기반 후보 순서.","보류")
    return sorted(t,key=lambda x:x["rank"])
