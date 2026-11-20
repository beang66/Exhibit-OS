/* Notion Exhibit OS 11 — P0 Workbench with evidence and safe object editing. */
let workbenchStage='brief',inspectorStage='evidence',assetModel=null,assetSelected=null;
let assetRequestToken=0;
const stageLabels={
 dashboard:['Project overview','현재 프로젝트·상태와 미완료 검토'],
 brief:['01 / Brief & Evidence','브랜드 목표와 공간 프로그램을 편집합니다. 원본 JSON 편집기도 그대로 유지합니다.'],
 concept:['02 / Concept Studio','규칙 기반 스토리라인 대안을 비교하고 승인 전 후보를 선택합니다.'],
 spatial:['03 / Spatial Studio','2D 배치안·전시품 선택 및 기하 검증을 진행합니다.'],
 critique:['04 / Critique & Decision','동일 입력의 수치 비교, 근거·미평가·사람 검토 상태를 확인합니다.'],
 deliver:['05 / Deliverables','선택된 미승인 후보의 HTML·SVG·JSON을 같은 Revision에서 확인합니다.']
};
const views={},inspectors={};
function createPanel(kind,parent,id){
 const section=document.createElement('section');
 section.className=kind==='workbench'?'workbench-view':'inspector-view';
 section.id=id;section.hidden=true;parent.append(section);
 return section;
}
function setupWorkbench(){
 const area=document.querySelector('main.workspace'),inspector=document.querySelector('.sidebar.right');
 for(const key of Object.keys(stageLabels))views[key]=createPanel('workbench',area,'view-'+key);
 views.dashboard.innerHTML='<div class="overview-lead" id="overviewSummary">프로젝트 입력을 불러오는 중입니다.</div>'+
 '<div class="overview-section-head"><div><span class="eyebrow-line">WORKSPACE</span><h3>어디에서 이어서 작업할까요?</h3></div><span class="minor">단계를 자유롭게 오갈 수 있습니다</span></div>'+
 '<div class="overview-actions">'+
 '<button type="button" data-overview-go="brief"><span class="step-no">01 / DEFINE</span><strong>브리프 정리</strong><small>목적·관람객·근거·제약 조건 편집</small><span class="step-arrow">↗</span></button>'+
 '<button type="button" data-overview-go="concept"><span class="step-no">02 / EXPLORE</span><strong>컨셉 비교</strong><small>서사와 경험 방향 3안 검토</small><span class="step-arrow">↗</span></button>'+
 '<button type="button" data-overview-go="spatial"><span class="step-no">03 / DESIGN</span><strong>공간 배치</strong><small>2D 캔버스·대안·객체 수정</small><span class="step-arrow">↗</span></button>'+
 '</div><div class="overview-bottom"><p><b>04 Critique</b>는 오류와 근거 검토, <b>05 Deliverables</b>는 동일 Revision의 HTML 산출물 확인입니다.</p><p>현장·권리·안전 전문 검토 및 사용자 승인은 별도 과정입니다.</p></div>';
 views.dashboard.addEventListener('click',event=>{const target=event.target.closest('[data-overview-go]');if(target)showWorkbench(target.dataset.overviewGo)});
 views.brief.innerHTML='<div class="workbench-panel"><h3>브랜드 브리프</h3>'+
 '<p class="workbench-description">이 입력은 왼쪽 JSON과 연결됩니다. 아직 브리프가 없는 공간 예제에도 추가할 수 있습니다.</p>'+
 '<div class="workbench-field"><label for="briefBrand">브랜드</label><input class="input" id="briefBrand" maxlength="100"></div>'+
 '<div class="workbench-field"><label for="briefGoal">브랜드 경험 목표</label><textarea class="input" rows="3" id="briefGoal"></textarea></div>'+
 '<div class="workbench-field"><label for="briefAudience">관람객 / 타깃</label><textarea class="input" rows="3" id="briefAudience"></textarea></div>'+
 '<button id="saveBrief" type="button" class="primary">브리프 변경사항 반영</button>'+
 '<p class="minor">저장 시 기존 생성 후보는 무효화되며 자동 승인·외부 업로드는 하지 않습니다.</p></div>'+
 '<div class="workbench-panel" id="briefRefs">레퍼런스 및 현장 조건은 왼쪽 JSON에서 관리합니다.</div>';
 views.concept.innerHTML='<div class="workbench-panel"><h3>Concept Variants</h3>'+
 '<p class="workbench-description">현재는 실제 LLM 전략 제안이 아니라 오프라인 규칙 템플릿입니다.</p>'+
 '<div id="conceptGallery" class="concept-gallery"></div></div>';
 for(const sel of ['.metrics','#preview','#candidates']){
  const el=area.querySelector(sel);if(el)views.spatial.append(el);
 }
 const spatialCompare=document.createElement('section');
 spatialCompare.id='spatialComparison';spatialCompare.className='comparison workbench-panel';
 spatialCompare.innerHTML='<h3>배치 대안 비교</h3><p class="minor">배치안을 생성하면 동일 입력의 공간 지표를 나란히 확인합니다.</p>';
 views.spatial.insertBefore(spatialCompare,views.spatial.querySelector('#candidates'));
 const editor=document.createElement('div');
 editor.className='workbench-panel';editor.id='assetEditor';
 editor.innerHTML='<h3>공간 객체 직접 수정</h3><p class="workbench-description">배치도에서 전시품 핀을 선택하거나 목록에서 선택하세요. 변경은 미승인 후보에만 반영됩니다.</p>'+
 '<label for="editAssetId">전시품</label><select class="input" id="editAssetId"></select>'+
 '<div class="group"><div class="workbench-field"><label for="editAssetX">X (m)</label><input class="input" id="editAssetX" type="number" step="0.01" aria-describedby="assetError"></div>'+
 '<div class="workbench-field"><label for="editAssetY">Y (m)</label><input class="input" id="editAssetY" type="number" step="0.01" aria-describedby="assetError"></div></div>'+
 '<p id="assetError" class="asset-error" role="alert" hidden></p>'+
 '<div class="group"><button id="moveAsset" type="button" class="primary">수정안 기하 검증·반영</button>'+
 '<button id="undoAsset" type="button">이전 수정 되돌리기</button></div>'+
 '<p id="assetStatus" class="minor" role="status">선택된 배치안이 없습니다.</p>';
 views.critique.innerHTML='<div class="workbench-panel"><h3>근거 중심 비교·크리틱</h3>'+
 '<p class="workbench-description">기하 검증의 통과는 법규·저작권·전문가 승인이 아닙니다.</p>'+
 '<div id="critiqueSummary" role="status"></div></div>';
 for(const sel of ['#comparisonPanel','#resultNote']){
  const el=area.querySelector(sel);if(el)views.critique.append(el);
 }
 views.deliver.innerHTML='<div class="workbench-panel"><h3>Revision-bound Deliverables</h3>'+
 '<p id="deliverSummary">컨셉을 생성한 뒤 선택안의 기획서와 발표자료를 확인하세요.</p>'+
 '<p class="workbench-banner">선택안은 미승인 컨셉입니다. 인쇄·내보내기는 전문 승인과 현장 적합성 증명이 아닙니다.</p></div>';
 const links=area.querySelector('#exportLinks');if(links)views.deliver.append(links);
 const nav=document.createElement('div');nav.className='inspector-nav';nav.setAttribute('role','tablist');
 nav.setAttribute('aria-label','선택 대상 상세 정보');inspector.insertBefore(nav,inspector.querySelector('#conceptOptions'));
 const captions={properties:'속성',evidence:'근거',review:'BX 평가',revision:'이력'};
 for(const [name,title] of Object.entries(captions)){
   const button=document.createElement('button');button.type='button';
   button.textContent=title;button.dataset.inspector=name;
   button.setAttribute('role','tab');button.setAttribute('aria-controls','inspector-'+name);
   button.onclick=()=>showInspector(name);nav.append(button);
   inspectors[name]=createPanel('inspector',inspector,'inspector-'+name);
 }
 for(const [target,id] of [['properties','zoneList'],['properties','experienceReview'],
       ['evidence','conceptOptions'],['evidence','planningReview'],['evidence','sourceReviewPanel'],
       ['review','expertReviewPanel']]){
  const el=inspector.querySelector('#'+id);if(el)inspectors[target].append(el);
 }
 nav.after(...Object.values(inspectors));
 inspectors.properties.prepend(editor);
 inspectors.revision.innerHTML='<div class="note" id="revisionInspector">입력/후보/승인 Revision을 확인합니다.</div>';
 document.querySelectorAll('#workflowNav button[data-stage]').forEach(btn=>{
  btn.setAttribute('aria-controls','view-'+btn.dataset.stage);
  btn.onclick=()=>showWorkbench(btn.dataset.stage);
  btn.onkeydown=event=>{
   if(event.key!=='ArrowRight'&&event.key!=='ArrowLeft')return;
   event.preventDefault();const keys=Object.keys(stageLabels);
   const next=(keys.indexOf(btn.dataset.stage)+(event.key==='ArrowRight'?1:keys.length-1))%keys.length;
   showWorkbench(keys[next]);
   document.querySelector('#workflowNav [data-stage="'+keys[next]+'"]').focus();
  };
 });
 $('program').addEventListener('change',()=>refreshWorkbench());
 $('saveBrief').onclick=saveWorkbenchBrief;
 $('editAssetId').onchange=()=>selectWorkbenchAsset($('editAssetId').value);
 $('moveAsset').onclick=submitAssetEdit;
 $('undoAsset').onclick=undoCandidateEdit;
 for(const id of ['editAssetX','editAssetY'])$(id).addEventListener('input',clearAssetError);
 document.querySelector('.top').insertBefore($('workspaceState'),document.querySelector('.top .bar'));
 showWorkbench('dashboard');showInspector('revision');refreshWorkbench();
}
function showWorkbench(name){
 if(!views[name])return;
 workbenchStage=name;
 for(const [key,el] of Object.entries(views))el.hidden=key!==name;
 document.querySelectorAll('#workflowNav button[data-stage]').forEach(btn=>{
  btn.setAttribute('aria-selected',String(btn.dataset.stage===name));
  btn.tabIndex=btn.dataset.stage===name?0:-1;
 });
 const [title,description]=stageLabels[name];
 document.body.dataset.stage=name;
 const area=document.querySelector('main.workspace');
 area.querySelector('.sectiontop').textContent='EXHIBIT OS / '+title.toUpperCase();
 area.querySelector('h2').textContent=title;
 area.querySelector('.subhead').textContent=description;
 const inspect={dashboard:'revision',brief:'evidence',concept:'evidence',spatial:'properties',critique:'review',deliver:'revision'};
 showInspector(inspect[name]);
}
function showInspector(name){
 if(!inspectors[name])return;
 inspectorStage=name;
 for(const [key,el] of Object.entries(inspectors))el.hidden=key!==name;
 const headers={properties:['OBJECT / GEOMETRY','선택 객체'],evidence:['EVIDENCE / SOURCES','근거 검토'],review:['HUMAN / BX REVIEW','기획자 평가'],revision:['SOURCE / REVISION','버전 및 승인 상태']};
 const aside=document.querySelector('.sidebar.right');
 aside.querySelector('.sectiontop').textContent=headers[name][0];
 aside.querySelector('h2').textContent=headers[name][1];
 document.querySelectorAll('.inspector-nav button').forEach(btn=>{
  btn.setAttribute('aria-selected',String(btn.dataset.inspector===name));
  btn.tabIndex=btn.dataset.inspector===name?0:-1;
 });
}
function saveWorkbenchBrief(){
 try{
  const program=parseInput();
  program.brief={...(program.brief||{}),
   brand:$('briefBrand').value.trim(),
   goal:$('briefGoal').value.trim(),
   audience:$('briefAudience').value.trim()};
  if(!program.brief.goal||!program.brief.audience)throw Error('브랜드 경험 목표와 관람객을 입력하세요.');
  $('program').value=JSON.stringify(program,null,2);
  invalidatePlans();refreshWorkbench();
  message('브리프를 입력 프로그램에 반영했습니다. 배치안을 새로 생성해야 합니다.');
 }catch(err){message(err.message,true)}
}
function selectWorkbenchAsset(id){
 if(!assetModel)return;
 const obj=assetModel.assets.find(a=>a.id===id);
 if(!obj)return;
 assetSelected=id;
 clearAssetError();
 $('editAssetId').value=id;
 $('editAssetX').value=Number(obj.position[0]).toFixed(2);
 $('editAssetY').value=Number(obj.position[1]).toFixed(2);
 $('assetStatus').textContent='선택: '+id+' · '+obj.zone_id+' · 객체 이동은 기하 검증 후에만 반영됩니다.';
 document.querySelectorAll('.asset-pin').forEach(pin=>
  pin.setAttribute('aria-pressed',String(pin.dataset.asset===id)));
}
function refreshAssetOverlay(model){
 const preview=$('preview'),img=preview.querySelector('img');
 if(!img||!model)return;
 let frame=preview.querySelector('.canvas-frame');
 if(!frame){frame=document.createElement('div');frame.className='canvas-frame';img.parentElement.insertBefore(frame,img);frame.append(img)}
 frame.querySelectorAll('.asset-pin').forEach(el=>el.remove());
 const xs=model.site.boundary.map(p=>p[0]),ys=model.site.boundary.map(p=>p[1]);
 const left=Math.min(...xs),right=Math.max(...xs),bottom=Math.min(...ys),top=Math.max(...ys);
 const scale=Math.min(41.5,760/(right-left),580/(top-bottom));
 for(const a of model.assets){
  const pin=document.createElement('button');pin.type='button';pin.className='asset-pin';
  pin.dataset.asset=a.id;pin.textContent='●';
  pin.title='전시품 '+a.id+' · '+a.zone_id;
  pin.setAttribute('aria-label','전시품 '+a.id+' 선택');
  pin.style.left=(100*(60+(a.position[0]-left)*scale)/1320)+'%';
  pin.style.top=(100*(70+(top-a.position[1])*scale)/770)+'%';
  pin.onclick=()=>{selectWorkbenchAsset(a.id);showWorkbench('spatial');showInspector('properties')};
  frame.append(pin);
 }
 const select=$('editAssetId');
 select.innerHTML=model.assets.map(a=>'<option value="'+esc(a.id)+'">'+esc(a.id)+' · '+esc(a.zone_id)+'</option>').join('');
 if(!model.assets.length){$('assetStatus').textContent='이 배치안에 전시품이 없습니다.';return}
 selectWorkbenchAsset(model.assets.some(a=>a.id===assetSelected)?assetSelected:model.assets[0].id);
}
function clearAssetError(){
 $('assetError').hidden=true;
 for(const id of ['editAssetX','editAssetY'])$(id).removeAttribute('aria-invalid');
}
function rejectAssetEdit(text){
 selectWorkbenchAsset(assetSelected);
 $('assetError').textContent=text;$('assetError').hidden=false;
 for(const id of ['editAssetX','editAssetY'])$(id).setAttribute('aria-invalid','true');
 $('assetStatus').textContent='이전 좌표가 유지되었습니다. 수정안은 저장되지 않았습니다.';
}
function localizedMoveFailure(error,asset){
 const raw=String(error.message||'');
 const match=raw.match(/GEOMETRY_CONSTRAINT:\s*(\{[\s\S]*\})/);
 let issues=[];
 if(match){try{issues=JSON.parse(match[1]).issues||[]}catch{}}
 const codes=new Set(issues.map(item=>item.code));
 if(codes.has('ASSET_OUT_OF_ZONE')||codes.has('SERVICE_CLEARANCE'))
  return '전시품 '+asset.id+'의 새 위치가 '+asset.zone_id+' 구역을 벗어납니다(전시품 크기·서비스 여유공간 포함).';
 if(codes.has('PATH_ASSET_COLLISION'))return '이 위치는 제안 관람 동선과 겹칩니다.';
 if(codes.has('ASSET_COLLISION')||codes.has('ASSET_SERVICE_CLEARANCE'))return '이 위치는 다른 전시품 또는 서비스 여유공간과 겹칩니다.';
 if(codes.has('OBSTACLE_ASSET_COLLISION')||codes.has('OBSTACLE_SERVICE_CLEARANCE'))return '이 위치는 고정 장애물과 겹칩니다.';
 if(raw.includes('Asset has not moved'))return '현재 위치와 동일합니다. 변경할 좌표를 입력하세요.';
 if(raw.includes('stale'))return '후보 버전이 바뀌었습니다. 배치안을 다시 생성한 뒤 수정하세요.';
 return '이 좌표는 배치 조건에 맞지 않거나 검증에 실패했습니다. 좌표와 공간 조건을 확인하세요.';
}
async function submitAssetEdit(){
 if(!plan||!selected||!assetSelected||!assetModel)return;
 const asset=assetModel.assets.find(a=>a.id===assetSelected);
 if(!asset)return;
 const xField=$('editAssetX'),yField=$('editAssetY');
 // Unedited rounded coordinates must not silently reduce the model's precision.
 const x=xField.value===Number(asset.position[0]).toFixed(2)?asset.position[0]:Number(xField.value);
 const y=yField.value===Number(asset.position[1]).toFixed(2)?asset.position[1]:Number(yField.value);
 if(!xField.value||!yField.value||!Number.isFinite(x)||!Number.isFinite(y)){
  rejectAssetEdit('유효한 X/Y 미터 좌표를 입력하세요.');return;
 }
 clearAssetError();
 try{
  const changed=await call('/api/general/candidates/'+encodeURIComponent(selected)+'/assets/move',{
   method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({source_revision:plan.source_revision,asset_id:assetSelected,x_m:x,y_m:y})});
  $('assetStatus').textContent='검증 통과 · 임시 후보 Revision '+changed.candidate_revision+
    ' · 영향받는 HTML/SVG 출력: '+changed.stale_outputs.join(', ');
  comparison=await call('/api/general/compare');
  render();message('기하 제약 검증에 통과한 후보 수정입니다. 실제 프로젝트와 원본 CAD는 변경되지 않았습니다.');
 }catch(err){rejectAssetEdit(localizedMoveFailure(err,asset))}
}
async function undoCandidateEdit(){
 if(!plan||!selected)return;
 try{
  await call('/api/general/candidates/'+encodeURIComponent(selected)+'/undo',{
   method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({source_revision:plan.source_revision})});
  comparison=await call('/api/general/compare');
  render();message('이전 후보 상태로 되돌렸습니다. 현재 프로젝트 원본은 변경되지 않았습니다.');
 }catch(err){message('되돌리기 실패: '+err.message,true)}
}
async function refreshWorkbench(){
 try{
  let program;
  try{program=parseInput()}catch{program={}}
  $('briefBrand').value=program.brief?.brand||'';
  $('briefGoal').value=program.brief?.goal||'';
  $('briefAudience').value=program.brief?.audience||'';
  $('briefRefs').innerHTML='<h3>근거와 공간 조건</h3><p>출처 '+esc((program.references||[]).length)+'건 · 존 '+esc((program.zones||[]).length)+
    '개 · 전시품 '+esc((program.assets||[]).length)+'개</p>'+
    '<p class="minor">참고자료는 사용자 제공 정보입니다. 사실 및 이용권은 별도로 확인해야 합니다. 세부 좌표·출처는 왼쪽 JSON에서 수정하세요.</p>';
  $('overviewSummary').innerHTML='<span class="eyebrow-line">ACTIVE / EXHIBITION PROJECT</span>'+
   '<div class="overview-lead-main"><div><h3>'+esc(program.project_id||'Exhibit Project')+'</h3>'+
   '<p>브리프에서 공간·근거·기획 산출물까지, 하나의 Revision으로 연결합니다.</p></div>'+
   '<span class="draft-badge">● 미승인 기획안</span></div>'+
   '<div class="overview-data"><div><small>PROGRAM ZONES</small><strong>'+esc((program.zones||[]).length)+'</strong><span>입력된 존</span></div>'+
   '<div><small>ALTERNATIVES</small><strong>'+esc(plan?.valid_count||0)+'</strong><span>생성된 후보</span></div>'+
   '<div><small>SOURCE REVISION</small><strong>'+esc(plan?.source_revision??'—')+'</strong><span>현재 입력 기준</span></div></div>'+
   '<p class="overview-disclaimer">샘플 또는 사용자 입력 기반의 개념 설계입니다. 실제 현장·권리·법규 확인 여부를 자동으로 보증하지 않습니다.</p>';
  $('deliverSummary').textContent=plan?'선택 후보 '+selected+' · 원본 프로젝트 Revision '+
    plan.source_revision+' · HTML/SVG/JSON 산출. 후보는 미승인 상태입니다.':'대안을 생성하면 여기에서 산출물을 확인할 수 있습니다.';
  $('revisionInspector').innerHTML='프로젝트 원본 Revision: <b>'+esc(plan?.source_revision??'—')+
   '</b><p>현재 후보: '+esc(selected||'없음')+
   ' · 원본 자동 변경 없음 · 전문가/법규 승인 별도</p>';
  $('workspaceState').textContent=plan?'REV '+plan.source_revision+' · '+plan.valid_count+'안 · 미승인':'브리프 입력 · 미승인';
  if(!plan){
    $('conceptGallery').innerHTML='<p class="minor">브리프를 작성하고 배치안을 생성하면 컨셉 3안을 비교할 수 있습니다.</p>';
    $('critiqueSummary').textContent='생성된 후보가 없습니다.';
    assetModel=null;return;
  }
  const cand=plan.candidates.find(c=>c.id===selected)||plan.candidates[0];
  $('critiqueSummary').innerHTML='<span class="critique-stat">'+esc(plan.valid_count)+'개 대안</span>'+
    '<p>현 공간안: '+esc(cand.id)+' · 기하 오류 '+esc(cand.errors)+'건 · 검토 항목 '+esc(cand.review_items)+'건</p>'+
    '<p class="minor">기획·권리·운영 승인 없이 외부 공개하면 안 됩니다. 기획자 판단 근거는 우측 Inspector에서 확인하세요.</p>';
  $('conceptGallery').innerHTML=(cand.concepts||[]).length?
   (cand.concepts||[]).map(opt=>'<article class="concept-tile '+(opt.id===cand.selected_concept_id?'is-selected':'')+
     '"><small>'+esc(opt.id)+' · '+esc(opt.status)+'</small><h3>'+esc(opt.title)+'</h3>'+
     '<p>'+esc(opt.spatial_thesis)+'</p><small>관람 순서: '+esc(opt.sequence.join(' → '))+'</small>'+
     '<button type="button" data-workbench-concept="'+esc(opt.id)+'">'+
     (opt.id===cand.selected_concept_id?'선택된 컨셉':'이 컨셉 선택')+'</button></article>').join(''):
    '<p class="minor">브리프에 goal·audience를 추가하면 오프라인 컨셉 대안이 생성됩니다.</p>';
  $('conceptGallery').querySelectorAll('[data-workbench-concept]').forEach(el=>el.onclick=()=>selectConcept(el.dataset.workbenchConcept));
  const captured=selected,token=++assetRequestToken;
  const json=await call('/api/general/candidates/'+encodeURIComponent(captured)+'/data.json');
  if(token!==assetRequestToken||selected!==captured)return;
  assetModel=json;
  $('revisionInspector').innerHTML+=' · 후보 내부 Revision <b>'+esc(json.revision)+'</b>'+
   '<p class="minor">실제 프로젝트 반영은 별도 명시 동작이며 반영 후에도 전문 승인은 아닙니다.</p>';
  refreshAssetOverlay(json);
 }catch(err){if($('assetStatus'))$('assetStatus').textContent='Inspector 갱신 실패: '+err.message}
}
setupWorkbench();
