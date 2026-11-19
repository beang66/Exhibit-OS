"""Create a deterministic, clearly assumed CASE-001 spatial concept seed.

Based on Notion CASE-001 zone areas; not an approved physical layout.
"""
from __future__ import annotations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rectangle(x1, y1, x2, y2):
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]

# 20 m by 15 m is ASSUMED; NOT a surveyed building footprint.
# Note: Z03 deliberately uses a connected 6-vertex L-shaped polygon.
ZONES = [
    ("Z01", "실루엣", "ZN-ENT", 6, rectangle(0, 9, 2, 12), "현대적 피지컬 AI는 작업을 수행하는 실체다."),
    ("Z02", "왜 지금인가", "ZN-INT", 6, rectangle(2, 9, 4, 12), "반복적이고 위험한 현장 업무를 인간 중심의 자동화로 재해석한다."),
    ("Z03", "로봇의 몸을 해부하다", "ZN-ANT", 24, [[4,9],[9,9],[9,15],[6,15],[6,12],[4,12]], "구동·센싱·그리퍼를 이해하면 로봇의 실행 능력을 이해할 수 있다."),
    ("Z04", "AI가 몸을 얻다", "ZN-THR", 30, rectangle(9,9,14,15), "인식-판단-행동이 한 시스템으로 연결된다."),
    ("Z05", "시프트 시작: Atlas 코어", "ZN-DEM", 78, rectangle(0,0,13,6), "기술을 관람객 앞에서 실제 업무 가치로 번역한다."),
    ("Z06", "스마트 팩토리 네트워크", "ZN-APP", 36, rectangle(14,9,20,15), "로봇 단품이 아니라 공장 전체의 연결된 운영 체계를 제안한다."),
    ("Z07", "로봇에게 가르치기", "ZN-EXP", 18, rectangle(0,12,6,15), "관람객의 판단이 AI가 학습하고 반응하는 원리를 이해하게 돕는다."),
    ("Z08", "다음 공장", "ZN-VIS", 6, rectangle(13,0,15,3), "사람은 더 의미 있는 업무에 집중하고 기술은 안전하고 유연한 산업을 돕는다."),
    ("Z09", "다음 협력의 시작", "ZN-LNG", 21, rectangle(13,3,20,6), "방문을 B2B 도입/협업 논의로 연결한다."),
    ("Z00", "공용 관람동선", "ZN-COR", 60, rectangle(0,6,20,9), "모든 관람객이 핵심 장면을 명확히 인지하고 접근한다."),
    ("BOH", "장비 충전·정비·운영", "ZN-BOH", 15, rectangle(15,0,20,3), "장비를 안전하게 운영하고 콘텐츠 오류를 복구한다."),
]

# Main walkway centerline is assumed; internal branches indicate circulation
# hypotheses, not certified clear routes or accessible doors.
POINTS = {
 "ENT": [0,7.5], "H01": [1,7.5], "H02": [3,7.5], "H03": [6,7.5], "H04": [7,7.5],
 "H05": [11.5,7.5], "H06": [16.5,7.5], "H07": [17.5,7.5], "EXIT": [20,7.5],
 "A01": [1,10.5], "A02": [3,10.5], "A03": [6,10.5], "A04": [9.6,10.3],
 "A05": [10,5], "A06": [17,12], "A07": [3,13.5], "A08": [14,1.5],
 "A09": [16.5,4.5], "ABOH": [17.5,1.5],
}
EDGES = [("ENT","H01"),("H01","H02"),("H02","H03"),("H03","H04"),
         ("H04","H05"),("H05","H06"),("H06","H07"),("H07","EXIT"),
         ("H01","A01"),("H02","A02"),("H03","A03"),("H05","A04"),
         ("H04","A05"),("H06","A09"),("H07","A06"),
         ("A02","A07"),("A09","A08"),("A09","ABOH")]
ACCESS = {"Z01":"A01","Z02":"A02","Z03":"A03","Z04":"A04","Z05":"A05",
          "Z06":"A06","Z07":"A07","Z08":"A08","Z09":"A09","BOH":"ABOH","Z00":"H04"}

