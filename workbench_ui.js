/* Notion Exhibit OS 11 — P0 Workbench with evidence and safe object editing. */
let workbenchStage='brief',inspectorStage='evidence',assetModel=null,assetSelected=null;
let assetRequestToken=0,assetInvalid=false;
const stageLabels={
 dashboard:['Project Overview','현재 프로젝트·상태와 미완료 검토'],
 brief:['Brief & Evidence','브랜드 목표와 공간 프로그램을 편집합니다. 원본 JSON 편집기도 그대로 유지합니다.'],
 concept:['Concept Studio','규칙 기반 스토리라인 대안을 비교하고 승인 전 후보를 선택합니다.'],
 spatial:['Spatial Studio','2D 배치안·전시품 선택 및 기하 검증을 진행합니다.'],
 critique:['Critique & Decision','동일 입력의 수치 비교, 근거·미평가·사람 검토 상태를 확인합니다.'],
 deliver:['Deliverables','선택된 미승인 후보의 HTML·SVG·JSON을 같은 Revision에서 확인합니다.']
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
 '<p id="assetState" class="asset-state"></p>'+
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
 setupSheet();setupComparisonMarks();updateInspectorState();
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
 const navigation=document.querySelector('#workflowNav');
 const currentTab=navigation?.querySelector('button[data-stage="'+name+'"]');
 if(navigation&&currentTab){
  const buttons=[...navigation.querySelectorAll('button[data-stage]')];
  const position=buttons.indexOf(currentTab)+1;
  navigation.setAttribute('aria-label','전시 기획 작업 영역 · '+position+'/'+buttons.length+' · '+currentTab.textContent.trim());
  // Keep the current workflow stage in view without scrolling the document vertically.
  const navBox=navigation.getBoundingClientRect(),tabBox=currentTab.getBoundingClientRect();
  navigation.scrollLeft+=tabBox.left+tabBox.width/2-navBox.left-navBox.width/2;
 }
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
 updateInspectorState();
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
 $('assetError').hidden=true;assetInvalid=false;
 for(const id of ['editAssetX','editAssetY'])$(id).removeAttribute('aria-invalid');
 updateInspectorState();
}
function rejectAssetEdit(text){
 selectWorkbenchAsset(assetSelected);
 $('assetError').textContent=text;$('assetError').hidden=false;assetInvalid=true;
 for(const id of ['editAssetX','editAssetY'])$(id).setAttribute('aria-invalid','true');
 $('assetStatus').textContent='이전 좌표가 유지되었습니다. 수정안은 저장되지 않았습니다.';
 updateInspectorState();
}
// Inspector states are distinguished by class, text label and border style, never by colour alone.
const inspectorStates={
 editable:['편집 가능','X/Y 좌표를 수정하면 기하 검증을 거쳐 미승인 후보에만 반영됩니다.'],
 readonly:['읽기 전용','수정할 후보 또는 전시품이 없어 값을 볼 수만 있습니다.'],
 invalid:['검증 실패','입력한 좌표가 거부되어 이전 값으로 복원되었습니다. 값을 고쳐 다시 시도하세요.'],
 denied:['권한 없음','이 작업 공간에서는 객체 수정 권한이 없어 값을 바꿀 수 없습니다.']
};
function currentInspectorState(){
 // No permission model exists server-side yet; the state is wired to an explicit flag only.
 if(document.body.dataset.editPermission==='denied'||assetModel?.permissions?.edit===false)return 'denied';
 if(!plan||!selected||!assetSelected||!assetModel||!assetModel.assets.length)return 'readonly';
 return assetInvalid?'invalid':'editable';
}
function updateInspectorState(){
 const badge=$('assetState'),editor=$('assetEditor');
 if(!badge||!editor)return;
 const name=currentInspectorState(),[label,detail]=inspectorStates[name];
 badge.className='asset-state asset-state--'+name;badge.dataset.inspectorState=name;
 badge.innerHTML='<b class="asset-state-label">'+label+'</b><span>'+detail+'</span>';
 editor.dataset.state=name;
 const locked=name==='readonly'||name==='denied';
 for(const id of ['editAssetX','editAssetY','moveAsset','undoAsset','editAssetId'])$(id).disabled=locked;
}
function assetBounds(){
 const pts=assetModel?.site?.boundary;
 if(!pts?.length)return null;
 const xs=pts.map(p=>Number(p[0])),ys=pts.map(p=>Number(p[1]));
 return {x0:Math.min(...xs),x1:Math.max(...xs),y0:Math.min(...ys),y1:Math.max(...ys)};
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
 const bounds=assetBounds(),r2=n=>+Number(n).toFixed(2);
 if(bounds&&(x<bounds.x0||x>bounds.x1||y<bounds.y0||y>bounds.y1)){
  // Fast client-side guard only; the server's Shapely validation remains the authority.
  rejectAssetEdit('입력한 좌표(X '+r2(x)+' m, Y '+r2(y)+' m)가 현장 경계 범위(X '+r2(bounds.x0)+'~'+r2(bounds.x1)+' m, Y '+
   r2(bounds.y0)+'~'+r2(bounds.y1)+' m)를 벗어납니다. 이전 좌표로 복원했습니다.');return;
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
function drawingSheetForm(prefix){
 const links=$('exportLinks');
 if(!$('applyChoice'))return null;
 const current=$('drawingSheetForm');
 if(current)return current;
 const form=document.createElement('form');
 form.id='drawingSheetForm';form.className='workbench-panel';form.method='get';
 form.action=prefix+'/drawing-sheet.html';form.target='_blank';form.rel='noopener';
 form.innerHTML='<h3>기본설계 시트</h3><p>평면·입면·단면을 한 시트에서 확인합니다.</p>'+
  '<input type="hidden" name="version"><p role="status" data-drawing-status>후보 리비전과 도면 단위 확인 중…</p>'+
  '<fieldset hidden disabled aria-describedby="drawingCutHelp"><legend>절단선 A–A′</legend>'+
  '<p id="drawingCutHelp">평면의 로컬 좌표(미터)로 시작점 A와 끝점 A′를 입력하세요. 절단선은 현장 내부를 통과해야 합니다.</p><div class="drawing-cut-fields">'+
  [['ax','A · X'],['ay','A · Y'],['bx','A′ · X'],['by','A′ · Y']].map(([name,label])=>
   '<div class="workbench-field"><label for="drawing-'+name+'">'+label+' (m)</label>'+
   '<input class="input" type="number" step="any" min="-10000000" max="10000000" id="drawing-'+name+'" name="'+name+'" autocomplete="off" required></div>').join('')+
  '</div><div class="actions"><button type="submit" class="primary">기본설계 HTML 열기</button>'+
  '<button type="submit" formaction="'+prefix+'/drawing-sheet.svg">기본설계 SVG 열기</button></div>'+
  '<div class="drawing-set" role="group" aria-labelledby="drawingSetTitle"><h4 id="drawingSetTitle">Revision 산출물 세트 · 평면·입면·단면·BLEND</h4>'+
  '<p>위 절단선으로 같은 Revision에서 평면도·입면도·단면도 SVG와 편집 가능한 Blender(.blend) 모델을 한 번에 만듭니다. 생성한 파일은 모두 같은 Spatial JSON(SHA-256 표기)에서 파생됩니다. Blender가 없으면 BLEND만 빼고 도면 3종(SVG)을 만들 수 있습니다. 기본 생성에는 재질·조명·카메라·렌더가 들어가지 않으며, 아래 렌더 옵션을 켠 경우에만 추가로 만듭니다.</p>'+
  '<p class="minor drawing-set-note" id="drawingBlenderNote" role="status" data-blender-status>Blender 확인 중…</p>'+
  '<div class="drawing-set-render" data-render-options><label class="drawing-set-check" for="drawingRenderToggle"><input type="checkbox" id="drawingRenderToggle" data-render-toggle aria-describedby="drawingRenderHint"> 재질·조명·카메라 렌더 포함 <span class="minor">(시점 4종 PNG + 스타일 적용 BLEND)</span></label>'+
  '<div class="workbench-field"><label for="drawingRenderPreset">렌더 품질</label><select class="input" id="drawingRenderPreset" data-render-preset disabled><option>불러오는 중…</option></select></div>'+
  '<p class="minor" id="drawingRenderHint" data-render-hint>아이소·탑·정면·입구 시점을 같은 Revision에서 렌더합니다. 높이를 모르는 객체는 평면 그대로이며 개념 시각화입니다(제안서·시공 승인 아님). 이 옵션은 BLEND가 있을 때만 적용됩니다.</p></div>'+
  '<div class="actions"><button type="button" class="primary" data-drawing-set-run="full" aria-describedby="drawingBlenderNote">도면 3종 + BLEND 생성</button>'+
  '<button type="button" data-drawing-set-run="svg">도면 3종만 생성 (BLEND 제외)</button></div>'+
  '<p role="status" aria-live="polite" data-drawing-set-status></p><p role="alert" class="drawing-set-error" data-drawing-set-error hidden></p>'+
  '<div class="drawing-set-result" data-drawing-set-result hidden></div></div></fieldset>';
 links.prepend(form);
 form.querySelectorAll('[data-drawing-set-run]').forEach(b=>b.onclick=()=>{
  if(b.getAttribute('aria-disabled')==='true')return;
  createDrawingSet(form,prefix,b.dataset.drawingSetRun==='full');
 });
 checkBlender(form);
 loadRenderPresets(form);
 return form;
}
async function loadRenderPresets(form){
 const sel=form.querySelector('[data-render-preset]'),hint=form.querySelector('[data-render-hint]');
 try{
  const r=await fetch('/api/general/render/presets');
  if(!r.ok)throw Error('HTTP '+r.status);
  const d=await r.json();
  sel.innerHTML=d.presets.map(p=>'<option value=\"'+esc(p.id)+'\"'+(p.default?' selected':'')+'>'+esc(p.label)+'</option>').join('');
  sel.disabled=false;
 }catch(err){
  sel.innerHTML='<option value=\"\">렌더 프리셋을 불러오지 못했습니다</option>';
  form.querySelector('[data-render-toggle]').disabled=true;
  hint.textContent='렌더 옵션을 사용할 수 없습니다: '+err.message+'. 도면·BLEND 생성은 그대로 사용할 수 있습니다.';
 }
}
const BLEND_LABEL='도면 3종 + BLEND 생성';
function setBlendButton(run,missing){
 run.dataset.blenderMissing=missing?'1':'';
 run.setAttribute('aria-disabled',missing?'true':'false');
 run.textContent=missing?BLEND_LABEL+' (Blender 없음 · 사용 불가)':BLEND_LABEL;
}
async function checkBlender(form){
 const note=form.querySelector('[data-blender-status]'),run=form.querySelector('[data-drawing-set-run=full]');
 try{
  const r=await fetch('/api/general/blender/status');
  if(!r.ok)throw Error('HTTP '+r.status);
  const s=await r.json();
  if(!form.isConnected)return;
  setBlendButton(run,!s.available);
  note.classList.toggle('drawing-set-warning',!s.available);
  note.innerHTML=s.available?'Blender 사용 가능 · '+esc(s.path):
   '<span class="drawing-set-icon" aria-hidden="true">⚠</span><span><b>BLEND 생성 불가.</b> '+esc(s.message)+' 아래 \'도면 3종만 생성\'은 사용할 수 있습니다.</span>';
 }catch(err){
  if(!form.isConnected)return;
  note.textContent='Blender 상태를 확인하지 못했습니다: '+err.message+' · 생성 요청 시 서버가 다시 확인합니다.';
 }
}
function fmtBytes(n){return n>=1048576?(n/1048576).toFixed(1)+' MB':n>=1024?(n/1024).toFixed(1)+' KB':n+' B'}
function drawingSetError(out,status){
 const d=out&&out.detail;
 if(Array.isArray(d))return '입력값을 확인하세요: '+d.map(x=>(x.loc||[]).slice(-1)[0]+' — '+x.msg).join(', ');
 if(d&&typeof d==='object')return d.message+(d.code?' ['+d.code+']':'')+(d.exit_code!==undefined?' · 종료 코드 '+d.exit_code:'')+(d.stderr_tail?' · '+d.stderr_tail.slice(-300):'');
 return typeof d==='string'?d:'요청이 실패했습니다 (HTTP '+status+')';
}
function renderSummary(r){
 const made=r.views.map(v=>v.label).join(' · '),skipped=Object.entries(r.views_skipped||{});
 return '<dt>렌더</dt><dd>'+esc(r.preset_label)+' · '+esc(r.resolution[0])+'×'+esc(r.resolution[1])+' · 시점 '+esc(r.views.length)+'종: '+esc(made)+
  (skipped.length?'<br><b>건너뜀:</b> '+skipped.map(([k,why])=>esc(k)+' — '+esc(why)).join(', '):'')+'</dd>'+
  '<dt>원본 객체 불변</dt><dd>원본 객체 '+esc(r.source_objects_checked)+'개의 ID·위치·치수가 렌더 전후 같음'+(r.source_unchanged?' ✓':' ✗')+' · 스타일 BLEND 재오픈 '+esc(r.styled_check.total-r.styled_check.failed)+'/'+esc(r.styled_check.total)+
  ' 항목 일치 · 높이 미확정 객체는 평면 유지 · 사이트 높이 '+esc(r.height_note)+'</dd>';
}
function renderDrawingSet(box,m){
 const rows=m.files.filter(f=>f.role!=='source'),src=m.files.find(f=>f.role==='source');
 box.dataset.version=m.drawing_version;
 const blend=m.includes_blend!==false&&m.blend_check,n=rows.length;
 box.innerHTML='<h4 tabindex="-1" data-drawing-set-heading>생성 완료 · R'+esc(m.revision)+' · 시트 '+esc(m.sheet_id)+(blend?'':' · BLEND 제외')+'</h4>'+
  '<p class="drawing-set-stale" data-drawing-set-stale hidden>후보 또는 리비전이 바뀌었습니다. 아래 파일은 이전 Revision의 사본이며 자동 갱신되지 않습니다. 다시 생성하세요.</p>'+
  '<dl class="drawing-set-meta"><dt>같은 Spatial JSON SHA-256</dt><dd><code class="sha">'+esc(m.spatial_json.sha256)+'</code><br>아래 '+n+'종 모두 이 JSON에서 파생됨 · <a href="'+esc(m.spatial_json.url)+'" download="'+esc(src.filename)+'">원본 Spatial JSON 받기</a></dd>'+
  '<dt>Revision</dt><dd>'+esc(m.source_project_id)+' R'+esc(m.source_revision)+' → 후보 '+esc(m.candidate_id)+' R'+esc(m.revision)+' · 절단선 A('+esc(m.cut.ax)+', '+esc(m.cut.ay)+') → A′('+esc(m.cut.bx)+', '+esc(m.cut.by)+') m</dd>'+
  (blend?'<dt>BLEND 재오픈 검증</dt><dd>'+esc(m.blend_check.blender_version)+' · '+esc(m.blend_check.total-m.blend_check.failed)+'/'+esc(m.blend_check.total)+' 항목 일치 · 객체 '+esc(m.blend_check.object_count)+'개 · 높이 미확인 값은 채우지 않음</dd>':
   '<dt>BLEND</dt><dd>이 세트에는 BLEND가 없습니다(Blender 없이 생성). Blender를 설치한 뒤 같은 Revision에서 다시 생성하면 받을 수 있습니다.</dd>')+
  (m.render?renderSummary(m.render):'')+'</dl>'+
  '<ul class="drawing-set-files">'+rows.map(f=>'<li><div class="drawing-set-file"><b>'+esc(f.label)+'</b> <span class="minor">'+fmtBytes(f.bytes)+'</span>'+
   (f.role==='render'?'<a href="'+esc(f.url)+'" target="_blank" rel="noopener" class="drawing-set-thumb-link"><img class="drawing-set-thumb" decoding="async" src="'+esc(f.url)+'" alt="'+esc(f.label)+' 미리보기 (새 탭에서 크게 보기)"></a>':'')+
   '<code class="filename">'+esc(f.filename)+'</code><span class="minor">SHA-256</span> <code class="sha">'+esc(f.sha256)+'</code></div>'+
   '<a class="btn" href="'+esc(f.url)+'" download="'+esc(f.filename)+'" aria-label="'+esc(f.label)+' 다운로드: '+esc(f.filename)+'">다운로드</a></li>').join('')+'</ul>'+
  (blend?'<p class="minor">.blend 파일명의 해시는 실행마다 달라질 수 있으며 Revision 차이가 아닙니다. SVG·Spatial JSON'+(m.render?'·렌더 PNG':'')+' 해시는 같은 입력이면 변하지 않습니다.</p>':'')+
  (m.render?'<p class="minor">렌더 이미지는 개념 시각화입니다. 객체 ID 라벨로 도면 P01·E01·S01과 대조하세요. 높이 미확정 객체는 평면(z=0)으로 그려지며 제안서·시공·법규·안전 승인이 아닙니다.</p>':'')+
  '<p class="minor">'+esc(m.notice)+'</p>';
}
async function createDrawingSet(form,prefix,withBlend=true){
 const box=form.querySelector('[data-drawing-set-result]'),runs=[...form.querySelectorAll('[data-drawing-set-run]')],
  full=form.querySelector('[data-drawing-set-run=full]'),
  status=form.querySelector('[data-drawing-set-status]'),fail=form.querySelector('[data-drawing-set-error]');
 if(!form.reportValidity())return;
 if(form.getAttribute('aria-busy')==='true')return;
 const body={version:form.elements.namedItem('version').value,include_blend:withBlend};
 ['ax','ay','bx','by'].forEach(n=>body[n]=Number(form.elements.namedItem(n).value));
 const wantRender=withBlend&&form.querySelector('[data-render-toggle]').checked&&!!form.querySelector('[data-render-preset]').value;
 if(wantRender){body.include_render=true;body.render_preset=form.querySelector('[data-render-preset]').value}
 // aria-disabled (not disabled): the pressed button keeps keyboard focus while the request runs.
 runs.forEach(b=>b.setAttribute('aria-disabled','true'));box.hidden=true;fail.hidden=true;fail.textContent='';form.setAttribute('aria-busy','true');
 status.textContent=wantRender?'도면 3종·BLEND와 렌더 4장을 만드는 중입니다… 초안은 보통 10~20초, 표준(EEVEE)은 처음 한 번 30초 안팎 더 걸릴 수 있습니다.':withBlend?'도면 3종과 BLEND를 만드는 중입니다… Blender 재오픈 검증까지 보통 5~10초 걸립니다.':'도면 3종(SVG)을 만드는 중입니다… BLEND는 만들지 않습니다.';
 let landing=null;
 try{
  const r=await fetch(prefix+'/drawing-set',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const out=await r.json().catch(()=>null);
  if(!r.ok)throw Error(drawingSetError(out,r.status));
  if(!form.isConnected)return;
  renderDrawingSet(box,out);box.hidden=false;landing=box.querySelector('[data-drawing-set-heading]');
  status.textContent='생성 완료: '+out.files.filter(f=>f.role!=='source').length+'개 파일 · 같은 Spatial JSON '+out.spatial_json.sha256.slice(0,12)+'…';
 }catch(err){
  if(!form.isConnected)return;
  status.textContent='';fail.textContent='생성하지 못했습니다. '+err.message;fail.hidden=false;landing=fail;
 }finally{
  form.removeAttribute('aria-busy');
  if(form.isConnected){
   runs.forEach(b=>b.setAttribute('aria-disabled','false'));
   if(full.dataset.blenderMissing==='1')full.setAttribute('aria-disabled','true');
   // Done: move keyboard/screen-reader focus to the result title (or the error) instead of losing it to <body>.
   const a=document.activeElement;
   if(landing&&(!a||a===document.body||form.contains(a))){landing.tabIndex=-1;landing.focus();}
  }
 }
}
async function refreshWorkbench(){
 try{
  let program;
  try{program=parseInput()}catch{program={}}
  window.syncProjectContext?.();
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
    assetModel=null;updateInspectorState();return;
  }
  const cand=plan.candidates.find(c=>c.id===selected)||plan.candidates[0];
  $('critiqueSummary').innerHTML='<span class="critique-stat">'+esc(plan.valid_count)+'개 대안</span>'+
    '<p>현 공간안: '+esc(cand.id)+' · 기하 오류 '+esc(cand.errors)+'건 · 검토 항목 '+esc(cand.review_items)+'건</p>'+
    '<p class="minor">기획·권리·운영 승인 없이 외부 공개하면 안 됩니다. 기획자 판단 근거는 우측 Inspector에서 확인하세요.</p>';
  $('conceptGallery').innerHTML=(cand.concepts||[]).length?
   (cand.concepts||[]).map(opt=>'<article class="concept-tile '+(opt.id===cand.selected_concept_id?'is-selected':'')+
     '"><small>'+esc(opt.id)+' · '+(opt.id===cand.selected_concept_id?'선택된 컨셉':'규칙 기반 초안')+'</small><h3>'+esc(opt.title)+'</h3>'+
     '<p>'+esc(opt.spatial_thesis)+'</p><small>관람 순서: '+esc(opt.sequence.join(' → '))+'</small>'+
     '<button type="button" data-workbench-concept="'+esc(opt.id)+'">'+
     (opt.id===cand.selected_concept_id?'선택된 컨셉':'이 컨셉 선택')+'</button></article>').join(''):
    '<p class="minor">브리프에 goal·audience를 추가하면 오프라인 컨셉 대안이 생성됩니다.</p>';
  $('conceptGallery').querySelectorAll('[data-workbench-concept]').forEach(el=>el.onclick=()=>selectConcept(el.dataset.workbenchConcept));
  const captured=selected,token=++assetRequestToken,prefix='/api/general/candidates/'+encodeURIComponent(captured);
  const sheetForm=drawingSheetForm(prefix);
  if(sheetForm)sheetForm.querySelector('fieldset').disabled=true;
  const response=await fetch(prefix+'/data.json');
  if(!response.ok)throw Error('HTTP '+response.status);
  const json=await response.json();
  if(token!==assetRequestToken||selected!==captured||!plan)return;
  if(sheetForm?.isConnected){
   const version=response.headers.get('X-Drawing-Version');
   const unitConfirmed=response.headers.get('X-Drawing-Unit-Status')==='confirmed';
   sheetForm.elements.namedItem('version').value=version||'';
   const made=sheetForm.querySelector('[data-drawing-set-result]');
   if(made&&!made.hidden)made.querySelector('[data-drawing-set-stale]').hidden=made.dataset.version===version;
   const controls=sheetForm.querySelector('fieldset');
   controls.disabled=controls.hidden=!version||!unitConfirmed;
   sheetForm.querySelector('[data-drawing-status]').textContent=!version?
    '원본이 변경되었습니다. 배치안을 다시 생성하세요.':!unitConfirmed?
    '도면 단위 미확인. 원본 좌표가 미터인지 확인한 뒤 JSON에 "geometry_unit": "m"을 명시하거나 DXF 도면을 다시 검토하고 배치안을 생성하세요.':
    '후보 '+captured+' · 원본 R'+plan.source_revision+' / 후보 R'+json.revision+' · 미승인 스냅샷';
  }
  assetModel=json;
  $('revisionInspector').innerHTML+=' · 후보 내부 Revision <b>'+esc(json.revision)+'</b>'+
   '<p class="minor">실제 프로젝트 반영은 별도 명시 동작이며 반영 후에도 전문 승인은 아닙니다.</p>';
  refreshAssetOverlay(json);
 }catch(err){
  if($('assetStatus'))$('assetStatus').textContent='Inspector 갱신 실패: '+err.message;
  const state=$('drawingSheetForm')?.querySelector('[data-drawing-status]');
  if(state)state.textContent='후보를 읽지 못했습니다. 배치안을 다시 생성하세요.';
 }
}
/* ---- Drawing sheet: title block, measured scale and zone legend (decorates the drawing from workbench_refinement.js). ---- */
const zoneRoles={
 entry:['진입·도입 존','관람이 시작되는 존 (이름에 Entry·입구·진입·로비 등 포함)',/entry|enter|intro|welcome|lobby|입구|진입|도입|입장|로비/i],
 closing:['마무리·연계 존','관람을 마치거나 다음 단계로 잇는 존 (Next·Exit·출구·다음·스토어 등 포함)',/next|exit|end|finale|outro|shop|store|lounge|cafe|마무리|출구|퇴장|다음|스토어|라운지|굿즈/i],
 core:['핵심 체험 존','주요 메시지·체험이 놓이는 존 (Core·Main·체험·시연·전시 등 포함)',/core|main|hero|experience|demo|show|stage|gallery|핵심|체험|메인|전시|무대|시연/i],
 other:['기타 존','이름만으로 역할을 분류하지 못한 존']
};
function zoneRole(zone){
 const text=String(zone.name||'')+' '+String(zone.id||'');
 for(const key of ['entry','closing','core'])if(zoneRoles[key][2].test(text))return key;
 return 'other';
}
const shortRevision=value=>{const text=String(value??'');return text.length>10?text.slice(0,8)+'…':text||'—'};
const trimNumber=value=>+Number(value).toFixed(2);
function polygonArea(points){
 let sum=0;
 for(let i=0;i<points.length;i++){const a=points[i],b=points[(i+1)%points.length];sum+=a[0]*b[1]-b[0]*a[1]}
 return Math.abs(sum)/2;
}
let sheetObservers=[];
function sheetBlock(){
 let block=$('sheetBlock');
 if(block)return block;
 block=document.createElement('section');block.id='sheetBlock';block.className='sheet-block';block.hidden=true;
 block.setAttribute('aria-label','도면 타이틀 블록과 범례');
 block.innerHTML='<div class="sheet-titleblock">'+
  ['project:프로젝트 ID','revision:Revision','area:면적','status:검토 상태','scale:축척'].map(item=>{
   const [key,label]=item.split(':');
   return '<div class="sheet-tb-cell" data-title-block="'+key+'"><span class="sheet-tb-label">'+label+'</span><b class="sheet-tb-value">—</b></div>';
  }).join('')+'</div>'+
  '<div class="sheet-legend-wrap"><h4 class="sheet-legend-title">범례</h4><ul class="sheet-legend" id="sheetLegend"></ul>'+
  '<p class="sheet-legend-note">존 색은 이름 기반 자동 분류이며 승인·법규 구분이 아닙니다. 각 존은 색 외에 ID·라벨·선 모양으로도 구분합니다. 선: 동선 · 갈색 영역: 고정 장애물 · 원 숫자: 전시품 · 녹색 점 IN / 주황 점 OUT.</p></div>';
 $('preview').after(block);
 return block;
}
function drawingUnitsPerMeter(svg,model){
 // Prefer the scale bar the drawing itself paints (a line plus an "N m" label); fall back to the boundary fit.
 const lines=[...svg.children].filter(n=>n.tagName.toLowerCase()==='line');
 const bar=lines[lines.length-1],texts=[...svg.children].filter(n=>n.tagName.toLowerCase()==='text');
 const label=texts.find(n=>/^\d+(\.\d+)?\s*m$/.test(n.textContent.trim()));
 if(bar&&label){
  const meters=parseFloat(label.textContent),len=Math.abs(Number(bar.getAttribute('x2'))-Number(bar.getAttribute('x1')));
  if(meters>0&&len>0)return len/meters;
 }
 const b=model.site.boundary,xs=b.map(p=>p[0]),ys=b.map(p=>p[1]);
 return Math.min(850/Math.max(.01,Math.max(...xs)-Math.min(...xs)),480/Math.max(.01,Math.max(...ys)-Math.min(...ys)));
}
function updateScale(){
 const svg=$('preview').querySelector('svg.spatial-drawing'),cell=document.querySelector('[data-title-block=scale]');
 if(!svg||!cell||!assetModel)return;
 const vb=svg.viewBox.baseVal,rect=svg.getBoundingClientRect();
 if(!rect.width||!rect.height||!vb.width||!vb.height)return;
 const unitsPerM=drawingUnitsPerMeter(svg,assetModel);
 const pxPerUnit=Math.min(rect.width/vb.width,rect.height/vb.height),pxPerM=pxPerUnit*unitsPerM;
 const denominator=Math.round(1/(pxPerM*0.2645833/1000)),visibleM=vb.width/unitsPerM;
 Object.assign(cell.dataset,{viewboxWidth:vb.width.toFixed(2),viewboxHeight:vb.height.toFixed(2),
  pixelWidth:rect.width.toFixed(2),pixelHeight:rect.height.toFixed(2),unitsPerMeter:unitsPerM.toFixed(4),
  pxPerMeter:pxPerM.toFixed(4),scaleDenominator:String(denominator)});
 cell.querySelector('.sheet-tb-value').innerHTML='1 : '+denominator.toLocaleString('en-US')+
  '<small>현재 화면 기준(96dpi) · 가로 약 '+visibleM.toFixed(1)+' m · 인쇄·실측 축척 아님</small>';
}
function syncSheet(){
 const preview=$('preview'),svg=preview.querySelector('svg.spatial-drawing'),block=sheetBlock();
 sheetObservers.forEach(o=>o.disconnect());sheetObservers=[];
 if(!svg||!assetModel||!plan){block.hidden=true;return}
 const model=assetModel,cand=plan.candidates.find(c=>c.id===selected)||plan.candidates[0]||{};
 let program={};try{program=parseInput()}catch{}
 // Zone fills/strokes come from classes (semantic palette in CSS), not from per-polygon hex values.
 const polygons=[...svg.children].filter(n=>n.tagName.toLowerCase()==='polygon');
 const roles=new Map();
 model.zones.forEach((zone,i)=>{
  const role=zoneRole(zone);
  if(!roles.has(role))roles.set(role,[]);
  roles.get(role).push(zone.id);
  const poly=polygons[i];
  if(poly&&poly.getAttribute('points').trim().split(/\s+/).length===zone.polygon.length){
   poly.classList.add('sheet-zone');poly.dataset.zoneRole=role;poly.dataset.zoneId=zone.id;
  }
 });
 const set=(key,html,full)=>{const cell=block.querySelector('[data-title-block='+key+']');
  cell.querySelector('.sheet-tb-value').innerHTML=html;if(full)cell.title=full};
 const projectId=model.project_id||program.project_id||plan.project_id||'미지정';
 set('project',esc(projectId),projectId);
 const sourceHash=String(plan.source_sha256||'');
 set('revision','입력 '+esc(shortRevision(plan.source_revision))+' · 후보 '+esc(shortRevision(model.revision))+
  (sourceHash?'<small>원본 SHA-256 '+esc(sourceHash.slice(0,12))+'…</small>':''),
  '입력 Revision '+plan.source_revision+' / 후보 Revision '+model.revision+(sourceHash?' / SHA-256 '+sourceHash:''));
 const area=Number.isFinite(Number(cand.metrics?.site_area_m2))?Number(cand.metrics.site_area_m2):polygonArea(model.site.boundary);
 set('area',trimNumber(area)+' m²');
 set('status','UNAPPROVED · CONCEPT ONLY');
 block.querySelector('[data-title-block=revision]').dataset.revisionFull=String(plan.source_revision);
 $('sheetLegend').innerHTML=[...roles.entries()].map(([role,ids])=>
  '<li class="sheet-legend-item" data-legend-item="'+role+'" data-zone-role="'+role+'"><span class="sheet-swatch" aria-hidden="true"></span>'+
  '<span><b>'+zoneRoles[role][0]+'</b> '+esc(ids.join(', '))+'<small>'+zoneRoles[role][1]+'</small></span></li>').join('');
 block.dataset.zoneKinds=String(roles.size);
 block.hidden=false;
 updateScale();
 const vbObserver=new MutationObserver(updateScale);
 vbObserver.observe(svg,{attributes:true,attributeFilter:['viewBox']});sheetObservers.push(vbObserver);
 if(window.ResizeObserver){const resize=new ResizeObserver(updateScale);resize.observe(svg);sheetObservers.push(resize)}
}
function setupSheet(){
 new MutationObserver(syncSheet).observe($('preview'),{childList:true});
}
/* ---- A/B/C comparison: same-revision banner and unit-free "미평가" cells. ---- */
function markComparison(panel){
 const scroll=panel.querySelector('.compare-scroll');
 if(!scroll||panel.querySelector('[data-same-revision]'))return;
 panel.querySelectorAll('.compare-table td').forEach(td=>{
  const text=td.textContent.trim();
  if(/^미평가\s*(m|㎡|m²)$/.test(text))td.textContent='미평가';
  if(td.textContent.trim()==='미평가'){td.classList.add('is-unrated');td.title='미평가 · 값을 계산하지 않았습니다'}
 });
 if(!comparison||!plan)return;
 const same=String(comparison.source_revision)===String(plan.source_revision);
 const ids=(comparison.candidates||[]).map(x=>x.candidate_id);
 const banner=document.createElement('p');
 banner.className='compare-revision '+(same?'is-same':'is-stale');banner.dataset.sameRevision=String(same);
 banner.dataset.revision=String(comparison.source_revision);
 banner.setAttribute('role',same?'note':'alert');
 banner.innerHTML=same?
  '<b>동일 입력 Revision</b> '+esc(shortRevision(comparison.source_revision))+' 에서 '+ids.length+'개 안('+esc(ids.join(' · '))+')을 같은 조건으로 비교합니다.':
  '<b>Revision 불일치</b> 비교 '+esc(shortRevision(comparison.source_revision))+' ≠ 현재 입력 '+esc(shortRevision(plan.source_revision))+' — 배치안을 다시 생성하세요.';
 scroll.before(banner);
}
function setupComparisonMarks(){
 for(const id of ['comparisonPanel','spatialComparison']){
  const panel=$(id);
  if(panel)new MutationObserver(()=>markComparison(panel)).observe(panel,{childList:true});
 }
}
setupWorkbench();
// ARIA tab pattern: selected tab is tabbable; arrow keys move to adjacent stages.
document.querySelector('#workflowNav')?.addEventListener('keydown',event=>{
 if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
 const tabs=[...document.querySelectorAll('#workflowNav button[data-stage]')];
 const active=tabs.indexOf(document.activeElement);
 if(active===-1)return;
 event.preventDefault();
 const next=event.key==='Home'?0:event.key==='End'?tabs.length-1:
  (active+(event.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;
 tabs[next].click();tabs[next].focus({preventScroll:true});
});
