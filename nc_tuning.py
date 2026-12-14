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
def plan(n,detail):
    if n["power"]>=500000:return [{"id":"maintain","title":"500K 주차 완료","desc":"추가 투자 없이 일일·주간 파밍 유지","priority":"완료","rank":999,"mode":"완료"}]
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