obj = {
 "schema_version":"0.3.0",
 "project_id":"PJT-011", "case_id":"CASE-001", "revision":1,
 "lifecycle":"concept_unapproved", "geometry_unit":"m", "coordinate_system":"local_xy_m_z_up",
 "source_data":{"notion_db":"collection://41c95143-816a-81e0-a24d-000bbda1ae37","record_count":11,
   "verified_fields":["Zone ID","면적㎡","핵심 메시지","Zone Code"],"source_date":"2026-11-19"},
 "site":{"id":"SITE-001", "boundary":rectangle(0,0,20,15), "nominal_area_m2":300,
          "height_m":4.5,"status":"assumed_not_surveyed",
          "evidence":"20×15m rectangular outline, height 4.5m are illustrative assumptions; site not supplied.",
          "obstacles":[], "entrances":[{"id":"ENT","point":[0,7.5],"status":"assumed"}],
          "exits":[{"id":"EXIT","point":[20,7.5],"status":"assumed"}]},
 "zones":[{"id":i,"name":n,"code":c,"intended_area_m2":a,"polygon":p,
           "message":m,"evidence_status":"concept_assumed","access_node_id":ACCESS[i],
           "scene_ids":([f"SC-{i}"] if i.startswith("Z0") and i!="Z00" else [])}
          for i,n,c,a,p,m in ZONES],
 "scenes":[{"id":f"SC-Z{k:02d}","zone_id":f"Z{k:02d}","order":k,
            "purpose":next(row[5] for row in ZONES if row[0]==f"Z{k:02d}"),
            "asset_ids":(["PLC-ATLAS"] if k==5 else ["PLC-MEDIA"] if k==4 else ["PLC-ACTUATOR"] if k==3 else [])}
           for k in range(1,10)],
 "assets":[
   {"id":"PLC-ATLAS","name":"Atlas concept mockup footprint (NOT official robot spec)",
    "zone_id":"Z05","type":"mockup_placeholder","position":[6.5,2.7,0],
    "rotation_deg":0,"dimensions_m":[2.2,1.8,2.1],"service_clearance_m":0.8,
    "status":"unapproved_assumption","evidence":"Illustrative showcase dimensions, not actual Atlas specification."},
   {"id":"PLC-MEDIA","name":"Physical AI display placeholder","zone_id":"Z04",
    "type":"display_placeholder","position":[11.5,12,0],"rotation_deg":0,
    "dimensions_m":[2,0.6,2.5],"service_clearance_m":0.5,
    "status":"unapproved_assumption","evidence":"Illustrative media placement only."},
   {"id":"PLC-ACTUATOR","name":"Actuator case placeholder","zone_id":"Z03",
    "type":"showcase_placeholder","position":[7.2,11.2,0],"rotation_deg":0,
    "dimensions_m":[1.2,0.7,1.2],"service_clearance_m":0.4,
    "status":"unapproved_assumption","evidence":"Illustrative display case only."}
 ],
 "circulation":{"nodes":[{"id":k,"point":v} for k,v in POINTS.items()],
                "edges":[{"id":f"PATH-{a}-{b}","from":a,"to":b,"width_m":1.2,
                          "status":"concept_route_not_code_checked"} for a,b in EDGES],
                "entrance_node_id":"ENT","exit_node_id":"EXIT"},
 "rules":[
   {"id":"R-AREA","kind":"area_conservation","level":"error","source":"geometric arithmetic"},
   {"id":"R-INCLUSION","kind":"site_and_zone_boundary","level":"error","source":"geometric arithmetic"},
   {"id":"R-OVERLAP","kind":"no_zone_overlap","level":"error","source":"geometric arithmetic"},
   {"id":"R-ASSETS","kind":"asset_footprint_and_clearance","level":"error","source":"illustrative project rule; NOT statutory"},
   {"id":"R-PATHS","kind":"graph_connectivity","level":"error","source":"topology only; NOT statutory egress check"}
 ],
 "deliverables":[
   {"id":"OUT-PLAN","label":"plan.svg","depends_on":["SITE-001"]+[z[0] for z in ZONES]+["PLC-ATLAS","PLC-MEDIA","PLC-ACTUATOR"],"source_revision":1,"status":"draft"},
   {"id":"OUT-RENDER-Z05","label":"Z05 render brief","depends_on":["Z05","PLC-ATLAS"],"source_revision":1,"status":"draft"},
   {"id":"OUT-SCENE-Z05","label":"Z05 scene sheet","depends_on":["SC-Z05","Z05","PLC-ATLAS"],"source_revision":1,"status":"draft"},
   {"id":"OUT-BOM","label":"concept equipment list","depends_on":["PLC-ATLAS","PLC-MEDIA","PLC-ACTUATOR"],"source_revision":1,"status":"draft"},
   {"id":"OUT-COST","label":"concept cost sheet","depends_on":["OUT-BOM"],"source_revision":1,"status":"draft"},
   {"id":"OUT-PROPOSAL","label":"concept proposal","depends_on":["OUT-PLAN","OUT-RENDER-Z05","OUT-SCENE-Z05","OUT-COST"]+[f"SC-Z{k:02d}" for k in range(1,10)]+[z[0] for z in ZONES],"source_revision":1,"status":"draft"},
   {"id":"OUT-SCENE-Z02","label":"Z02 scene sheet","depends_on":["SC-Z02","Z02"],"source_revision":1,"status":"draft"}
 ],
 "revisions":[{"revision":1,"kind":"seed","reason":"Initial concept space model from Notion zone area assumptions","approval":"unapproved"}],
 "risk_register":[
   {"id":"RK-SITE","severity":"review","message":"No surveyed site plan, obstacles, ceiling height, entry/exit locations or technical drawings."},
   {"id":"RK-LAW","severity":"review","message":"No Korean fire/egress/accessibility/structural compliance assessment performed."},
   {"id":"RK-ATLAS","severity":"review","message":"Real Atlas availability, operation, intellectual-property and safety approval not confirmed."},
   {"id":"RK-RIGHTS","severity":"review","message":"Reference photos/videos, brand marks and asset usage rights not confirmed."},
   {"id":"RK-ROUTES","severity":"review","message":"Centerline graph continuity does not prove clear width, doors, or accessible routes."}
 ]
}

if __name__=="__main__":
    output = HERE/"case001_spatial.json"
    output.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Wrote {output} / zones={len(obj['zones'])} area={sum(z['intended_area_m2'] for z in obj['zones'])}")
