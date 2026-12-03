/* Exhibit OS — one model, six task-specific workspaces. */
let workbenchStage='',assetModel=null,assetSelected=null,assetInvalid=false,outputSnapshot='';
let activeProject=null,workspaceVersion=null,workspaceReady=false,projectHydrating=false,projectBusy=false;
let projectDirty=false,projectConflict=false,projectSaveError='',projectSaveTimer=null,projectSavePromise=null,projectEditSerial=0,lastPersistedProgram=null;
let assetTrigger=null,conceptOpen=false,findingIndex=null,deliverFormat='proposal.html';
let briefSavedInput=null,conceptPreviewBusy=false,conceptPreviewError='';
const briefFields={title:'briefTitle',brand:'briefBrand',goal:'briefGoal',audience:'briefAudience',experience:'briefExperience',tone:'briefTone',constraints:'briefConstraints',budget:'briefBudget',schedule:'briefSchedule'};
const pendingAuthoring=()=>typeof hasAuthoringDraft==='function'&&hasAuthoringDraft();
const authoringBusy=()=>typeof isAuthoringBusy==='function'&&isAuthoringBusy();
const briefApplyLabel='브리프 반영으로 이동';
const undoCandidates=new Map(),views={};
const stageLabels={dashboard:'프로젝트',brief:'브리프',concept:'컨셉',spatial:'공간',critique:'검토',deliver:'산출물'};
const candidateLetter=i=>String.fromCharCode(65+i);
const sectionHead=(title,description)=>`<div class="page-heading"><h1 tabindex="-1" data-page-title>${title}</h1><p>${description}</p></div>`;
const closeDetail=id=>`<button type="button" data-close-detail="${id}">닫기</button>`;
const staleNotice=id=>`<p id="${id}" class="stale-warning" role="status" tabindex="-1" hidden></p>`;
function setupWorkbench(){
 const nav=$('workflowNav');
 for(const tab of nav.querySelectorAll('[data-stage]')){
  const key=tab.dataset.stage,view=document.createElement('section');
  tab.id='tab-'+key;tab.title=stageLabels[key];tab.setAttribute('aria-controls','view-'+key);
  view.id='view-'+key;view.className='workbench-view';view.hidden=true;view.tabIndex=0;
  view.setAttribute('role','tabpanel');view.setAttribute('aria-labelledby',tab.id);$('workspace').append(view);views[key]=view;
  tab.onclick=()=>showWorkbench(key);
 }
 const orientation=matchMedia('(max-width:760px)');
 nav.setAttribute('aria-orientation','horizontal');
 nav.addEventListener('keydown',e=>{
  if(!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
  const tabs=[...nav.querySelectorAll('[role=tab]')],i=tabs.indexOf(e.target);if(i<0)return;
  e.preventDefault();const n=e.key==='Home'?0:e.key==='End'?tabs.length-1:(i+(['ArrowRight','ArrowDown'].includes(e.key)?1:-1)+tabs.length)%tabs.length;
  tabs[n].click();tabs[n].focus({preventScroll:true});
 });
 views.dashboard.innerHTML=coverMarkup();
 views.brief.innerHTML=`${staleNotice('briefStale')}<div class="brief-layout"><form class="workbench-panel brief-document" id="briefForm" novalidate>${sectionHead('브리프','브랜드와 관람객에게 어떤 경험을 남길지 정의합니다.')}
  <div class="brief-field-pair"><div class="workbench-field"><label for="briefTitle">전시 제안 제목</label><input class="input" id="briefTitle" maxlength="160" placeholder="제안서와 컨셉 보드에 사용할 제목"></div>
  <div class="workbench-field"><label for="briefBrand">브랜드</label><input class="input" id="briefBrand" maxlength="100" placeholder="브랜드 이름"></div></div>
  <div class="workbench-field"><label for="briefGoal">브랜드 경험 목표</label><textarea class="input" rows="3" id="briefGoal" required aria-describedby="briefFormError"></textarea></div>
  <div class="workbench-field"><label for="briefAudience">관람객·타깃</label><textarea class="input" rows="3" id="briefAudience" required aria-describedby="briefFormError"></textarea></div>
  <div class="workbench-field"><label for="briefExperience">핵심 경험·관람 후 행동</label><textarea class="input" rows="3" id="briefExperience" placeholder="관람객이 무엇을 하고, 이해하고, 기억해야 하나요?"></textarea></div>
  <div class="brief-field-pair"><div class="workbench-field"><label for="briefTone">톤과 표현 원칙</label><textarea class="input" rows="2" id="briefTone"></textarea></div><div class="workbench-field"><label for="briefConstraints">제약·확인할 조건</label><textarea class="input" rows="2" id="briefConstraints"></textarea></div></div>
  <div class="brief-field-pair"><div class="workbench-field"><label for="briefBudget">예산 조건</label><textarea class="input" rows="2" id="briefBudget" placeholder="미정이면 미정으로 기록하세요."></textarea></div><div class="workbench-field"><label for="briefSchedule">일정 조건</label><textarea class="input" rows="2" id="briefSchedule" placeholder="확정 일정과 가정을 구분해 기록하세요."></textarea></div></div>
  <p class="error" id="briefFormError" role="alert" hidden></p><p id="briefDraftNotice" class="note" role="status" hidden>아직 입력에 반영하지 않은 변경이 있습니다. 컨셉과 배치에 사용하려면 ‘브리프 변경사항 반영’을 누르세요.</p><p id="briefSaved" class="note" hidden><span id="briefSavedText">브리프를 입력에 반영했습니다. </span><button type="button" id="briefGenerate" data-go="concept">컨셉 작성으로 이동</button></p>
  <footer class="group"><button id="saveBrief" type="submit" class="primary">브리프 변경사항 반영</button></footer>
  <p class="minor">입력에 반영하면 이전 후보는 무효화됩니다. 현장 승인 또는 외부 업로드는 하지 않습니다.</p>
  </form><aside id="briefRefs" class="brief-side" aria-label="현장 조건과 근거"></aside></div>`;
 views.concept.innerHTML=`<div class="page-heading concept-heading"><div><h1 tabindex="-1" data-page-title>컨셉</h1><span class="badge badge--template" id="conceptSourceBadge">규칙 기반 초안 · 편집 가능</span></div><p id="conceptSelection" class="concept-selection" role="status"></p></div>${staleNotice('conceptStale')}<div id="conceptFeedback" class="error" role="alert" hidden></div><div id="conceptLayout" class="detail-layout"><div><h2 class="sr-only" id="conceptOptionsTitle">컨셉 초안 비교·선택</h2><div class="concept-board"><div class="brief-strip" id="conceptBrief"></div><section class="concept-options" aria-labelledby="conceptOptionsTitle"><div class="concept-author-actions"><button type="button" data-authoring="concepts">컨셉 내용 편집</button><button type="button" data-preview-concepts>현재 입력으로 초안 확인</button></div><div id="conceptGallery" class="concept-gallery"></div></section><section id="refs" class="ref-board" tabindex="-1"></section></div></div><aside id="conceptDetail" class="workbench-panel selection-detail" aria-label="선택한 컨셉 상세" hidden></aside></div>`;
 views.spatial.innerHTML=`<div class="spatial-heading">${sectionHead('공간','배치와 동선을 비교하고, 전시품을 선택해 위치를 조정합니다.')}</div>
  <div class="canvas-toolbar"><div id="candidateSwitch" class="segments" aria-label="배치 대안"></div><div class="canvas-actions">
   <details id="spatialMore" class="spatial-more" open><summary>도구</summary><div class="spatial-secondary"><button id="toggleCompare" type="button" aria-pressed="false" aria-controls="spatialComparison">대안 비교</button><button type="button" data-authoring="site">공간 조건 편집</button><button id="spatialGenerate" type="button" data-generate>배치안 생성</button><button type="button" id="spatialSettings" data-settings="" aria-haspopup="dialog">고급 설정</button><button type="button" id="toolbarUndo">되돌리기</button></div></details><button class="primary" id="applyChoice" type="button" title="선택안을 프로젝트의 새 Revision으로 반영">프로젝트에 반영</button>
  </div></div>${staleNotice('spatialStale')}
  <section id="generationRecovery" class="generation-recovery" role="alert" tabindex="-1" hidden></section>
  <div id="spatialLayout" class="detail-layout"><aside id="layerRail" class="layer-rail" aria-label="존과 전시품 레이어"><section class="rail-section" aria-labelledby="zoneRowsTitle"><h2 id="zoneRowsTitle" class="rail-title">존 <span id="zoneRowsCount"></span> · ㎡</h2><ul id="zoneRows" class="layer-list"></ul></section></aside><div class="canvas-column"><div class="drawing-tools"><span>배치 검토도 · 미승인</span><div class="segments" title="Ctrl/⌘+휠 확대 · 드래그 또는 이동 버튼으로 보기 위치 조정"><button id="canvasZoomOut" aria-label="축소" type="button">−</button><button id="canvasZoomIn" aria-label="확대" type="button">＋</button><button id="canvasFit" type="button">화면 맞춤</button><details id="canvasPan" class="canvas-pan"><summary>이동</summary><div class="canvas-pan-buttons" role="group" aria-label="도면 보기 위치 이동"><button type="button" data-canvas-pan="0,-1" aria-label="도면의 위쪽 보기">↑</button><button type="button" data-canvas-pan="-1,0" aria-label="도면의 왼쪽 보기">←</button><button type="button" data-canvas-pan="1,0" aria-label="도면의 오른쪽 보기">→</button><button type="button" data-canvas-pan="0,1" aria-label="도면의 아래쪽 보기">↓</button></div></details></div></div><div id="drawingSlot"></div><section id="spatialComparison" aria-label="공간 대안 비교"></section></div>
  <aside id="inspectorPane" class="selection-detail" aria-labelledby="assetHeading" hidden><div class="workbench-panel" id="assetEditor"><div class="detail-head"><h2 id="assetHeading">객체 속성</h2>${closeDetail('inspectorPane')}</div><div id="inspectorEmpty" class="inspector-empty"></div><div id="inspectorSummary" class="inspector-summary"></div><label for="editAssetId">전시품</label><select class="input" id="editAssetId"></select><div class="group"><div class="workbench-field"><label for="editAssetX">X (m)</label><input class="input" id="editAssetX" type="number" step="0.01" aria-describedby="assetError"></div><div class="workbench-field"><label for="editAssetY">Y (m)</label><input class="input" id="editAssetY" type="number" step="0.01" aria-describedby="assetError"></div></div><p id="assetState" class="asset-state"></p><p id="assetError" class="asset-error" role="alert" hidden></p><p id="assetStatus" class="minor" role="status"></p><footer class="group asset-actions"><button id="moveAsset" type="button" class="primary">수정안 기하 검증·반영</button><button id="undoAsset" type="button">이전 수정 되돌리기</button></footer><section class="insp-section" aria-labelledby="inspFactsTitle"><h3 id="inspFactsTitle" class="rail-title">치수 · 여유</h3><dl id="inspectorFacts" class="kv"></dl></section><section class="insp-section" aria-labelledby="inspCheckTitle"><h3 id="inspCheckTitle" class="rail-title">검증 상태</h3><div id="inspectorCheck"></div></section><section class="insp-section" aria-labelledby="inspEvidenceTitle"><h3 id="inspEvidenceTitle" class="rail-title">근거</h3><p id="inspectorEvidence" class="minor"></p></section></div></aside></div>
  <div id="spatialHud"></div><details class="workbench-panel" id="assetLayer"><summary>전시품 <span id="assetRowsCount"></span></summary><div id="assetRows" class="layer-list"></div></details>
  <div class="workbench-dock"><div class="subtabs" role="group" aria-label="공간 분석"><button type="button" data-pane="spatialAlternatives" aria-pressed="true">배치 대안</button><button type="button" data-pane="spatialAnalysis" aria-pressed="false">동선 분석</button></div><section id="spatialAlternatives"></section><section id="spatialAnalysis" hidden><details><summary>존별 면적</summary></details></section></div>`;
 $('drawingSlot').append($('preview'));$('layerRail').append($('assetLayer'));$('spatialHud').append(document.querySelector('.metrics'));$('spatialAlternatives').append($('candidates'));
 $('spatialAnalysis').prepend($('experienceReview'));$('spatialAnalysis').querySelector('details').append($('zoneList'));
 const routeScope=document.createElement('section');routeScope.id='routingScope';routeScope.className='routing-scope';$('experienceReview').before(routeScope);
 views.critique.innerHTML=`${sectionHead('검토','항목별 근거를 확인하고 다음 조치를 기록합니다.')}${staleNotice('critiqueStale')}
  <div class="subtabs" role="group" aria-label="검토 영역"><button type="button" data-pane="critiqueIssues" aria-pressed="true">검토 항목</button><button type="button" data-pane="critiqueCompare" aria-pressed="false">대안 비교</button><button type="button" data-pane="critiquePeople" aria-pressed="false">사람 평가</button></div>
  <div id="critiqueIssues" class="detail-layout"><div id="issueList"></div><section id="findingDetail" class="workbench-panel selection-detail" aria-label="검토 항목 상세" hidden><div id="findingBody"></div></section></div><div id="critiqueCompare" hidden></div><div id="critiquePeople" hidden><p id="bxGate" class="note"></p></div><div id="critiqueSummary" class="critique-grid"></div><div id="critiqueLegs" class="critique-legs" hidden></div>`;
 $('issueList').append($('resultNote'),$('planningReview'));
 $('findingDetail').append($('sourceReviewPanel'));$('critiqueCompare').append($('comparisonPanel'));$('critiquePeople').append($('expertReviewPanel'));$('expertReviewPanel').open=true;
 for(const [panel,error,fields] of [['sourceReviewPanel','sourceFormError',['refReviewer','refRationale']],['expertReviewPanel','bxFormError',['bxReviewer','bxNextAction',...Object.keys(AXES).map(k=>'reason_'+k)]]]){
  const p=document.createElement('p');p.id=error;p.className='error';p.hidden=true;p.setAttribute('role','alert');$(panel).querySelector('button').before(p);fields.forEach(id=>$(id).setAttribute('aria-describedby',error));
 }
 views.deliver.innerHTML=`${sectionHead('산출물','선택한 후보의 문서와 모델을 같은 Revision으로 확인합니다.')}${staleNotice('deliverStale')}
  <section class="deliver-list" aria-label="형식"><div id="deliverFormats" role="group" aria-label="산출물 형식"></div></section>
  <section class="workbench-panel deliver-document" aria-labelledby="deliverTitle"><div class="detail-head"><h2 id="deliverTitle">미리보기</h2><span class="tag">미승인·개념용</span></div><p id="deliverSummary"></p>
  <div class="deliver-version"><div id="revisionInspector"></div><div id="exportLinks" class="actions"></div></div><div id="deliverPreview"></div><details class="deliver-drawing"><summary>기본설계 도면·3D 모델</summary><div id="drawingSheetHost"></div><button type="button" id="cadcraftOpen">CADCraft에서 검토용 DXF 열기</button></details></section>
  <div class="deliver-original"><span class="minor">프로젝트 원본 · 후보와 별도 · 전문 승인 아님</span> <a href="/api/proposal.html" target="_blank" rel="noopener">현재 원본 HTML 기획서 ↗</a> <a href="/api/presentation.html" target="_blank" rel="noopener">현재 원본 HTML 발표자료 ↗</a></div>
  <p class="minor">기획서·발표자료는 HTML, 기술 자료는 SVG·JSON입니다. PowerPoint는 제공하지 않습니다.</p>`;
 $('workspaceParts').remove();
 const authoringNotice=document.createElement('div');authoringNotice.id='authoringPending';authoringNotice.className='authoring-pending';authoringNotice.hidden=true;authoringNotice.setAttribute('role','status');
 authoringNotice.innerHTML='<span>공간 프로그램 편집 초안이 있습니다. 아직 계산 입력에 반영하지 않았습니다.</span><button type="button" data-authoring-resume>초안 이어서 편집</button>';$('workspace').prepend(authoringNotice);
 const spatialTools=()=>{$('spatialMore').open=!orientation.matches};
 spatialTools();orientation.addEventListener('change',spatialTools);
 const wide=matchMedia('(min-width:1101px)'),layerOpen=()=>{$('assetLayer').open=wide.matches};
 layerOpen();wide.addEventListener('change',()=>{layerOpen();updateInspectorState()});
 $('briefForm').onsubmit=e=>{e.preventDefault();saveWorkbenchBrief()};
 $('routeEntrance').onchange=applyRouteSelection;$('routeExit').onchange=applyRouteSelection;
 $('briefForm').addEventListener('input',updateActions);
 $('editAssetId').onchange=()=>selectWorkbenchAsset($('editAssetId').value,assetTrigger);
 $('moveAsset').onclick=submitAssetEdit;$('undoAsset').onclick=undoCandidateEdit;$('toolbarUndo').onclick=undoCandidateEdit;
 for(const id of ['editAssetX','editAssetY'])$(id).addEventListener('input',()=>{
  if($('assetError').dataset.kind==='number'&&['editAssetX','editAssetY'].every(key=>$(key).value.trim()!==''&&Number.isFinite(Number($(key).value))))clearAssetError();
 });
 document.addEventListener('input',clearCorrectedFieldError);
 $('quickGenerate').onclick=e=>runNextStep(e.currentTarget);$('applyChoice').onclick=applyChoice;$('cadcraftOpen').onclick=openInCadcraft;
 $('toggleCompare').onclick=toggleSpatialComparison;
 for(const id of ['inputPane','exampleDialog'])$(id).addEventListener('close',e=>{
  const trigger=e.target.returnFocus;if(trigger?.isConnected&&trigger.getClientRects().length)trigger.focus({preventScroll:true});
 });
 document.addEventListener('click',workbenchClick);
 const resources=$('resourceMenu');
 document.addEventListener('click',e=>{if(resources.open&&(!resources.contains(e.target)||e.target.closest('.resource-pop :is(button,a)')))resources.open=false});
 resources.addEventListener('keydown',e=>{if(e.key==='Escape'&&resources.open){e.preventDefault();e.stopPropagation();resources.open=false;resources.querySelector('summary').focus()}});
 window.addEventListener('focus',checkVisibleCandidates);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)checkVisibleCandidates()});
 document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'||document.querySelector('dialog[open]'))return;
  if(workbenchStage==='spatial'&&$('canvasPan').open&&$('canvasPan').contains(document.activeElement)){
   e.preventDefault();$('canvasPan').open=false;$('canvasPan').querySelector('summary').focus();return;
  }
  if(orientation.matches&&workbenchStage==='spatial'&&$('spatialMore').open&&$('spatialMore').contains(document.activeElement)){
   e.preventDefault();$('spatialMore').open=false;$('spatialMore').querySelector('summary').focus();return;
  }
  const detail={spatial:'inspectorPane',concept:'conceptDetail',critique:'findingDetail'}[workbenchStage];
  if(detail&&!$(detail).hidden&&!(detail==='inspectorPane'&&!assetSelected)){e.preventDefault();closeSelection(detail)}
 });
 setupSheet();setupComparisonMarks();showWorkbench('dashboard');showPlanEmpty();
}
function showWorkbench(name,focus=false){
 if(!views[name])return;
 const changed=workbenchStage!==name;workbenchStage=name;
 for(const [key,el] of Object.entries(views))el.hidden=key!==name;
 for(const tab of $('workflowNav').querySelectorAll('[data-stage]')){
  const active=tab.dataset.stage===name;tab.setAttribute('aria-selected',String(active));tab.tabIndex=active?0:-1;
 }
 document.body.dataset.stage=name;$('activeStage').textContent=stageLabels[name];
 if(changed){if(!projectSaveError)$('feedback').replaceChildren();window.scrollTo({top:0,behavior:'instant'});if(name==='deliver')renderDeliverables();checkVisibleCandidates();markWorkspaceDraft()}
 if(focus)(views[name].querySelector('[data-page-title]')||views[name]).focus({preventScroll:true});
}
function openSettings(part='',trigger=document.activeElement){
 showWorkbench('spatial');const dialog=$('inputPane');
 if(!dialog.open){dialog.returnFocus=trigger?.getClientRects().length?trigger:$('spatialSettings');dialog.showModal()}
 const target=part==='dxf'?$('dxfDetails'):part==='json'?$('programSourceDetails'):part==='route'?$('routeSelectionDetails'):null;
 if(target){target.open=true;target.querySelector('summary').focus()}
}
function showSubpane(button){
 const group=button.closest('.subtabs');
 for(const item of group.querySelectorAll('[data-pane]')){const on=item===button;item.setAttribute('aria-pressed',String(on));item.setAttribute('aria-controls',item.dataset.pane);$(item.dataset.pane).hidden=!on}
}
function workbenchClick(event){
 const b=event.target.closest('[data-overview-go],[data-cover-action],[data-go],[data-settings],[data-authoring],[data-authoring-resume],[data-preview-concepts],[data-generation-input],[data-inspect-failed-asset],[data-example],[data-close-dialog],[data-close-detail],[data-generate],[data-pane],[data-select],[data-asset-row],[data-workbench-concept],[data-finding],[data-ref-review],[data-format]');
 if(!b)return;const d=b.dataset;
 if('closeDialog'in d){b.closest('dialog').close();return}
 if('example'in d){const popup=$('exampleDialog');popup.returnFocus=b;popup.showModal();$('example').focus();return}
 if('settings'in d){openSettings(d.settings,b);return}
 if('authoring'in d){openProgramEditor(d.authoring,d.entity||'',b);return}
 if('authoringResume'in d){focusAuthoringApply();return}
 if('previewConcepts'in d){createConceptPreview();return}
 if('generationInput'in d){focusGenerationInput(d.generationInput,d.entity||'',b);return}
 if(d.inspectFailedAsset&&assetModel?.assets.some(a=>a.id===d.inspectFailedAsset)){showWorkbench('spatial');setCompare(false);selectWorkbenchAsset(d.inspectFailedAsset,b);return}
 if('closeDetail'in d){closeSelection(d.closeDetail);return}
 if('generate'in d){if(b.id!=='briefGenerate'||canGenerateFromBrief())generate();return}
 if(d.pane){showSubpane(b);return}
 if(d.select){pickCandidate(d.select,b);return}
 if(d.assetRow){selectWorkbenchAsset(d.assetRow,b);return}
 if(d.workbenchConcept){selectWorkbenchConcept(d.workbenchConcept);return}
 if('finding'in d){if(b.getAttribute('aria-expanded')==='true')closeSelection('findingDetail');else openFinding(Number(d.finding));return}
 if('refReview'in d){showWorkbench('critique');showSubpane(document.querySelector('[data-pane=critiqueIssues]'));if(b.getAttribute('aria-expanded')==='true')closeSelection('findingDetail');else openFinding(null,d.refReview);return}
 if(d.format){deliverFormat=d.format;renderDeliverables();document.querySelector(`[data-format="${d.format}"]`)?.focus();return}
 if(d.coverAction==='next'){runNextStep(b);return}
 if(d.go||d.overviewGo){
  if(b.hasAttribute('data-proposal'))deliverFormat='proposal.html';
  showWorkbench(d.go||d.overviewGo,!d.focus);
  if(d.focus==='planningReview')showSubpane(document.querySelector('[data-pane=critiqueIssues]'));
  if(d.focus)$(d.focus)?.focus();
 }
}
function fieldErrorMessage(entries){
 return entries.map(([id,min])=>`${$(id).labels?.[0]?.textContent||id}${min>1?': '+min+'자 이상 입력하세요.':': 값을 입력하세요.'}`).join(' ');
}
function clearCorrectedFieldError(event){
 const field=event.target,min=Number(field.dataset?.validationMin);
 if(field.getAttribute?.('aria-invalid')!=='true'||!min||field.value.trim().length<min)return;
 field.removeAttribute('aria-invalid');field.classList.remove('is-shaking');
 const errorId=field.getAttribute('aria-describedby'),error=$(errorId);
 const remaining=[...document.querySelectorAll('[data-validation-min][aria-invalid=true]')]
  .filter(el=>el.getAttribute('aria-describedby')===errorId).map(el=>[el.id,Number(el.dataset.validationMin)]);
 if(error){error.hidden=!remaining.length;error.textContent=fieldErrorMessage(remaining)}
}
function validateFields(minimum,errorId){
 const entries=Object.entries(minimum),invalid=entries.filter(([id,min])=>$(id).value.trim().length<min);
 for(const [id,min] of entries){$(id).dataset.validationMin=min;$(id).removeAttribute('aria-invalid')}
 const error=$(errorId);error.hidden=!invalid.length;
 if(!invalid.length)return true;
 error.textContent=fieldErrorMessage(invalid);
 for(const [id] of invalid)exhibitRejectInput($(id));$(invalid[0][0]).focus();return false;
}
function briefFormValues(){
 return Object.fromEntries(Object.entries(briefFields).map(([key,id])=>[key,$(id).value.trim()]));
}
function hasBriefDraft(applied){
 return Object.entries(briefFormValues()).some(([key,value])=>value!==String(applied?.[key]??'').trim());
}
function focusInWorkbench(element){
 element.focus({preventScroll:true});
 element.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});
}
function focusBriefSave(){
 const dialog=$('inputPane');
 if(dialog.open){dialog.returnFocus=null;dialog.close()}
 showWorkbench('brief');focusInWorkbench($('saveBrief'));
}
function saveWorkbenchBrief(){
 if(pendingAuthoring()){focusAuthoringApply();return}
 if(!validateFields({briefGoal:1,briefAudience:1},'briefFormError'))return;
 try{
  const program=parseInput();
  program.brief={...program.brief,...briefFormValues()};
  briefSavedInput=$('program').value=JSON.stringify(program,null,2);
  invalidatePlans();refreshWorkbench(true);
  markWorkspaceDraft();
  exhibitToast('브리프를 입력에 반영했습니다.');
 }catch(err){message(err.message,true)}
}
function canGenerateFromBrief(program=programForDisplay()){
 return !plan&&!!(program?.brief?.goal&&program.brief.audience&&(stalePlan||briefSavedInput===$('program').value))&&!hasBriefDraft(program.brief);
}
function selectWorkbenchAsset(id,trigger){
 if(!assetModel)return;
 const obj=assetModel.assets.find(a=>a.id===id);
 if(!obj)return;
 assetSelected=id;if(trigger)assetTrigger=trigger;
 clearAssetError();
 $('editAssetId').value=id;
 $('editAssetX').value=Number(obj.position[0]).toFixed(2);
 $('editAssetY').value=Number(obj.position[1]).toFixed(2);
 $('assetStatus').textContent='';
 paintAssetSelection();
 updateInspectorState();
 if(trigger)$('inspectorPane').querySelector('[data-close-detail]').focus({preventScroll:true});
}
let refreshAssetOverlay;
function paintAssetSelection(){
 for(const pin of document.querySelectorAll('.asset-pin,[data-asset-row]'))pin.setAttribute('aria-pressed',String((pin.dataset.asset||pin.dataset.assetRow)===assetSelected));
 for(const box of document.querySelectorAll('.asset-footprint'))box.classList.toggle('is-selected',box.dataset.assetId===assetSelected);
}
function clearAssetError(){
 $('assetError').hidden=true;delete $('assetError').dataset.kind;assetInvalid=false;
 for(const id of ['editAssetX','editAssetY'])$(id).removeAttribute('aria-invalid');
 updateInspectorState();
}
function rejectAssetEdit(text,kind='geometry'){
 $('assetError').textContent=text;$('assetError').hidden=false;$('assetError').dataset.kind=kind;assetInvalid=true;
 for(const id of ['editAssetX','editAssetY'])exhibitRejectInput($(id));
 $('assetStatus').textContent='도면은 이전 좌표를 유지합니다. 입력한 수정안은 반영되지 않았습니다.';
 updateInspectorState();$('editAssetX').focus();
}
// Inspector states are distinguished by class, text label and border style, never by colour alone.
const inspectorStates={
 editable:['편집 가능','X/Y 좌표를 수정하면 기하 검증을 거쳐 미승인 후보에만 반영됩니다.'],
 readonly:['읽기 전용','수정할 후보 또는 전시품이 없어 값을 볼 수만 있습니다.'],
 invalid:['검증 실패','입력한 수정안은 반영되지 않았습니다. 값을 고쳐 다시 검증하세요.'],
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
 const locked=name==='readonly'||name==='denied'||candidateBusy;
 for(const id of ['editAssetX','editAssetY','moveAsset','undoAsset','editAssetId'])$(id).disabled=locked;
 $('editAssetId').disabled=!assetModel||candidateBusy;
 $('undoAsset').disabled=locked||!undoCandidates.get(selected);
 const compare=views.spatial.classList.contains('compare-mode'),wide=matchMedia('(min-width:1101px)').matches;
 // Wide screens keep the inspector in place (summary when nothing is selected); compact screens open it only for a selection.
 const visible=Boolean(assetModel&&!compare&&(assetSelected||wide));
 $('inspectorPane').hidden=!visible;$('inspectorPane').dataset.empty=String(!assetSelected);
 $('spatialLayout').classList.toggle('has-detail',visible);$('spatialLayout').classList.toggle('has-model',Boolean(assetModel));
 renderInspectorContext();
}
function entityDisplayNumbers(model){
 const entities=[...(model.site.obstacles||[]),...(model.assets||[])];
 const ranked=entities.map((entity,index)=>({entity,index,points:Array.from(entity.id,ch=>ch.codePointAt(0))}));
 // Match svg_annotations.entity_numbers: full Unicode code points, then original obstacle/asset order.
 ranked.sort((a,b)=>{
  for(let i=0;i<Math.min(a.points.length,b.points.length);i++){
   if(a.points[i]!==b.points[i])return a.points[i]-b.points[i];
  }
  return a.points.length-b.points.length||a.index-b.index;
 });
 return new Map(ranked.map(({entity},index)=>[entity,String(index+1).padStart(2,'0')]));
}
function renderInspectorContext(){
 const m=assetModel,cand=coverCandidate(),a=m?.assets.find(x=>x.id===assetSelected);
 if(!m||!$('inspectorEmpty'))return;
 $('assetHeading').textContent=a?'객체 속성':'후보 요약';
 const tone=cand?.errors?'err':'ok',check='<span class="bdg '+tone+'"><i></i>기하 오류 '+esc(cand?.errors??0)+'건</span>';
 if(!a){
  $('inspectorEmpty').innerHTML='<div class="insp-title"><h3>'+esc(cand?.label||cand?.id||'배치안')+'</h3></div><p class="minor mono">'+esc(cand?.id||'')+' · 후보 Rev '+esc(m.revision)+'</p><div class="insp-badges">'+check+'<span class="bdg warn"><i></i>미승인 개념</span></div>'+
   '<dl class="kv"><dt>존</dt><dd>'+m.zones.length+'개</dd><dt>전시품</dt><dd>'+m.assets.length+'개</dd><dt>통로망 총길이</dt><dd class="mono">'+formatMeters(cand?.metrics?.route_length_m)+' <small class="minor">· 각 구간 한 번씩</small></dd></dl>'+
   '<h3 class="inspect-prompt">객체 속성</h3><p class="minor">도면의 번호 핀이나 목록에서 전시품을 선택하면 위치·치수·검증 상태가 표시됩니다.</p>';
  return;
 }
 const number=entityDisplayNumbers(m).get(a),zone=m.zones.find(z=>z.id===a.zone_id),size=(a.dimensions_m||[]).filter(v=>v!=null).map(trimNumber).join(' × ');
 $('inspectorSummary').innerHTML='<div class="insp-title"><span class="pin" aria-hidden="true">'+number+'</span><h3>'+esc(a.name||a.id)+'</h3></div><p class="minor mono">'+esc(a.id)+'</p><div class="insp-badges">'+(zone?'<span class="bdg sand">'+esc(zone.id)+' · '+esc(zone.name||'')+'</span>':'')+'<span class="bdg warn"><i></i>미승인 개념</span></div>';
 $('inspectorFacts').innerHTML='<dt>치수</dt><dd class="mono">'+esc(size)+' m</dd><dt>방향</dt><dd class="mono">'+esc(trimNumber(a.rotation_deg||0))+'°</dd><dt>서비스 여유</dt><dd class="mono">'+esc(trimNumber(a.service_clearance_m??0))+' m</dd><dt>소속 존</dt><dd>'+(zone?esc(zone.id)+' · '+esc(trimNumber(polygonArea(zone.polygon)))+' ㎡ · '+esc(zoneAccessLabel(zone)):esc(a.zone_id))+'</dd>';
 $('inspectorCheck').innerHTML=check+'<p class="minor">공급사 규격·하중·안전은 확인되지 않았습니다.</p>';
 $('inspectorEvidence').textContent=a.evidence||'근거 미기재';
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
 if(!['editable','invalid'].includes(currentInspectorState())||candidateBusy)return;
 const asset=assetModel.assets.find(a=>a.id===assetSelected);
 if(!asset)return;
 const xField=$('editAssetX'),yField=$('editAssetY');
 // Unedited rounded coordinates must not silently reduce the model's precision.
 const x=xField.value===Number(asset.position[0]).toFixed(2)?asset.position[0]:Number(xField.value);
 const y=yField.value===Number(asset.position[1]).toFixed(2)?asset.position[1]:Number(yField.value);
 if(!xField.value||!yField.value||!Number.isFinite(x)||!Number.isFinite(y)){
  rejectAssetEdit('유효한 X/Y 미터 좌표를 입력하세요.','number');return;
 }
 const bounds=assetBounds(),r2=n=>+Number(n).toFixed(2);
 if(bounds&&(x<bounds.x0||x>bounds.x1||y<bounds.y0||y>bounds.y1)){
  // Fast client-side guard only; the server's Shapely validation remains the authority.
  rejectAssetEdit('입력한 좌표(X '+r2(x)+' m, Y '+r2(y)+' m)가 현장 경계 범위(X '+r2(bounds.x0)+'~'+r2(bounds.x1)+' m, Y '+
   r2(bounds.y0)+'~'+r2(bounds.y1)+' m)를 벗어납니다. 도면의 기존 위치는 유지됩니다.');return;
 }
 $('assetStatus').textContent='입력한 좌표를 검증하는 중입니다. 도면은 검증이 끝난 뒤 변경됩니다.';
 await candidateAction(async(changed,c,snapshot)=>{
  clearAssetError();
  undoCandidates.set(c.id,Math.min(10,(undoCandidates.get(c.id)||0)+1));
  c.errors=changed.validation.errors;
  render();
  if(plan!==snapshot)return;
  $('assetStatus').textContent='기하 검사 통과 · 후보 Revision '+changed.candidate_revision+' · 새 출력은 현재 모델에서 다시 생성합니다.';
  exhibitToast('검증을 통과한 좌표를 미승인 후보에 반영했습니다.','candidate');
 },(c,p)=>post(candidatePath(c.id)+'/assets/move',{source_revision:p.source_revision,asset_id:asset.id,x_m:x,y_m:y}),
 (err,p)=>err.status===422?rejectAssetEdit(localizedMoveFailure(err,asset)):failCandidate(err,p));
 if(assetInvalid&&workbenchStage==='spatial')$('editAssetX').focus();
}
async function undoCandidateEdit(){
 if(!undoCandidates.get(selected)||['denied'].includes(currentInspectorState()))return;
 await candidateAction(async(out,c,snapshot)=>{
  clearAssetError();undoCandidates.set(c.id,Math.max(0,undoCandidates.get(c.id)-1));render();
  if(plan===snapshot){$('assetStatus').textContent='후보 Revision '+out.candidate_revision+'로 복원했습니다.';exhibitToast('이전 후보 상태로 되돌렸습니다.','candidate')}
 },(c,p)=>post(candidatePath(c.id)+'/undo',{source_revision:p.source_revision}));
}

function programForDisplay(){try{return parseInput()}catch{return null}}
const generationGuidance={
 MIN_AREA_UNCONFIRMED:['복원된 최소 가용 면적을 확인해야 합니다.','존 편집에서 실제 요구 면적을 입력하세요. 최소 요구가 없으면 0을 직접 입력해 확인할 수 있습니다.','zones'],
 CONCEPT_DRAFTS_STALE:['컨셉 작성 이후 브리프 또는 관람 조건이 바뀌었습니다.','컨셉 내용과 관람 순서를 현재 입력으로 다시 확인해 반영하세요.','concepts'],
 INPUT_CONFIRMATION_REQUIRED:['복원된 최소 가용 면적을 확인해야 합니다.','존 편집에서 실제 요구 면적을 입력하세요. 최소 요구가 없으면 0을 직접 입력해 확인할 수 있습니다.','zones'],
 CONCEPT_INPUT_CHANGED:['컨셉 작성 이후 브리프 또는 관람 조건이 바뀌었습니다.','컨셉 내용과 관람 순서를 현재 입력으로 다시 확인해 반영하세요.','concepts'],
 PORTAL_BLOCKED:['출입점에 동선을 연결하지 못했습니다.','출입점 위치·인근 전시품·동선 폭을 함께 확인하세요.','site'],
 PATH_DISCONNECTED:['입구와 출구 사이의 동선이 끊겨 있습니다.','벽·장애물·전시품과 동선 폭을 확인하세요.','site'],
 ASSET_NOT_FIT:['전시품을 배정된 존 안에 배치하지 못했습니다.','전시품 치수·서비스 여유·존 배분을 확인하세요.','assets'],
 SERVICE_CLEARANCE:['전시품의 서비스 여유 공간이 존 밖으로 나갑니다.','전시품 치수와 필요한 여유 공간, 존 배분을 확인하세요.','assets'],
 ASSET_SERVICE_CLEARANCE:['전시품 사이의 서비스 여유 공간이 겹칩니다.','각 전시품의 치수·여유 공간과 존 배분을 확인하세요.','assets'],
 OBSTACLE_SERVICE_CLEARANCE:['서비스 여유 공간이 고정 장애물과 겹칩니다.','장애물 위치와 해당 전시품의 공간 조건을 확인하세요.','assets'],
 ZONE_INACCESSIBLE:['방문할 존까지 동선을 연결하지 못했습니다.','존 배분과 전시품·장애물·동선 폭을 확인하세요.','zones'],
 ZONE_NET_AREA:['존의 최소 가용 면적을 확보하지 못했습니다.','목표 배분·최소 가용 면적과 장애물 면적을 확인하세요.','zones'],
 INSUFFICIENT_AREA:['현장 면적보다 존의 최소 요구 면적이 큽니다.','현장 외곽과 존별 최소 가용 면적을 확인하세요.','zones'],
 ZONE_ADJACENCY:['요청한 존 인접 조건을 충족하지 못했습니다.','서로 인접해야 하는 존과 필요한 공유 경계 길이를 확인하세요.','zones'],
 ASSET_DIMENSIONS:['전시품의 치수가 빠져 있거나 올바르지 않습니다.','폭·깊이·높이를 확인해 미터 단위로 입력하세요.','assets'],
 ROUTING_GRID_LIMIT:['현재 해상도로 계산할 수 있는 범위를 넘었습니다.','고급 설정의 동선 탐색 해상도를 확인하세요.','resolution'],
 NO_ROUTE_GRID:['설정한 폭의 동선을 놓을 공간이 없습니다.','현장 외곽·장애물·전시품과 동선 폭을 확인하세요.','site']
};
function renderGenerationFailure(error,{partial=false}={}){
 const detail=typeof error.detail==='object'&&error.detail?error.detail:{code:'REQUEST_FAILED',message:error.message};
 const groups=new Map(),rejected=detail.details?.rejected||[detail];
 for(const attempt of rejected){
  const issues=attempt.details?.issues||attempt.issues||[attempt];
  for(const issue of issues){
   const code=issue.code||attempt.code||'REQUEST_FAILED';
   const entity=issue.entity||issue.details?.entity||(code.startsWith('ZONE_')?issue.details?.zone_id:'')||((issue.message||'').match(/^([A-Za-z0-9_-]+):/)||[])[1]||'';
   const key=code+'|'+entity+'|'+(issue.details?.adjacent_to||''),entry=groups.get(key)||{code,entity,details:issue.details||{},messages:new Set(),variants:new Set()};
   if(issue.message)entry.messages.add(issue.message);
   if(Number.isInteger(attempt.variant))entry.variants.add(attempt.variant+1);
   groups.set(key,entry);
  }
 }
 const program=displayProgram(),entities=[...program.zones,...program.assets,...program.site.entrances,...program.site.exits];
 const rows=[...groups.values()].map(item=>{
  const info=generationGuidance[item.code]||['입력 조건으로 배치안을 생성하지 못했습니다.','아래 세부 원인과 입력 조건을 확인해 주세요.','program'];
  const found=entities.find(x=>x.id===item.entity),label=found?.name?found.name+' · '+item.entity:item.entity;
  const shared=item.code==='ZONE_ADJACENCY'&&Number.isFinite(item.details.actual_shared_m)&&Number.isFinite(item.details.required_m)?` · ${item.entity} ↔ ${item.details.adjacent_to}: 공유 경계 ${item.details.actual_shared_m.toFixed(2)}m / 요구 ${item.details.required_m.toFixed(2)}m`:'';
  return `<li><div><h3>${esc(label?label+' — '+info[0]:info[0])}</h3><p>${esc(info[1]+shared)}</p><small>${esc(item.code)}${item.variants.size?' · 탐색 안 '+[...item.variants].join(', '):''}</small></div><button type="button" data-generation-input="${esc(info[2])}" data-entity="${esc(item.entity)}">관련 입력 확인</button></li>`;
 }).join('');
 const serviceFailure=!partial&&error.status!==422;
 const panel=$('generationRecovery'),diagnostics=`<ul>${rows}</ul><details><summary>계산기의 상세 진단</summary><pre tabindex="0">${esc(JSON.stringify(detail,null,2))}</pre></details>`;
 panel.dataset.partial=String(partial);panel.setAttribute('role',partial?'note':'alert');
 views.spatial.classList.toggle('has-generation-failure',!partial);
 panel.innerHTML=partial?`<details><summary>일부 탐색 안이 제외된 이유 · ${groups.size}개 항목</summary><p>현재 후보는 기하 검사를 통과했습니다. 제외된 탐색 안의 원인을 확인할 수 있습니다.</p>${diagnostics}</details>`:serviceFailure?`<h2>배치 계산 요청을 완료하지 못했습니다</h2><p>입력은 유지했습니다. 연결 상태와 상세 응답을 확인한 뒤 다시 시도하세요.</p><button type="button" data-generate>다시 시도</button><details><summary>상세 응답</summary><pre tabindex="0">${esc(JSON.stringify(detail,null,2))}</pre></details>`:`<h2>배치안을 만들지 못했습니다</h2><p>입력한 조건은 유지했습니다. 아래 항목을 수정한 뒤 다시 생성할 수 있습니다.</p>${diagnostics}`;
 panel.hidden=false;if(!partial){panel.focus({preventScroll:true});panel.scrollIntoView({block:'start'})}
}
function focusGenerationInput(kind,entity,trigger){
 if(typeof openProgramEditor==='function'&&['site','zones','assets','references','concepts','program'].includes(kind)){openProgramEditor(kind==='program'?'zones':kind,entity,trigger);return}
 openSettings(kind==='resolution'?'':'json',trigger);
 if(kind==='resolution'){$('resolution').focus();return}
 const field=$('program'),key=entity?JSON.stringify(entity):JSON.stringify(kind==='site'?'site':kind==='assets'?'assets':'zones');
 const index=field.value.indexOf(key);field.focus();if(index>=0)field.setSelectionRange(index,index+key.length);
 $('settingsFeedback').innerHTML='<p class="note">'+esc(entity?entity+'의 입력 조건을 선택했습니다.':'관련 입력 조건을 확인하세요.')+'</p>';
}
function displayList(value){return Array.isArray(value)?value.filter(v=>v&&typeof v==='object'):[]}
function displayProgram(){
 const raw=programForDisplay()||{},site=raw.site||{};
 return {...raw,site:{...site,boundary:displayList(site.boundary).filter(p=>Array.isArray(p)&&p.length>=2&&p.slice(0,2).every(Number.isFinite)),
  obstacles:displayList(site.obstacles),entrances:displayList(site.entrances),exits:displayList(site.exits)},zones:displayList(raw.zones),assets:displayList(raw.assets),references:displayList(raw.references)};
}
function showPlanEmpty(failed=false){
 $('preview').innerHTML=`<div class="empty"><h2>${failed?'배치안을 만들지 못했습니다':stalePlan?'이전 배치안은 사용할 수 없습니다':'아직 배치안이 없습니다'}</h2><p>${failed?'외곽·요구 면적·전시품 크기와 동선 폭을 검토하세요.':'공간 조건을 바탕으로 미승인 배치안을 계산합니다.'}</p><button type="button" ${failed?'data-settings="json"':'data-generate="배치안 생성"'} class="primary">${failed?'고급 설정에서 조건 수정':'배치안 생성'}</button></div>`;
}
function setCompare(active){
 active=Boolean(active&&comparison&&plan);
 views.spatial.classList.toggle('compare-mode',active);
 $('toggleCompare').setAttribute('aria-pressed',String(active));
 $('toggleCompare').textContent=active?'도면으로 돌아가기':'대안 비교';updateInspectorState();
}
function resetCandidate(){
 assetModel=null;outputSnapshot='';assetSelected=null;assetTrigger=null;conceptOpen=false;findingIndex=null;undoCandidates.clear();
 $('candidateSwitch').replaceChildren();$('assetRows').replaceChildren();$('preview').removeAttribute('aria-busy');setCompare(false);
}
async function toggleSpatialComparison(){
 const button=$('toggleCompare'),hadFocus=document.activeElement===button;
 await candidateAction(()=>setCompare(!views.spatial.classList.contains('compare-mode')));
 if(hadFocus&&workbenchStage==='spatial'&&document.activeElement===document.body)(stalePlan?$('spatialStale'):button).focus({preventScroll:true});
}
async function pickCandidate(id,trigger){
 if(!plan?.candidates.some(c=>c.id===id)||candidateBusy||loading)return;
 const group=trigger.closest('#candidateSwitch,#candidates,#spatialComparison');
 await candidateAction(()=>{
  if(selected===id)return;
  assetSelected=null;assetTrigger=null;conceptOpen=false;findingIndex=null;selected=id;render();markWorkspaceDraft();
 });
 if(workbenchStage!=='spatial'||(document.activeElement!==document.body&&!group?.contains(document.activeElement)))return;
 const restore=stalePlan?$('spatialStale'):[...(group?.querySelectorAll('button[data-select]')||[])].find(btn=>btn.dataset.select===id);
 restore?.focus({preventScroll:true});
}
function updateActions(){
 const waiting=!workspaceReady||projectBusy||projectConflict||loading||sampleLoading||cadPending||candidateBusy||conceptPreviewBusy||authoringBusy(),cand=coverCandidate(),ready=Boolean(cand&&assetModel&&plan?.source_sha256);
 const program=programForDisplay(),draft=!!program&&hasBriefDraft(program.brief),authoring=pendingAuthoring(),next=coverNextStep(program);
 if($('authoringPending'))$('authoringPending').hidden=!authoring;
 $('quickGenerate').textContent=loading?'계산 중…':sampleLoading?'불러오는 중…':next.label;
 $('quickGenerate').disabled=waiting;
 $('workspaceState').textContent='미승인·개념용'+(sourceRev!=null?' · Rev '+sourceRev:'');
 const stage=Object.keys(stageLabels).indexOf(next.stage);
 $('workflowProgress').textContent='현재 단계 '+stage+' '+stageLabels[next.stage];
 for(const tab of $('workflowNav').querySelectorAll('button')){
  const key=tab.dataset.stage,row=$('coverFlow').querySelector(`[data-overview-go="${key}"]`),state=row?.dataset.state;
  const status=row?.querySelector('.cover-flow-state')?.textContent;
  tab.dataset.progress=state||'';tab.setAttribute('aria-label',stageLabels[key]+(status?' · '+status:''));
 }
 $('coverNextAction').disabled=waiting||!$('program').value;
 if($('program').value){
  $('coverNextAction').textContent=next.label;$('coverNextStep').innerHTML=next.step;$('coverNextWhy').innerHTML=next.why;
 }
 for(const id of ['generate','spatialGenerate','saveBrief'])$(id).disabled=waiting;
 for(const id of ['loadExample','formatJSON','spatialSettings'])$(id).disabled=waiting;
 for(const b of document.querySelectorAll('[data-example],[data-settings]'))b.disabled=waiting;
 for(const id of ['program',...Object.values(briefFields)])$(id).disabled=!workspaceReady||projectHydrating||projectBusy||loading||sampleLoading||cadPending||candidateBusy||conceptPreviewBusy||authoringBusy();
 for(const b of document.querySelectorAll('[data-authoring],[data-authoring-resume],[data-preview-concepts]'))b.disabled=waiting;
 for(const b of document.querySelectorAll('[data-preview-concepts]')){b.hidden=!!cand;b.textContent=conceptPreviewBusy?'컨셉을 확인하는 중…':program?.concept_drafts?.options?.length?'현재 입력으로 컨셉 확인':'컨셉 초안 만들기'}
 for(const id of ['routeEntrance','routeExit'])$(id).disabled=waiting||!$(id).options.length;
 $('generate').textContent=loading?'공간 제약·동선을 계산하는 중…':authoring?'공간 프로그램 초안 반영':draft?briefApplyLabel:'공간 배치 대안 생성';
 $('spatialGenerate').textContent=loading?'계산 중…':authoring?'입력 초안 반영':draft?briefApplyLabel:plan?'배치안 다시 생성':'배치안 생성';
 $('toggleCompare').disabled=waiting||!comparison||!ready;$('applyChoice').disabled=waiting||!ready;
 $('toolbarUndo').disabled=waiting||!ready||!undoCandidates.get(selected)||currentInspectorState()==='denied';
 $('cadcraftOpen').disabled=waiting||!ready;$('recordReference').disabled=waiting||!ready||!cand?.reference_evidence?.length;
 $('recordBXReview').disabled=waiting||!ready||!cand?.selected_concept_id;
 $('inspectDXF').disabled=waiting;if($('acceptCadReview'))$('acceptCadReview').disabled=waiting||!pendingCad;
 for(const b of document.querySelectorAll('button[data-select],button[data-workbench-concept],button[data-generate]')){
  b.disabled=waiting||('workbenchConcept'in b.dataset&&!ready&&!program?.concept_drafts?.options?.length);
  if(b.dataset.generate)b.textContent=draft?briefApplyLabel:b.dataset.generate;
 }
 const briefSaved=!draft&&briefSavedInput===$('program').value,briefRecovery=!draft&&!!(program?.brief?.goal&&program.brief.audience);
 $('briefDraftNotice').hidden=!draft;
 $('briefSaved').hidden=!briefSaved&&!briefRecovery;$('briefSavedText').hidden=!briefSaved;
 $('briefGenerate').hidden=!briefRecovery;$('briefGenerate').disabled=waiting||!briefRecovery;
 for(const id of ['canvasZoomOut','canvasZoomIn','canvasFit'])$(id).disabled=!assetModel;
 $('canvasPan').hidden=!assetModel;
 for(const button of $('canvasPan').querySelectorAll('button'))button.disabled=!assetModel;
 $('assetLayer').hidden=!assetModel?.assets.length;
 for(const id of ['projectStale','briefStale','conceptStale','spatialStale','critiqueStale','deliverStale'])$(id).hidden=loading||!stalePlan;
 updateInspectorState();
 updateProjectSaveState();updateStatusBar();
}
function updateStatusBar(){
 if(!$('statusBar'))return;
 const cand=coverCandidate(),ready=Boolean(cand&&assetModel),name=$('projectName'),area=name.dataset.siteArea;
 $('statusProject').textContent=name.dataset.projectId||'—';
 $('statusRevision').innerHTML='입력 <b>Rev '+esc(sourceRev??'—')+'</b>'+(ready?' · 후보 <b>Rev '+esc(assetModel.revision)+'</b>':'');
 $('statusCandidate').innerHTML=ready?'배치 <b>'+esc(cand.id)+'</b>':'배치 생성 전';
 $('statusArea').innerHTML=area?'<b>'+esc(area)+' ㎡</b>':'';
 const check=$('statusCheck');
 check.dataset.tone=ready?(cand.errors?'bad':'ok'):'';
 check.innerHTML=ready?'● <b>기하 오류 '+esc(cand.errors)+'건</b>':'기하 검사 전';
}
function refreshProject(program,hasInput){
 const name=$('projectName'),p=programForDisplay(),projectId=p?.project_id||'',area=program.site.boundary.length>=3?trimNumber(polygonArea(program.site.boundary)):null;
 name.textContent=p?String(p.brief?.title||activeProject?.title||p.brief?.brand||projectId||'프로젝트 ID 미정'):hasInput?'입력 오류 · 확인 필요':'프로젝트 불러오는 중…';
 name.title=[name.textContent,projectId].filter(Boolean).join(' · ');name.dataset.projectId=projectId;name.dataset.siteArea=area??'';
 $('projectContext').querySelector('small').textContent=(area!=null?area+'㎡ · ':'')+'현장 미검증';
 renderCover(program);
 if(p&&!p.brief?.title&&!p.brief?.brand&&!p.project_id&&activeProject)$('coverTitle').textContent=activeProject.title;
 if(hasInput&&!p){$('coverTitle').textContent='공간 프로그램 입력 오류';$('coverPlan').textContent='고급 설정에서 JSON을 수정하세요.'}
}
function refreshWorkbench(syncBrief=false){
 const program=displayProgram(),cand=coverCandidate(),hasInput=Boolean($('program').value);
 if(cand){
  const json=spatialModels[cand.id];
  assetModel=json;outputSnapshot=plan.snapshots[cand.id];
  Object.assign(cand,{selected_concept_id:json.selected_concept_id,planning_review:json.planning_review,experience:json.experience_review||cand.experience,expert_reviews:json.expert_reviews||[],human_source_reviews:json.human_source_reviews||[]});
  refreshAssetOverlay(json);
  const numbers=entityDisplayNumbers(json);
  $('assetRows').innerHTML=json.assets.map(a=>`<button type="button" class="layer-row" data-asset-row="${esc(a.id)}" aria-pressed="false" title="${esc((a.name||a.id)+" · "+a.id)}"><span class="pin" aria-hidden="true">${numbers.get(a)}</span><span class="layer-name">${esc(a.name||a.id)}</span><span class="layer-meta mono">${esc(a.zone_id)}</span></button>`).join('');
  $('assetRowsCount').textContent=json.assets.length;$('zoneRowsCount').textContent=json.zones.length;
  $('zoneRows').innerHTML=json.zones.map(z=>`<li data-zone-role="${zoneRole(z)}" title="${esc((z.name||z.id)+" · "+z.id)}"><i class="sheet-swatch" aria-hidden="true"></i><span class="layer-id mono">${esc(z.id)}</span><span class="layer-name">${esc(z.name||z.id)}</span><span class="layer-meta">${esc(trimNumber(polygonArea(z.polygon)))}</span></li>`).join('');
  if(assetSelected&&json.assets.some(a=>a.id===assetSelected)){
   if(assetInvalid)$('editAssetId').value=assetSelected;
   else selectWorkbenchAsset(assetSelected);
  }
  paintAssetSelection();
 }
 if(syncBrief){
  if(briefSavedInput!==$('program').value)briefSavedInput=null;
  for(const [key,id] of Object.entries(briefFields))$(id).value=program.brief?.[key]||'';
 }
 refreshProject(program,hasInput);
 renderRouteSelection(program);
 const notice=stalePlan?`${stalePlan.detail} 이전 후보 ${stalePlan.candidate}를 사용할 수 없습니다. 배치안을 다시 생성해야 합니다.`:'';
 for(const id of ['projectStale','briefStale','critiqueStale'])$(id).textContent=notice;
 if(stalePlan)$('spatialStale').textContent=stalePlan.detail+' 이전 후보 '+stalePlan.candidate+'는 다시 생성해야 합니다.';
 $('conceptStale').textContent=stalePlan?stalePlan.detail+' 이전 컨셉 선택과 상세를 사용할 수 없습니다.':'';
 renderEvidence(program,cand);renderCritique(cand);renderDeliverables();updateActions();
}
const portalId=(portal,key,index)=>portal.id===undefined?key.toUpperCase()+'-'+(index+1):portal.id;
function calculatedRoutePair(model){
 const circulation=model?.circulation;if(!circulation)return null;
 const nodes=circulation.nodes||[],declared=circulation.route_selection;
 const isPoint=p=>Array.isArray(p)&&p.length===2&&p.every(v=>typeof v==='number'&&Number.isFinite(v));
 const allPortals=['entrances','exits'].flatMap(key=>(model.site?.[key]||[]).map((p,i)=>({...p,id:portalId(p,key,i)})));
 if(allPortals.some(p=>typeof p.id!=='string'||!p.id.trim()||!isPoint(p.point))||new Set(allPortals.map(p=>p.id)).size!==allPortals.length)return null;
 const nodeIds=new Set(nodes.map(n=>n.id));if(nodeIds.size!==nodes.length)return null;
 const start=circulation.entrance_node_id,end=circulation.exit_node_id;if(!start||!end||start===end)return null;
 if('route_selection'in circulation&&(!declared||Object.keys(declared).sort().join(',')!=='entrance_id,exit_id'||Object.values(declared).some(v=>typeof v!=='string'||!v.trim())||!['explicit','legacy_first_pair'].includes(circulation.route_selection_source)))return null;
 const adjacency=new Map(nodes.map(n=>[n.id,[]]));
 for(const edge of circulation.edges||[]){if(!adjacency.has(edge.from)||!adjacency.has(edge.to))return null;adjacency.get(edge.from).push(edge.to);adjacency.get(edge.to).push(edge.from)}
 const queue=[start],seen=new Set(queue);for(let i=0;i<queue.length;i++)for(const next of adjacency.get(queue[i])||[])if(!seen.has(next)){seen.add(next);queue.push(next)}
 if(!seen.has(end))return null;
 const pair={};
 for(const [key,field,nodeField] of [['entrances','entrance_id','entrance_node_id'],['exits','exit_id','exit_node_id']]){
  const node=nodes.find(n=>n.id===circulation[nodeField]);if(!isPoint(node?.point))return null;
  const portals=(model.site?.[key]||[]).map((p,i)=>({...p,id:portalId(p,key,i)}));if(new Set(portals.map(p=>p.id)).size!==portals.length)return null;
  const matches=portals.filter(p=>
   (!declared||p.id===declared[field])&&isPoint(p.point)&&Math.hypot(p.point[0]-node.point[0],p.point[1]-node.point[1])<=1e-5);
  if(matches.length!==1)return null;pair[field]=matches[0].id;
 }
 return {...pair,source:declared?circulation.route_selection_source:'legacy_graph_match'};
}
function routeMarkerState(model,key,portal,index){
 const pair=calculatedRoutePair(model);if(!pair)return 'unknown';
 return pair[key==='entrances'?'entrance_id':'exit_id']===portalId(portal,key,index)?'used':'unused';
}
function renderRouteSelection(program){
 const site=program.site||{},selectedPair=program.route_selection;
 for(const [key,id,field] of [['entrances','routeEntrance','entrance_id'],['exits','routeExit','exit_id']]){
  const portals=site[key]||[],control=$(id);
  control.innerHTML=portals.map((p,i)=>{const pid=portalId(p,key,i);return `<option value="${esc(pid)}">${esc((p.name?p.name+' · ':'')+pid)}</option>`}).join('');
  const selectedId=selectedPair?.[field]||portals[0]&&portalId(portals[0],key,0);
  if(selectedId&&!portals.some((p,i)=>portalId(p,key,i)===selectedId))control.insertAdjacentHTML('afterbegin',`<option value="${esc(selectedId)}">${esc(selectedId)} · 입력에 없음</option>`);
  if(selectedId)control.value=selectedId;
 }
 $('routeSelectionState').textContent=site.entrances?.length&&site.exits?.length?(selectedPair?'선택한 출입점을 다음 배치 계산에 사용합니다.':'선택을 바꾸지 않으면 첫 입구와 첫 출구를 사용합니다.'):'현장에 입구와 출구를 먼저 입력하세요.';
 const pair=calculatedRoutePair(assetModel),markers=['entrances','exits'].flatMap(key=>(assetModel?.site?.[key]||[]).map((p,i)=>({id:portalId(p,key,i),key,portal:p,index:i})));
 const unused=pair?markers.filter(m=>routeMarkerState(assetModel,m.key,m.portal,m.index)==='unused').map(m=>m.id):[];
 const label=pair?`${pair.entrance_id} → ${pair.exit_id}`:assetModel?'이 저장본의 출입점 연결 범위를 확인할 수 없습니다.':'아직 계산한 동선망이 없습니다.';
 $('routingScope').innerHTML=`<div class="detail-head"><h3>동선망에 반영한 출입점</h3><button type="button" data-settings="route">출입점 선택 변경</button></div><p class="route-pair-result">${esc(label)}</p>${pair?`<p class="minor">${pair.source==='legacy_first_pair'?'첫 입·출구 기본값으로 계산. ':pair.source==='legacy_graph_match'?'기존 그래프의 끝점 좌표와 대조. ':''}${unused.length?'미계산 출입점: '+esc(unused.join(', ')):'다른 출입점 없음'}</p>`:''}<p class="minor">선택한 한 쌍의 경로망만 계산합니다. 공개·파트너·운영 동선 분리와 피난 적합성은 평가하지 않습니다.</p>`;
}
function applyRouteSelection(){
 if(!workspaceReady||loading||candidateBusy||projectBusy||projectConflict)return;
 try{
  const program=parseInput(),pair={entrance_id:$('routeEntrance').value,exit_id:$('routeExit').value};
  if(!pair.entrance_id||!pair.exit_id)return;
  if(program.route_selection?.entrance_id===pair.entrance_id&&program.route_selection?.exit_id===pair.exit_id)return;
  program.route_selection=pair;$('program').value=JSON.stringify(program,null,2);
  invalidatePlans('계산할 입구·출구가 바뀌었습니다.');refreshWorkbench();markWorkspaceDraft();
  $('settingsFeedback').innerHTML='<p class="note">출입점 선택을 입력에 반영했습니다. 배치안을 다시 생성하면 새 동선이 계산됩니다.</p>';
 }catch(error){message(error.message,true)}
}
function conceptLegs(option,cand){
 // Leg distances exist only for the concept the candidate was calculated with.
 const ex=cand?.experience;
 if(!cand||!assetModel||cand.selected_concept_id!==option.id||ex?.status!=='computed_proxy'||!Array.isArray(ex.legs))return null;
 const node=Object.fromEntries(assetModel.zones.map(z=>[z.id,z.access_node_id]));
 return option.sequence.map((id,i)=>{const next=option.sequence[i+1],leg=next&&ex.legs.find(l=>l.from===node[id]&&l.to===node[next]);return leg?trimNumber(leg.distance_m):null});
}
function conceptStory(option,zones,legs=null,showZoneIds=false){
 return `<ol class="story-sequence" aria-label="관람 순서">${option.sequence.map((id,i)=>{
  const zone=zones.find(z=>z.id===id),hero=id===option.hero_zone_id;
  return `<li class="${hero?'hero-zone':''}" data-zone-role="${zoneRole(zone||{id})}"><span class="story-step" aria-hidden="true">${String(i+1).padStart(2,'0')}</span><span class="story-scene"><b>${esc(zone?.name||id)}${showZoneIds?` <code class="story-zone-id">${esc(id)}</code>`:''}</b><small>${hero?'대표 경험':esc(zone?.message||'관람 순서 '+(i+1))}</small></span>${legs?.[i]!=null?`<span class="story-leg mono" title="다음 존까지 계산한 동선 길이 · 체험 품질 점수가 아닙니다">${esc(legs[i])} m</span>`:''}</li>`;
 }).join('')}</ol>`;
}
const zoneAccessLabels={public:'공개 관람',partner:'파트너 상담',operational:'운영 전용'};
function zoneAccessLabel(zone){return zoneAccessLabels[zone.role]||'역할 미지정'}
function conceptContext(program=displayProgram(),candidate=coverCandidate()){
 const draft=program.concept_drafts||{};
 const options=displayList(candidate?.concepts||draft.options).filter(option=>Array.isArray(option.sequence)&&Array.isArray(option.reference_ids));
 return {options,selectedId:candidate?candidate.selected_concept_id:draft.selected_id,spatial:!!candidate};
}
function conceptEditableFields(option){
 return Object.fromEntries(['id','title','tagline','spatial_thesis','hero_zone_id','sequence','impact_hypothesis','production_caveat','reference_ids','portal_note','assumptions'].filter(key=>key in option).map(key=>[key,option[key]]));
}
async function persistConceptPreview({preview,program,baseText,selectedId,projectId,token,serial}){
 if(activeProject?.id!==projectId||workspaceToken!==token||$('program').value!==baseText||projectEditSerial!==serial)throw Error('확인 중 입력이 바뀌었습니다. 현재 입력을 유지했으니 다시 확인해 주세요.');
 if(!Array.isArray(preview.options)||typeof preview.input_fingerprint!=='string'||preview.geometry_evaluated!==false||preview.approved!==false)throw Error('컨셉 확인 응답이 올바르지 않습니다. 입력은 유지했습니다.');
 const chosen=preview.options.some(option=>option.id===selectedId)?selectedId:null;
 const next={...program,concept_drafts:{input_fingerprint:preview.input_fingerprint,options:preview.options,selected_id:chosen}};
 const text=JSON.stringify(next,null,2),draft={...workspaceDraft(),program_text:text,stage:'concept',authoring:null};
 const out=await post('/api/general/workspace/save',{program:next,draft,expected_version:workspaceVersion,authoring_base_program_text:baseText});
 await hydrateProjectWorkspace(out);showWorkbench('concept');
}
async function createConceptPreview(selectedId){
 if(conceptPreviewBusy||authoringBusy()||loading||sampleLoading||candidateBusy||projectBusy||projectConflict)return;
 if(pendingAuthoring()){focusAuthoringApply();return}
 let program;try{program=parseInput()}catch(error){message(error.message,true);openSettings('json');return}
 if(hasBriefDraft(program.brief)){focusBriefSave();return}
 if(!program.brief?.goal||!program.brief?.audience){showWorkbench('brief',true);return}
 if(!program.zones?.length){openProgramEditor('zones');return}
 if(coverCandidate()){openProgramEditor('concepts');return}
 showWorkbench('concept');
 if(!await flushWorkspaceSave())return;
 if(conceptPreviewBusy||authoringBusy()||loading||sampleLoading||candidateBusy||projectBusy||projectConflict)return;
 try{program=parseInput()}catch(error){message(error.message,true);return}
 if(pendingAuthoring()){focusAuthoringApply();return}
 if(hasBriefDraft(program.brief)){focusBriefSave();return}
 const baseText=$('program').value,projectId=activeProject.id,token=workspaceToken,serial=projectEditSerial;
 const previous=program.concept_drafts,request={program};
 if(previous&&Array.isArray(previous.options))request.options=previous.options.map(conceptEditableFields);
 conceptPreviewBusy=true;conceptPreviewError='';renderEvidence(displayProgram(),null);updateActions();
 try{
  const preview=await post('/api/general/concepts/preview',request);
  await persistConceptPreview({preview,program,baseText,projectId,token,serial,selectedId:selectedId??previous?.selected_id});
  exhibitToast(selectedId?'컨셉을 선택해 입력에 저장했습니다. 공간 계산은 아직 수행하지 않았습니다.':'컨셉 초안을 저장했습니다. 내러티브와 관람 순서를 편집할 수 있습니다.');
  if(selectedId)openConceptDetail();
 }catch(error){
  const issues=error.detail?.issues||[];
  conceptPreviewError=error.status===409?'저장된 입력과 편집 기준이 달라 반영하지 못했습니다. 현재 초안은 유지했습니다.':error.message;
  if(issues.length)conceptPreviewError+=' '+issues.map(issue=>issue.message).filter(Boolean).join(' ');
 }finally{
  conceptPreviewBusy=false;renderEvidence(displayProgram(),coverCandidate());updateActions();
  if(conceptPreviewError){$('conceptFeedback').focus({preventScroll:true});$('conceptFeedback').scrollIntoView({block:'nearest'})}
 }
}
async function selectWorkbenchConcept(id){
 if(pendingAuthoring()){focusAuthoringApply();return}
 if(coverCandidate())return selectConcept(id);
 const context=conceptContext();
 if(context.selectedId===id){openConceptDetail();return}
 if(context.options.some(option=>option.id===id))await createConceptPreview(id);
}
function renderEvidence(p,c){
 const refs=p.references,site=p.site,brief=p.brief||{},context=conceptContext(p,c),opts=context.options;
 const canPreview=brief.goal&&brief.audience,unknownMinimum=new Set(p.input_provenance?.unknown_min_area_zone_ids||[]),restoredTargets=p.input_provenance?.target_area_source==='saved_geometry';
 $('briefRefs').innerHTML=`<section class="brief-evidence"><div class="detail-head"><h2>현장 조건</h2><button type="button" data-authoring="site">현장 편집</button></div><p>${esc(coverSiteStatus[site.status]||'현장 미검증')} · 입구 ${site.entrances.length}개 · 출구 ${site.exits.length}개</p><p>${esc(site.evidence||'현장 근거가 입력되지 않았습니다.')}</p><div class="brief-site-map">${coverPlanSvg(site).replaceAll('coverClip','briefClip')}</div><button type="button" data-settings="dxf">현장 도면 가져오기</button></section>
 <section class="brief-evidence"><div class="detail-head"><h2>존 요구 사항</h2><button type="button" data-authoring="zones">존·관람 순서 편집</button></div><p class="minor">${restoredTargets?'면적은 복원 도면 기준입니다. 원래 요구 면적을 확인하세요.':'목표 면적은 비율 배분의 기준입니다. 최소 가용 면적과 실제 배치 면적은 별도로 검증합니다.'}</p>${p.zones.length?`<div class="brief-zone-table"><table><thead><tr><th scope="col">존</th><th scope="col">대상</th><th scope="col">${restoredTargets?'복원 면적':'목표 면적'}</th><th scope="col">최소 가용</th></tr></thead><tbody>${p.zones.map(z=>`<tr><th scope="row">${esc(z.name||z.id||'미정')}</th><td>${esc(zoneAccessLabel(z))}</td><td>${z.target_area_m2==null?'—':esc(trimNumber(z.target_area_m2))+' ㎡'}</td><td${unknownMinimum.has(z.id)?' class="minimum-unconfirmed"':''}>${unknownMinimum.has(z.id)?'미확인':z.min_area_m2==null?'—':esc(trimNumber(z.min_area_m2))+' ㎡'}</td></tr>`).join('')}</tbody></table></div>`:'<p>입력된 존이 없습니다.</p>'}</section>
 <section class="brief-evidence"><div class="detail-head"><h2>전시품 <small>${p.assets.length}개</small></h2><button type="button" data-authoring="assets">전시품 편집</button></div><p>배정 존, 폭·깊이·높이, 서비스 여유와 치수 근거를 작성합니다.</p><p class="minor">${p.assets.slice(0,5).map(asset=>esc(asset.name||asset.id)).join(' · ')}${p.assets.length>5?' 외 '+(p.assets.length-5)+'개':''}</p></section>
 <section class="brief-evidence"><div class="detail-head"><h2>레퍼런스 <small>${refs.length}건</small></h2><button type="button" data-authoring="references">레퍼런스 편집</button></div>${refs.map(ref=>`<p class="ref-row"><code>${esc(ref.id||'ID 미정')}</code><b>${esc(ref.title||'제목 미정')}</b><span class="tag">사용자 제공 · 미검증</span></p>`).join('')||'<p>제공된 레퍼런스가 없습니다.</p>'}</section>`;
 $('conceptBrief').innerHTML=`<span class="minor">${esc(brief.brand||'브랜드 미정')} · 브리프</span><h2>${esc(brief.title||'브랜드 경험 방향')}</h2><p>${esc(brief.goal||'경험 목표 미입력')}</p><span class="minor">관람객 · ${esc(brief.audience||'미정')}</span>`;
 let scope=$('conceptScope');if(!scope){scope=document.createElement('p');scope.id='conceptScope';scope.className='minor';$('conceptBrief').after(scope)}
 const operational=p.zones.filter(zone=>zone.role==='operational');scope.hidden=!operational.length;
 scope.textContent=operational.length?'관람 대상에서 제외: '+operational.map(zone=>zone.name||zone.id).join(', ')+' · 운영 공간과 전시품은 도면에 유지됩니다. 공개·운영 동선의 물리적 분리는 아직 평가하지 않습니다.':'';
 const chosenConcept=opts.find(opt=>opt.id===context.selectedId);
 const sourceBadge=$('conceptSourceBadge');
 if(sourceBadge){const authored=chosenConcept?.generator==='user_authored_unapproved',includesEdits=opts.some(opt=>opt.generator==='user_authored_unapproved');sourceBadge.className=includesEdits?'badge':'badge badge--template';sourceBadge.textContent=authored?'직접 편집 · 미승인':includesEdits?'직접 편집 포함 · 미승인':'규칙 기반 초안 · 편집 가능'}
 $('conceptSelection').textContent=chosenConcept?'선택한 컨셉 · '+chosenConcept.title:opts.length?opts.length+'개 초안 · 아직 선택하지 않았습니다.':'';
 $('conceptSelection').hidden=!opts.length;
 $('conceptFeedback').hidden=!conceptPreviewError;$('conceptFeedback').textContent=conceptPreviewError;$('conceptFeedback').tabIndex=-1;
 const galleryOptions=chosenConcept?[chosenConcept,...opts.filter(opt=>opt!==chosenConcept)]:opts;
 $('conceptGallery').innerHTML=conceptPreviewBusy?coverSkeleton([80,60,90],'컨셉 입력과 관람 순서를 확인하는 중…',true):galleryOptions.map(opt=>{
  const i=opts.indexOf(opt),hero=p.zones.find(z=>z.id===opt.hero_zone_id);
  const active=opt.id===context.selectedId;
  // An actual candidate layout is shown only for its own selected concept.
  const linked=active&&c&&assetModel&&c.selected_concept_id===opt.id;
  const story=conceptStory(opt,p.zones,conceptLegs(opt,c),linked);
  const experienceBoard=linked?`<section class="concept-spatial-pair" aria-label="선택한 컨셉과 실제 공간 배치"><figure class="concept-spatial-figure"><div class="concept-spatial-image">${candidateThumbnail(assetModel,{inline:true,width:680,height:420,compact:true,detail:true,zoneLabels:'id',heroId:opt.hero_zone_id})}</div><figcaption>현재 후보 ${esc(c.label||c.id)} · Rev ${esc(assetModel.revision)} / 진하게 표시된 존은 대표 경험 장소입니다. 관람 순서는 계획 정보이며 체류·시야는 검증 전입니다.</figcaption><button type="button" data-go="spatial">실제 배치에서 보기</button></figure><div class="concept-spatial-journey"><h4>관람 경험의 흐름</h4>${story}</div></section>`:story;
  return `<article class="concept-tile ${active?'is-selected':''}"><div class="concept-eyebrow"><small>컨셉 ${String(i+1).padStart(2,'0')}</small>${active?'<span class="concept-selected"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="m3 8 3 3 7-7" fill="none" stroke="currentColor" stroke-width="2"/></svg>선택됨</span>':''}</div><h3>${esc(opt.title)}</h3><p>${esc(opt.spatial_thesis)}</p>${experienceBoard}<dl class="concept-rationale"><dt>대표 경험</dt><dd>${esc(hero?.name||opt.hero_zone_id||'미지정')}${hero?.message?' · '+esc(hero.message):''}</dd><dt>영향 가설</dt><dd>${esc(opt.impact_hypothesis||'미기재')}</dd></dl><div class="concept-foot"><small>연결 근거 · ${esc(opt.reference_ids.join(' · ')||'미등록')}</small><button type="button" data-workbench-concept="${esc(opt.id)}" aria-pressed="${active}"${active?' aria-controls="conceptDetail"':''}>${active?'선택한 컨셉 · 상세 보기':'이 컨셉 선택'}</button></div></article>`;
 }).join('')||`<div class="workbench-panel task-empty"><h2>관람 경험부터 구성하세요</h2><p>${canPreview?p.zones.length?'브리프와 존을 바탕으로 내러티브·대표 경험·관람 순서를 비교합니다. 현장 도면이나 배치 계산은 아직 필요하지 않습니다.':'경험을 담을 존을 먼저 작성하세요. 면적과 동선 검증은 공간 단계에서 진행합니다.':'경험 목표와 관람객을 적으면 배치 생성 전에도 컨셉 초안을 작성할 수 있습니다.'}</p><button type="button" class="primary" ${canPreview?p.zones.length?'data-preview-concepts':'data-authoring="zones"':'data-go="brief"'}>${canPreview?p.zones.length?'컨셉 초안 만들기':'존 작성하기':'브리프 작성하기'}</button></div>`;
 $('conceptSelection').textContent+=(opts.length&&!context.spatial?' · 공간 기하·동선 미평가':'');
 $('refs').innerHTML=`<div class="detail-head"><h2 class="subheading">레퍼런스 보드 <small>${refs.length}건 · 독립 검증 전</small></h2><button type="button" data-authoring="references">자료 편집</button></div><div class="ref-grid">${refs.map(r=>`<article class="workbench-panel ref-note"><code>${esc(r.id||'ID 미정')}${r.zone_id?' · '+esc(r.zone_id):''}</code><h3>${esc(r.title||'제목 미정')}</h3><p>${esc(r.observation||'관찰 내용 미기재')}</p><p class="minor">출처: ${esc(r.source||'미기재')}</p><span class="tag">사용자 제공 · 미검증</span> ${c&&r.id?`<button type="button" data-ref-review="${esc(r.id)}">출처 검토 기록</button>`:''}</article>`).join('')||'<p>제공된 레퍼런스가 없습니다.</p>'}</div>`;
 renderConceptDetail();
}
function renderConceptDetail(){
 const context=conceptContext(),opt=context.options.find(x=>x.id===context.selectedId),detail=$('conceptDetail');
 detail.hidden=!(opt&&conceptOpen);$('conceptLayout').classList.toggle('has-detail',!detail.hidden);
 if(detail.hidden)detail.replaceChildren();
 if(!detail.hidden)detail.innerHTML=`<div class="detail-head"><h2>선택한 컨셉</h2>${closeDetail(detail.id)}</div><span class="tag">미승인 기획 초안${context.spatial?'':' · 공간 미평가'}</span><h3>${esc(opt.title)}</h3><p>${esc(opt.spatial_thesis)}</p><h3>영향 가설</h3><p>${esc(opt.impact_hypothesis)}</p><h3>제작 시 확인</h3><p>${esc(opt.production_caveat)}</p><p>근거 ${esc(opt.reference_ids.join(', ')||'미등록')}</p><div class="group"><button type="button" data-authoring="concepts" data-entity="${esc(opt.id)}">컨셉 편집</button>${context.spatial?'<button type="button" data-go="critique" data-focus="planningReview">검토 항목 보기</button>':'<button type="button" data-authoring="site">공간 조건 작성</button>'}</div>`;
}
function openConceptDetail(){conceptOpen=true;renderConceptDetail();$('conceptDetail').querySelector('button')?.focus({preventScroll:true})}
const reviewTitles={CONCEPT_NOT_SELECTED:'컨셉 선택 필요',STORY_SEQUENCE_INVALID:'관람 순서 확인',STORY_SCENE_MISMATCH:'컨셉과 장면 순서 불일치',HERO_REFERENCE_MISSING:'대표 존 근거 부족',JOURNEY_NOT_RECALCULATED:'동선 미평가',JOURNEY_DISTANCE_PROXY:'동선 계산 결과',SOURCE_REVIEW_PENDING:'출처 검토 대기',SOURCE_CONFLICT:'출처 내용 불일치',REFERENCE_RIGHTS_UNCLEAR:'이용 권리 확인 필요',HUMAN_SOURCE_REVIEW_ONLY:'사람이 남긴 출처 검토',REFERENCES_UNVERIFIED:'레퍼런스 독립 검증 전',NO_REFERENCE_SOURCES:'제공된 출처 없음',BX_REVIEW_PENDING:'BX 평가 대기',HUMAN_BX_ASSESSMENT_ONLY:'사람이 남긴 BX 평가',BUDGET_NOT_ESTIMATED:'예산 미산정'};
const reviewSeverity={blocker:'수정 필요',review:'확인 필요',info:'참고'};
// Translate only application-generated finding codes; source records stay verbatim in details.
const reviewMessages={
 CONCEPT_NOT_SELECTED:['아직 선택한 컨셉이 없습니다.','컨셉의 관람 순서를 비교하고 사용할 초안을 선택하세요.'],
 STORY_SEQUENCE_INVALID:['관람 순서에 누락되거나 중복된 존이 있습니다.','공간 프로그램의 존과 관람 순서를 대조하세요.'],
 STORY_SCENE_MISMATCH:['선택한 컨셉과 장면의 순서가 다릅니다.','컨셉을 다시 선택해 장면과 관람 순서를 맞추세요.'],
 HERO_REFERENCE_MISSING:['대표 경험을 뒷받침하는 근거가 연결되지 않았습니다.','대표 존에 관련 레퍼런스를 연결하고 출처를 검토하세요.'],
 JOURNEY_NOT_RECALCULATED:['현재 관람 순서의 동선을 아직 계산하지 않았습니다.','컨셉을 선택해 현재 후보에서 동선을 다시 계산하세요.'],
 JOURNEY_DISTANCE_PROXY:['이동 거리는 기하 계산값이며 경험의 품질 점수가 아닙니다.','시야·체류·관람 맥락을 함께 검토하세요.'],
 SOURCE_REVIEW_PENDING:['출처를 대조하고 판단 근거를 기록해야 합니다.','인용한 자료와 관찰 내용을 대조한 뒤 검토자와 근거를 기록하세요.'],
 SOURCE_CONFLICT:['출처 내용과 기획에 인용한 내용이 일치하지 않습니다.','불일치한 내용을 확인하고 근거 또는 해석을 수정하세요.'],
 REFERENCE_RIGHTS_UNCLEAR:['레퍼런스의 이용 권리가 확인되지 않았습니다.','권리자와 이용 범위를 확인하세요.'],
 HUMAN_SOURCE_REVIEW_ONLY:['사람의 출처 검토 기록이 있습니다. 독립 검증이나 이용 허가를 뜻하지 않습니다.','원문·권리·현재 기획과의 관련성을 함께 확인하세요.'],
 REFERENCES_UNVERIFIED:['입력된 레퍼런스는 독립적으로 검증되지 않았습니다.','작성자·관련성·이용 권리·원문의 정확성을 확인하세요.'],
 NO_REFERENCE_SOURCES:['기획을 뒷받침하는 출처가 입력되지 않았습니다.','브리프에 관찰 내용과 출처를 추가하세요.'],
 BX_REVIEW_PENDING:['현재 컨셉과 후보 버전에 대한 BX 평가가 필요합니다.','사람 평가에서 점수와 판단 근거를 기록하세요.'],
 HUMAN_BX_ASSESSMENT_ONLY:['기획자의 주관적 BX 평가가 기록되어 있습니다.','대상 관람객의 실제 경험은 사용성 평가로 확인하세요.'],
 BUDGET_NOT_ESTIMATED:['현재 기획의 예산이 산정되지 않았습니다.','제작·설치·운영 조건에 맞춰 비용을 확인하세요.']
};
const findingCopy=f=>reviewMessages[f.code]||[f.observation,f.action];
const siteFindings=[
 {code:'현장 실측',severity:'review',observation:'도면 단위·기둥·출입 위치는 검증되지 않았습니다.',action:'현장에서 실측 도면과 대조하세요.'},
 {code:'피난·접근성',severity:'review',observation:'계산한 동선은 피난 또는 접근성 승인이 아닙니다.',action:'실제 운영 동선과 적용 기준을 전문가와 확인하세요.'},
 {code:'설치·운영 조건',severity:'review',observation:'장비 치수·가동 반경·하중·전원과 자료 권리는 확인되지 않았습니다.',action:'공급사·전문가·권리자에게 확인하세요.'}
];
const findings=()=>[...(coverCandidate()?.planning_review?.findings||[]),...siteFindings].sort((a,b)=>['blocker','review','info'].indexOf(a.severity)-['blocker','review','info'].indexOf(b.severity));
function renderCritique(c){
 const validReviews=(c?.expert_reviews||[]).filter(r=>r.concept_id===c.selected_concept_id&&r.source_revision===assetModel?.revision);
 const ex=c?.experience?.status==='computed_proxy'?c.experience:null;
 $('critiqueSummary').innerHTML=[['machine','기하 검사',c?`오류 ${c.errors}건`:'미평가'],['human','BX 평가',validReviews.length?validReviews.length+'건 기록':'평가 대기'],...(c?[['route','관람 순서별 예상 거리',formatMeters(ex?.itinerary_length_m),'입구 → 지정 존 → 출구 · 재통과 포함']]:[]),...(ex?[['detour','우회비',Number.isFinite(ex.detour_ratio)?trimNumber(ex.detour_ratio):'미계산']]:[])].map(([k,label,value,note])=>`<section class="critique-section critique-section--${k}"><h2>${label}</h2><strong>${esc(value)}</strong>${note?`<small class="minor">${note}</small>`:''}</section>`).join('')+`<span class="critique-context">${c?esc(c.label||c.id)+' · 후보 Rev '+esc(assetModel?.revision):'배치안을 생성하면 검사 결과가 표시됩니다.'}</span>`;
 const list=$('planningReview'),detail=$('findingDetail');
 const focused=detail.contains(document.activeElement)?document.activeElement:null;
 list.tabIndex=-1;detail.remove();
 list.innerHTML=`<div class="detail-head"><h2>검토 항목 <small>${findings().length}</small></h2>${c?.reference_evidence?.length?`<button type="button" data-ref-review="" aria-controls="findingDetail" aria-expanded="${findingIndex==='source'}">출처 검토 기록</button>`:''}</div>`+findings().map((f,i)=>`<div class="finding-item"><button type="button" class="finding-row" data-finding="${i}" aria-controls="findingDetail" aria-expanded="${i===findingIndex}"><span class="tag severity-${esc(f.severity)}">${esc(reviewSeverity[f.severity]||'참고')}</span><span><b>${esc(reviewTitles[f.code]||f.code)}</b><small>${esc(findingCopy(f)[0])}</small></span><svg class="finding-chevron" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></button></div>`).join('');
 $('critiqueIssues').append(detail);renderLegs(c);
 $('bxGate').innerHTML=c?.selected_concept_id?'선택한 컨셉의 점수는 주관적 기록이며 인증이 아닙니다.':'평가를 기록하려면 먼저 컨셉을 선택하세요. <button type="button" data-go="concept">컨셉 고르기</button>';
 for(const field of $('expertReviewPanel').querySelectorAll('input,select,textarea'))field.disabled=!c?.selected_concept_id;
 renderFinding();
 if(focused?.getClientRects().length)focused.focus({preventScroll:true});
}
function renderLegs(c){
 const box=$('critiqueLegs'),ex=c?.experience;
 if(!box)return;
 if(!ex||ex.status!=='computed_proxy'||!ex.legs?.length||!assetModel){box.hidden=true;box.replaceChildren();return}
 const byNode=Object.fromEntries(assetModel.zones.map(z=>[z.access_node_id,z.id])),name=n=>byNode[n]||(/^ent/i.test(n)?'입구':/^(ext|exit)/i.test(n)?'출구':n),longest=Math.max(...ex.legs.map(l=>l.distance_m));
 box.hidden=false;
 box.innerHTML='<h2 class="rail-title">입구 → 출구 · 구간 길이 (m)</h2><ol class="legs-bar" aria-label="구간별 동선 길이">'+ex.legs.map(l=>'<li style="flex:'+l.distance_m+' 1 0" data-long="'+(l.distance_m===longest)+'"><b>'+esc(trimNumber(l.distance_m))+'</b><span>'+esc(name(l.from))+'→'+esc(name(l.to))+'</span></li>').join('')+'</ol>';
}
function renderFinding(){
 const f=findings()[findingIndex],body=$('findingBody'),c=coverCandidate();
 const detail=$('findingDetail');detail.hidden=findingIndex===null;$('critiqueIssues').classList.toggle('has-detail',!detail.hidden);
 if(detail.hidden)return;
 body.innerHTML=`<div class="detail-head"><h2>${f?'항목 상세':'출처 검토'}</h2>${closeDetail(detail.id)}</div>`+(f?`<h3>${esc(reviewTitles[f.code]||f.code)}</h3><p>${esc(findingCopy(f)[0])}</p><h3>후속 조치</h3><p>${esc(findingCopy(f)[1])}</p><p class="minor">연결된 출처: ${esc((f.reference_ids||[]).join(', ')||'없음')}</p><details class="finding-original"><summary>검사 원문·코드</summary><code>${esc(f.code)}</code><p>${esc(f.observation)}</p><p>${esc(f.action)}</p></details>`:'');
 $('sourceReviewPanel').hidden=!c?.reference_evidence?.length||(!!f&&!f.reference_ids?.length);
}
function openFinding(index,ref=''){
 findingIndex=index??'source';renderCritique(coverCandidate());
 const from=ref||findings()[index]?.reference_ids?.[0];
 if(from&&[...$('refReviewId').options].some(o=>o.value===from))$('refReviewId').value=from;
 if(!$('sourceReviewPanel').hidden)$('sourceReviewPanel').open=true;
 focusInWorkbench($('findingBody').querySelector('button'));
}
function closeSelection(id){
 let restore;
 if(id==='inspectorPane'){
  const pin=[...$('preview').querySelectorAll('[data-asset]')].find(el=>el.dataset.asset===assetSelected);
  restore=assetTrigger?.isConnected?assetTrigger:pin||$('canvasFit');
  assetSelected=null;assetTrigger=null;clearAssetError();paintAssetSelection();
 }else if(id==='conceptDetail'){
  restore=$('conceptGallery').querySelector('.is-selected button');conceptOpen=false;renderConceptDetail();
 }else{
  restore=Number.isInteger(findingIndex)?$('planningReview').querySelector(`[data-finding="${findingIndex}"]`):$('planningReview').querySelector('[data-ref-review]');
  findingIndex=null;renderCritique(coverCandidate());
  if(restore?.dataset.finding)restore=$('planningReview').querySelector(`[data-finding="${restore.dataset.finding}"]`);
  else restore=$('planningReview').querySelector('[data-ref-review]')||$('planningReview');
  if(restore)focusInWorkbench(restore);
  return;
 }
 restore?.focus({preventScroll:true});
}
function drawingSheetForm(prefix){
 const links=$('drawingSheetHost');
 if(!links)return null;
 const current=$('drawingSheetForm');
 if(current)return current;
 const form=document.createElement('form');
 form.id='drawingSheetForm';form.className='workbench-panel';form.method='get';
 form.action=prefix+'/drawing-sheet.html';form.target='_blank';form.rel='noopener';
 form.innerHTML='<h3>기본설계 시트</h3><p>같은 배치안의 평면·입면·단면을 한 시트에서 확인합니다.</p>'+
  '<input type="hidden" name="version"><input type="hidden" name="workspace_token" value="'+esc(workspaceToken)+'"><p role="status" data-drawing-status>후보 리비전과 도면 단위 확인 중…</p>'+
  '<fieldset hidden disabled aria-describedby="drawingCutHelp"><legend>절단선 A–A′</legend>'+
  '<p id="drawingCutHelp">평면의 로컬 좌표(미터)로 시작점 A와 끝점 A′를 입력하세요. 절단선은 현장 내부를 통과해야 합니다.</p><div class="drawing-cut-fields">'+
  [['ax','A · X'],['ay','A · Y'],['bx','A′ · X'],['by','A′ · Y']].map(([name,label])=>
   '<div class="workbench-field"><label for="drawing-'+name+'">'+label+' (m)</label>'+
   '<input class="input" type="number" step="any" min="-10000000" max="10000000" id="drawing-'+name+'" name="'+name+'" autocomplete="off" required></div>').join('')+
  '</div><div class="actions"><button type="submit" class="primary">기본설계 HTML 열기</button>'+
  '<button type="submit" formaction="'+prefix+'/drawing-sheet.svg">기본설계 SVG 열기</button></div>'+
  '<div class="drawing-set" role="group" aria-labelledby="drawingSetTitle"><h4 id="drawingSetTitle">Revision 산출물 세트 · 평면·입면·단면·BLEND</h4>'+
  '<p>평면·입면·단면 SVG와 편집 가능한 3D 모델을 함께 저장합니다. 렌더 이미지가 필요하면 아래 옵션을 켜세요.</p>'+
  '<p class="minor drawing-set-note" id="drawingBlenderNote" role="status" data-blender-status>Blender 확인 중…</p>'+
  '<div class="drawing-set-render" data-render-options><label class="drawing-set-check" for="drawingRenderToggle"><input type="checkbox" id="drawingRenderToggle" data-render-toggle aria-describedby="drawingRenderHint"> 재질·조명·카메라 렌더 포함 <span class="minor">(시점 4종 PNG + 스타일 적용 BLEND)</span></label>'+
  '<div class="workbench-field"><label for="drawingRenderPreset">렌더 품질</label><select class="input" id="drawingRenderPreset" data-render-preset disabled><option>불러오는 중…</option></select></div>'+
  '<p class="minor" id="drawingRenderHint" data-render-hint>아이소·탑·정면·선택한 입구의 시점을 만듭니다. 연결된 입구를 확인할 수 없으면 입구 시점은 생략합니다. 높이 미확정 객체는 평면으로 표시하며, 개념 검토용 이미지입니다.</p></div>'+
  '<div class="actions"><button type="button" class="primary" data-drawing-set-run="full" aria-describedby="drawingBlenderNote">도면 3종 + BLEND 생성</button>'+
  '<button type="button" data-drawing-set-run="svg">도면 3종만 생성 (BLEND 제외)</button></div>'+
  '<p role="status" aria-live="polite" data-drawing-set-status></p><div role="alert" class="drawing-set-error" data-drawing-set-error hidden></div>'+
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
  note.innerHTML=s.available?'Blender 사용 가능 · 생성한 모델을 다시 열어 원본과 대조한 뒤 내보냅니다.':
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
 if(d&&typeof d==='object')return (d.failed_rows?.length?'3D 모델과 원본 데이터의 대조 검증을 통과하지 못했습니다.':d.message||'생성 요청을 완료하지 못했습니다.')+(d.code?' ['+d.code+']':'')+(d.stage?' · '+({plain_verify:'기본 모델 검증',styled_verify:'스타일 모델 검증'}[d.stage]||d.stage):'');
 return typeof d==='string'?d:'요청이 실패했습니다 (HTTP '+status+')';
}
function renderSummary(r){
 const made=r.views.map(v=>v.label+(v.from_entrance?' ('+v.from_entrance+')':'')).join(' · '),skipped=Object.entries(r.views_skipped||{});
 return '<dt>렌더</dt><dd>'+esc(r.preset_label)+' · '+esc(r.resolution[0])+'×'+esc(r.resolution[1])+' · 시점 '+esc(r.views.length)+'종: '+esc(made)+
  (skipped.length?'<br><b>건너뜀:</b> '+skipped.map(([k,why])=>esc(k)+' — '+esc(why)).join(', '):'')+'</dd>'+
  '<dt>원본 객체 불변</dt><dd>원본 객체 '+esc(r.source_objects_checked)+'개의 ID·위치·치수가 렌더 전후 같음'+(r.source_unchanged?' ✓':' ✗')+' · 스타일 BLEND 재오픈 '+esc(r.styled_check.total-r.styled_check.failed)+'/'+esc(r.styled_check.total)+
  ' 항목 일치 · 높이 미확정 객체는 평면 유지 · 사이트 높이 '+esc(r.height_note)+'</dd>';
}
function renderLabelLegend(render){
 const labels=render?.label_legend||[];if(!labels.length)return '';
 return '<details class="render-label-key"><summary>렌더 표시 번호와 객체 · '+labels.length+'개</summary><p class="minor">번호는 그림을 읽기 위한 표시입니다. 도면과 3D 객체의 전체 ID는 유지됩니다. 시점별로 겹치는 표시는 생략할 수 있습니다.</p><dl class="drawing-set-meta">'+labels.map(row=>'<dt>'+esc(row.display_text)+'</dt><dd>'+esc(row.name||row.source_id)+' <code>'+esc(row.source_id)+'</code></dd>').join('')+'</dl></details>';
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
   '<dt>BLEND</dt><dd>선택에 따라 BLEND를 제외했습니다. 필요한 경우 같은 Revision에서 ‘도면 3종 + BLEND 생성’을 선택하세요.</dd>')+
  (m.render?renderSummary(m.render):'')+'</dl>'+renderLabelLegend(m.render)+
  '<ul class="drawing-set-files">'+rows.map(f=>'<li><div class="drawing-set-file"><b>'+esc(f.label)+'</b> <span class="minor">'+fmtBytes(f.bytes)+'</span>'+
   (f.role==='render'?'<a href="'+esc(f.url)+'" target="_blank" rel="noopener" class="drawing-set-thumb-link"><img class="drawing-set-thumb" decoding="async" src="'+esc(f.url)+'" alt="'+esc(f.label)+' 미리보기 (새 탭에서 크게 보기)"></a>':'')+
   '<code class="filename">'+esc(f.filename)+'</code><span class="minor">SHA-256</span> <code class="sha">'+esc(f.sha256)+'</code></div>'+
   '<a class="btn" href="'+esc(f.url)+'" download="'+esc(f.filename)+'" aria-label="'+esc(f.label)+' 다운로드: '+esc(f.filename)+'">다운로드</a></li>').join('')+'</ul>'+
  (blend?'<p class="minor">.blend 파일명의 해시는 실행마다 달라질 수 있으며 Revision 차이가 아닙니다. SVG·Spatial JSON'+(m.render?'·렌더 PNG':'')+' 해시는 같은 입력이면 변하지 않습니다.</p>':'')+
  (m.render?'<p class="minor">렌더 이미지는 개념 시각화입니다. 표시 번호의 전체 객체 ID로 도면 P01·E01·S01과 대조하세요. 높이 미확정 객체는 평면(z=0)으로 그려지며 제안서·시공·법규·안전 승인이 아닙니다.</p>':'')+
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
 status.textContent=wantRender?'도면 3종·BLEND·렌더 4종 생성과 원본 대조 검증을 진행하고 있습니다…':withBlend?'도면 3종과 BLEND를 생성하고, 모델을 다시 열어 원본과 대조하고 있습니다…':'도면 3종(SVG)을 생성하고 있습니다…';
 let landing=null;
 try{
  const r=await fetch(prefix+'/drawing-set',{method:'POST',headers:{'Content-Type':'application/json','X-Exhibit-Workspace':workspaceToken},body:JSON.stringify(body)});
  const out=await r.json().catch(()=>null);
  if(!r.ok)throw Object.assign(Error(drawingSetError(out,r.status)),{detail:out?.detail,status:r.status});
  if(!form.isConnected)return;
  renderDrawingSet(box,out);box.hidden=false;landing=box.querySelector('[data-drawing-set-heading]');
  status.textContent='생성 완료: '+out.files.filter(f=>f.role!=='source').length+'개 파일 · 같은 Spatial JSON '+out.spatial_json.sha256.slice(0,12)+'…';
 }catch(err){
  if(!form.isConnected)return;
  status.textContent='';fail.replaceChildren();
  const summary=document.createElement('p');summary.textContent='생성하지 못했습니다. '+err.message;fail.append(summary);
  if(err.detail&&typeof err.detail==='object'){
   for(const row of err.detail.failed_rows||[]){
    const data=typeof row.detail==='object'&&row.detail?{...row,...row.detail}:row,id=data.object_id;
    if(!id)continue;
    const entry=document.createElement('p'),difference=data.max_error_m??data.max_coordinate_error_m;
    entry.textContent=id+(Number.isFinite(difference)?' · 최대 좌표 오차 '+difference.toExponential(3)+'m':'')+(Number.isFinite(data.tolerance_m)?' · 허용 '+data.tolerance_m.toExponential(3)+'m':'');
    if(assetModel?.assets.some(a=>a.id===id)){const inspect=document.createElement('button');inspect.type='button';inspect.dataset.inspectFailedAsset=id;inspect.textContent='도면에서 전시품 확인';entry.append(' ',inspect)}
    fail.append(entry);
   }
   const details=document.createElement('details'),title=document.createElement('summary'),raw=document.createElement('pre');
   title.textContent='검증 상세 · 객체·좌표·허용 오차';raw.tabIndex=0;raw.textContent=JSON.stringify(err.detail,null,2);details.append(title,raw);fail.append(details);
  }
  fail.hidden=false;landing=fail;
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

let drawingSheetKey='';
function updateDrawingSheet(c,ready){
 const host=$('drawingSheetHost');
 if(!host)return;
 const key=ready?[workspaceToken,plan.source_sha256,c.id,outputSnapshot].join('/'):'';
 if(key===drawingSheetKey)return;
 drawingSheetKey=key;
 host.replaceChildren();
 if(!ready)return;
 const prefix='/api/general/candidates/'+encodeURIComponent(c.id);
 const form=drawingSheetForm(prefix);
 if(!form)return;
 fetch(exportUrl(c,'data.json'),{cache:'no-store'}).then(response=>{
  if(!form.isConnected||key!==drawingSheetKey)return;
  if(!response.ok)throw Error('HTTP '+response.status);
  const version=response.headers.get('X-Drawing-Version');
  const unitConfirmed=response.headers.get('X-Drawing-Unit-Status')==='confirmed';
  form.elements.namedItem('version').value=version||'';
  const controls=form.querySelector('fieldset');
  controls.disabled=controls.hidden=!version||!unitConfirmed;
  form.querySelector('[data-drawing-status]').textContent=!version?
   '원본이 바뀌었습니다. 배치안을 다시 생성하세요.':!unitConfirmed?
   '도면 단위를 확인하지 못했습니다. 미터 단위를 먼저 확인하세요.':
   '배치안 '+c.id+' · 후보 Rev '+assetModel.revision+' · 미승인';
 }).catch(err=>{
  if(form.isConnected&&key===drawingSheetKey)form.querySelector('[data-drawing-status]').textContent='도면 버전을 확인하지 못했습니다: '+err.message;
 });
}

const formats={'proposal.html':'HTML 기획서','presentation.html':'HTML 발표자료','plan.svg':'SVG 배치도','data.json':'공간 모델 JSON','dxf':'검토용 DXF'};
let previewKey='';
function renderDeliverables(){
 const c=coverCandidate(),ready=Boolean(c&&assetModel&&outputSnapshot&&plan?.source_sha256),revision=assetModel?.revision,format=formats[deliverFormat];
 const panel=$('deliverStale');
 if(stalePlan)panel.textContent=`원본과 다름 · 이전 후보 ${stalePlan.candidate} / 입력 Revision ${stalePlan.revision}. ${stalePlan.detail} 현재 입력으로 다시 생성하세요.`;
 $('deliverFormats').innerHTML=Object.entries(formats).map(([key,label])=>{
  const status=ready?`${c.id} · Rev ${revision}`:stalePlan?'원본과 다름':'생성 전';
  return `<button type="button" data-format="${key}" aria-pressed="${deliverFormat===key}" aria-controls="deliverPreview" title="${esc(status)}" ${ready?'':'disabled'}>${esc(label)}</button>`;
 }).join('');
 $('deliverTitle').textContent=ready?format:'미리보기';
 $('deliverSummary').textContent=ready?`${c.id} · 입력 Revision ${plan.source_revision} · 후보 Revision ${revision}`:'현재 내보낼 수 있는 후보가 없습니다.';
 $('deliverSummary').classList.toggle('sr-only',ready);
 $('revisionInspector').innerHTML=`<dl><dt>프로젝트 원본</dt><dd>Rev ${esc(sourceRev??'—')}</dd><dt>선택 후보</dt><dd>${ready?esc(c.id)+' · Rev '+esc(revision):'—'}</dd><dt>승인</dt><dd>전문 승인 전</dd></dl>`;
 const actions=$('exportLinks'),cad=$('cadcraftOpen');
 if(ready&&deliverFormat==='dxf'){
  if(cad.parentElement!==actions)actions.replaceChildren(cad);
 }else{
  if(cad.parentElement===actions)$('drawingSheetHost').after(cad);
  actions.innerHTML=ready?`<a class="btn primary" target="_blank" rel="noopener" href="${exportUrl(c,deliverFormat)}">${format} ${deliverFormat==='data.json'?'받기':'열기 ↗'}</a>`:'';
 }
 updateDrawingSheet(c,ready);
 const key=ready?[workspaceToken,plan.source_sha256,c.id,outputSnapshot,deliverFormat].join('/'):'empty';
 if(workbenchStage!=='deliver'||key===previewKey)return;
 previewKey=key;
 if(!ready){$('deliverPreview').innerHTML='<div class="empty"><p>배치안을 생성한 뒤 현재 후보에서 산출물을 확인하세요.</p><button type="button" data-go="spatial">공간으로 이동</button></div>';return}
 const url=exportUrl(c,deliverFormat);
 const isDeck=deliverFormat==='presentation.html';
  $('deliverPreview').innerHTML=deliverFormat.endsWith('.html')?`<p class="preview-hint minor">${isDeck?'전체 장표를 아래로 스크롤 · ':''}읽기 전용 · 전체 보기와 인쇄는 HTML을 새 탭에서 열어 이용하세요.</p><iframe${isDeck?' class="presentation-preview"':''} title="${format} 미리보기" sandbox src="${url}&amp;preview=1"></iframe>`:
  deliverFormat==='plan.svg'?`<img src="${url}" alt="${esc(c.id)} 배치도 · 후보 Revision ${esc(revision)}">`:
  deliverFormat==='data.json'?`<pre tabindex="0">${esc(JSON.stringify(assetModel,null,2))}</pre>`:
  '<p class="note">검토용 DXF는 CADCraft에서 별도 복사본으로 엽니다. 원본 CAD를 수정하거나 다시 가져오지 않습니다.</p>';
}
function exportUrl(c,key){
 const query=new URLSearchParams({source_revision:plan.source_revision,source_sha256:plan.source_sha256,snapshot:outputSnapshot,workspace_token:workspaceToken});
 return '/general/output/'+encodeURIComponent(c.id)+'/'+key+'?'+query;
}
async function checkVisibleCandidates(){
 const snapshot=plan,expected=snapshot?.snapshots;
 // The shared progress and next action use candidate data on every workspace.
 if(!expected||candidateBusy)return;
 try{await readSpatialSnapshot(snapshot,expected)}catch(e){
  if(!candidateBusy&&plan===snapshot&&plan.snapshots===expected&&e.status===409)await failCandidate(e,snapshot);
 }
}
function renderSpatialComparison(entries,keys,names,cell,pareto){
 $('spatialComparison').innerHTML=`<h2>대안 비교 · 입력 공통 방문 순서 기준</h2><p class="minor">${esc(comparison.scenario.visitor_sequence?.join(' → ')||'미지정 · 거리 미평가')} · 동일 입력 Revision ${esc(comparison.source_revision)}<br>선택한 컨셉과 별개로 방문 순서를 고정해 비교합니다. 종합점수는 산출하지 않습니다.</p><div class="spatial-compare-cards">${entries.map((x,i)=>`<article class="workbench-panel"><div class="detail-head"><h3>${candidateLetter(i)}안 · ${esc(x.candidate_id)} ${x.candidate_id===selected?'<span class="comparison-selected">선택됨</span>':''}</h3><span class="tag">${esc(x.validation.status==='pass'?'기하 검사 통과':'기하 제약 위반')}</span></div>${candidateThumbnail(spatialModels[x.candidate_id],{detail:true,zoneLabels:'id',comparison:true,inline:true})}<dl>${keys.map(k=>`<div><dt>${esc(names[k])}</dt><dd>${cell(x.metrics[k])}</dd></div>`).join('')}</dl><p class="minor">${esc(entries.length===1?'현재 조건에서 생성된 대안은 1개입니다.':pareto[x.pareto_status]||x.pareto_status)}</p><button type="button" data-select="${esc(x.candidate_id)}" aria-pressed="${x.candidate_id===selected}">${x.candidate_id===selected?'선택한 대안':'이 대안 살펴보기'}</button></article>`).join('')}</div><button type="button" id="comparisonEvidence">검토에서 지표 근거 보기</button>`;
 $('comparisonEvidence').onclick=()=>{showWorkbench('critique');const tab=document.querySelector('[data-pane=critiqueCompare]');showSubpane(tab);tab.focus()};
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
const formatMeters=value=>Number.isFinite(value)?`${trimNumber(value)} m`:'미계산';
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
 block.innerHTML='<details id="sheetDetails" class="sheet-details"><summary><span id="sheetSummary" class="sheet-summary"></span><span class="sheet-disclosure">도면 정보·범례 <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></span></summary><div class="sheet-titleblock">'+
  ['project:프로젝트 ID','revision:Revision','variant:배치 대안','area:면적','status:검토 상태','scale:화면 축척'].map(item=>{
   const [key,label]=item.split(':');
   const id=key==='revision'?' id="sheetRevision"':key==='variant'?' id="sheetVariant"':'';
   return '<div class="sheet-tb-cell" data-title-block="'+key+'"><span class="sheet-tb-label">'+label+'</span><b class="sheet-tb-value"'+id+'>—</b></div>';
  }).join('')+'</div>'+
  '<div class="sheet-legend-wrap"><h4 class="sheet-legend-title">범례</h4><ul class="sheet-legend" id="sheetLegend"></ul>'+
  '<p class="sheet-legend-note">존 색은 이름 기반 자동 분류이며 승인·법규 구분이 아닙니다. 검은 점선: 동선 · 회색 영역: 고정 장애물 · 원 숫자: 전시품 · 채운 녹색/주황 점: 경로망에 반영한 입구/출구 · 빈 점선 원: 미계산 또는 연결 미확인 출입점.</p></div></details>';
 $('preview').after(block);
 const roomy=matchMedia('(min-width:761px) and (max-width:1100px)'),details=$('sheetDetails');
 const adapt=()=>{details.open=roomy.matches;updateScale()};
 adapt();roomy.addEventListener('change',adapt);details.addEventListener('toggle',updateScale);
 return block;
}
function updateScale(){
 const svg=$('preview').querySelector('svg.spatial-drawing'),cell=document.querySelector('[data-title-block=scale]');
 if(!svg||!cell||!assetModel||!cell.getClientRects().length)return;
 const vb=svg.viewBox.baseVal,rect=svg.getBoundingClientRect();
 if(!rect.width||!rect.height||!vb.width||!vb.height)return;
 const unitsPerM=Number(svg.dataset.unitsPerMeter);
 const pxPerUnit=Math.min(rect.width/vb.width,rect.height/vb.height),pxPerM=pxPerUnit*unitsPerM;
 const max=cell.clientWidth-24;
 const meters=[1,.5,.2,.1,.05,.02,.01].find(m=>m<=Number(svg.dataset.scaleMeters)&&m*pxPerM<=max);
 Object.assign(cell.dataset,{viewboxWidth:vb.width.toFixed(2),viewboxHeight:vb.height.toFixed(2),
  pixelWidth:rect.width.toFixed(2),pixelHeight:rect.height.toFixed(2),unitsPerMeter:unitsPerM.toFixed(4),
  pxPerMeter:pxPerM.toFixed(4)});
 cell.querySelector('.sheet-tb-value').innerHTML=(meters?'<span class="scale-mark" style="width:'+meters*pxPerM+'px" aria-hidden="true"></span>'+meters+' m':'화면 맞춤')+
  '<small>화면용 · 인쇄·실측 축척 아님</small>';
}
function syncSheet(){
 const preview=$('preview'),svg=preview.querySelector('svg.spatial-drawing'),block=sheetBlock();
 sheetObservers.forEach(o=>o.disconnect());sheetObservers=[];
 if(!svg||!assetModel||!plan){block.hidden=true;return}
 const model=assetModel;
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
 const projectId=model.project_id||'미지정';
 set('project',esc(projectId),projectId);
 set('variant',esc(selected),selected);
 const sourceHash=String(plan.source_sha256||'');
 set('revision','입력 '+esc(shortRevision(plan.source_revision))+' · 후보 '+esc(shortRevision(model.revision))+
  (sourceHash?'<small>원본 SHA-256 '+esc(sourceHash.slice(0,12))+'…</small>':''),
  '입력 Revision '+plan.source_revision+' / 후보 Revision '+model.revision+(sourceHash?' / SHA-256 '+sourceHash:''));
 const area=polygonArea(model.site.boundary);
 set('area',trimNumber(area)+' m²');
 set('status','미승인 · 개념 검토용');
 const index=plan.candidates.findIndex(c=>c.id===selected);
 $('sheetSummary').innerHTML='<b>'+esc(index>=0?candidateLetter(index)+'안':selected)+' · '+trimNumber(area)+' m²</b><span>입력 '+esc(shortRevision(plan.source_revision))+' · 후보 '+esc(shortRevision(model.revision))+' · 미승인</span>';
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
 const same=comparison.source_revision===plan.source_revision&&comparison.source_sha256===plan.source_sha256;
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
/* ---- Project cover sheet (first screen). Every value comes from the loaded program or the generated plan; nothing is estimated. ---- */
const coverSiteStatus={assumed_not_surveyed:'가정 외곽 · 실측 전',drawing_imported_unverified:'도면 가져옴 · 현장 미검증'};
const coverStageNames={brief:'브리프',concept:'컨셉',spatial:'공간 배치',critique:'검토',deliver:'산출물'};
function coverSkeleton(widths,label,block){
 return '<span class="skeleton" aria-busy="true"><span class="sr-only">'+label+'</span>'+(block?'<span class="skeleton-block" aria-hidden="true"></span>':
  widths.map(w=>'<span class="skeleton-bar" aria-hidden="true" style="width:'+w+'%"></span>').join(''))+'</span>';
}
function coverMarkup(){
 return `<div class="project-cover"><div class="project-filebar" role="group" aria-label="프로젝트 파일"><p id="coverId" class="cover-id"></p><button type="button" id="newProject" aria-haspopup="dialog">새 프로젝트</button><button type="button" id="openProject" aria-haspopup="dialog">불러오기</button><button type="button" id="saveProject" disabled>저장</button><span id="projectSaveState" role="status" aria-live="polite">저장본 확인 중…</span></div><div id="projectSaveError" class="error" role="alert" hidden></div>
  ${staleNotice('projectStale')}
  <div class="project-main-grid"><section class="project-lead"><header class="page-heading project-heading"><div class="cover-name"><h1 id="coverTitle" data-page-title tabindex="-1">프로젝트를 불러오는 중…</h1><p id="coverSubtitle"></p><button type="button" id="coverProposal" data-overview-go="deliver" data-proposal hidden>제안서 출력 <span aria-hidden="true">↗</span></button></div><section id="coverExperience" aria-label="대표 경험" hidden></section></header>
  <section class="cover-next-card" aria-labelledby="coverNextTitle"><h2 id="coverNextTitle">다음 행동</h2><p id="coverNextStep"></p><small id="coverNextWhy"></small><button type="button" class="primary" id="coverNextAction" data-cover-action="next" disabled>불러오는 중…</button></section>
  <section class="project-work"><h2>작업 이어가기</h2><div id="projectWork"></div></section></section>
  <section class="project-sheet"><section class="project-plan" aria-labelledby="coverPlanTitle"><h2 id="coverPlanTitle">현장 평면 · 가정 도면</h2><figure class="cover-plan" id="coverCandidateArt" hidden></figure><div class="cover-plan-canvas" id="coverPlan">${coverSkeleton([],'평면을 불러오는 중…',true)}</div></section><dl class="cover-titleblock" id="coverTitleBlock" aria-label="도면 타이틀 블록"></dl></section></div>
  <details class="cover-flow"><summary id="coverFlowTitle">프로젝트 진행</summary><ol id="coverFlow"><li>${coverSkeleton([85,65,75],'작업 흐름을 불러오는 중…')}</li></ol></details>
  <div class="project-evidence project-context"><section class="workbench-panel"><h2>프로젝트 근거</h2><div id="coverChips" class="cover-chips"></div><p class="cover-goal" id="coverGoal"></p></section><section class="workbench-panel cover-program"><h2>존 프로그램</h2><ul id="coverZones"><li>${coverSkeleton([90,70,80],'존 목록을 불러오는 중…')}</li></ul><p id="coverZoneSum" class="cover-program-sum"></p></section></div>
  <details class="workbench-panel" id="coverInputOutline"><summary>입력 외곽과 근거</summary><figure class="cover-plan"><figcaption id="coverPlanCaption"></figcaption></figure></details>
  <section class="cover-open" aria-labelledby="coverOpenTitle"><h2 id="coverOpenTitle">사람 확인이 남은 항목</h2><ul id="coverOpen"></ul></section>
  <footer class="project-utilities"><button type="button" data-example aria-haspopup="dialog">시연 데이터 불러오기</button><button type="button" data-overview-go="deliver">산출물 보기</button><a href="/">기존 Studio ↗</a></footer></div>`;
}
function coverCandidate(){return plan?(plan.candidates.find(c=>c.id===selected)||plan.candidates[0]||null):null}
async function runNextStep(button){
 const next=coverNextStep();
 if(!plan||pendingAuthoring()||hasBriefDraft(programForDisplay()?.brief))return next.run();
 const stage=workbenchStage,focused=document.activeElement===button;
 await candidateAction(()=>{if(workbenchStage===stage)next.run()});
 if(focused&&workbenchStage===stage&&document.activeElement===document.body)button.focus({preventScroll:true});
}
function coverNextStep(program){
 if(!program){try{program=parseInput()}catch{program=null}}
 if(!program)return {stage:'spatial',label:$('program').value?'입력 JSON 고치기':'시연 데이터 불러오기',step:'공간 프로그램 입력을 확인하세요.',
  why:'유효한 입력이 있어야 배치안을 만들 수 있습니다.',run:()=>$('program').value?openSettings('json'):document.querySelector('.project-utilities [data-example]').click()};
 const brief=program.brief||{},cand=coverCandidate(),context=conceptContext(program,cand),concepts=context.options;
 if(pendingAuthoring())return {stage:'brief',label:'입력 초안 반영',step:'편집 중인 공간 프로그램을 확인해 입력에 반영하세요.',why:'미완성 값은 초안으로 보존됩니다. 명시적으로 반영하기 전에는 기존 계산 입력을 바꾸지 않습니다.',run:()=>focusAuthoringApply()};
 if(hasBriefDraft(brief))return {stage:'brief',label:briefApplyLabel,
  step:'컨셉과 배치에 사용할 브리프 변경사항을 반영하세요.',why:'화면에서 편집한 내용은 아직 계산 입력에 포함되지 않습니다.',run:focusBriefSave};
 if(!brief.goal||!brief.audience)return {stage:'brief',label:'브리프 작성',step:'브랜드 경험 목표와 관람객을 적으세요.',
  why:'목표와 관람객이 있어야 규칙 기반 컨셉 초안이 만들어집니다.',
  run:()=>showWorkbench('brief',true)};
 if(!cand&&(program.zones||[]).length<2)return {stage:'brief',label:'존 구성하기',step:'전시 경험을 담을 존과 관람 대상을 작성하세요.',why:'현장 외곽을 계산하기 전에도 존과 레퍼런스로 컨셉을 구성할 수 있습니다.',run:()=>openProgramEditor('zones')};
 if(!cand&&!concepts.length)return {stage:'concept',label:'컨셉 작성',step:'브리프와 존을 바탕으로 컨셉 초안을 구성하세요.',why:'내러티브·대표 경험·관람 순서를 먼저 정합니다. 공간 기하와 이동 거리는 아직 평가하지 않습니다.',run:()=>showWorkbench('concept',true)};
 if(concepts.length&&!context.selectedId)return {stage:'concept',label:'컨셉 고르기',step:concepts.length+'개 컨셉 초안 중 하나를 고르세요.',
  why:context.spatial?'선택한 컨셉의 관람 순서로 이동 거리와 기획 근거 검토를 다시 계산합니다.':'컨셉을 편집하고 선택한 뒤 공간 조건을 작성합니다. 규칙 기반 초안이며 공간 기하는 아직 평가하지 않습니다.',run:()=>showWorkbench('concept',true)};
 if(!cand&&(!program.site?.boundary?.length||!program.site?.entrances?.length||!program.site?.exits?.length))return {stage:'spatial',label:'현장 조건 작성',step:'현장 외곽과 출입점을 입력하세요.',why:'확정 도면과 기획 가정을 구분해 기록합니다. 모르는 높이는 비워 두세요.',run:()=>openProgramEditor('site')};
 if(!cand&&program.input_provenance?.unknown_min_area_zone_ids?.length)return {stage:'spatial',label:'최소 면적 확인',step:'복원된 도면의 존별 최소 가용 면적을 확인하세요.',why:'복원 도면에는 원래 최소 면적이 없어 0㎡로 확정할 수 없습니다.',run:()=>openProgramEditor('zones')};
 if(!plan||!cand)return {stage:'spatial',label:'배치안 생성',step:'선택한 컨셉과 공간 조건으로 배치 대안을 계산하세요.',
  why:'같은 입력 Revision에서 존 다각형·전시품 위치·동선을 '+esc($('optionCount')?.value||3)+'안 생성합니다. 생성만으로 프로젝트 원본은 바뀌지 않습니다.',
  run:()=>generate()};
 if(concepts.length&&!(cand.expert_reviews||[]).some(r=>r.concept_id===cand.selected_concept_id&&r.source_revision===assetModel?.revision))return {stage:'critique',label:'BX 평가 기록',step:'선택한 컨셉을 사람이 평가하세요.',
  why:'기하 검증 통과는 브랜드 경험 품질을 뜻하지 않습니다. 네 축 점수와 판단 근거를 남겨야 산출물에 검토 이력이 표시됩니다.',
  run:()=>{showWorkbench('critique');const tab=document.querySelector('[data-pane=critiquePeople]');showSubpane(tab);tab.focus()}};
 return {stage:'deliver',label:'산출물 확인',step:esc(cand.id)+' 후보의 HTML 기획서와 발표자료를 확인하세요.',
  why:'산출물은 입력 Revision '+esc(shortRevision(plan.source_revision))+' 기준 미승인 후보입니다. 프로젝트 반영은 별도의 명시 동작입니다.',
  run:()=>showWorkbench('deliver',true)};
}
function coverPlanSvg(site){
 const b=(site?.boundary||[]).map(p=>[Number(p[0]),Number(p[1])]);
 if(b.length<3||b.some(p=>!Number.isFinite(p[0])||!Number.isFinite(p[1])))
  return '<p class="cover-plan-empty">현장 외곽(site.boundary)이 없어 평면을 그릴 수 없습니다.</p>';
 const xs=b.map(p=>p[0]),ys=b.map(p=>p[1]),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
 // 1 m = 100 user units: sub-1 font sizes render with broken glyph hinting in Chromium.
 const k=100,w=Math.max(.01,x1-x0)*k,h=Math.max(.01,y1-y0)*k,s=Math.max(w,h),fs=s*(innerWidth<=680?.075:.048),pad=Math.max(s*.16,fs*2.9),f=n=>Number(n).toFixed(3);
 const X=x=>f((x-x0)*k),Y=y=>f((y1-y)*k),pts=a=>a.map(p=>X(Number(p[0]))+','+Y(Number(p[1]))).join(' ');
 const step=Math.max(s>60*k?5:s>24*k?2:1,Math.ceil(s/k/100));let grid='';
 for(let n=0,g=Math.ceil(x0/step)*step;n<120&&g<=x1;n++,g+=step)grid+='<line x1="'+X(g)+'" y1="0" x2="'+X(g)+'" y2="'+f(h)+'"/>';
 for(let n=0,g=Math.ceil(y0/step)*step;n<120&&g<=y1;n++,g+=step)grid+='<line x1="0" y1="'+Y(g)+'" x2="'+f(w)+'" y2="'+Y(g)+'"/>';
 const obstacles=(site.obstacles||[]).filter(o=>Array.isArray(o.polygon)&&o.polygon.length>2)
  .map(o=>'<polygon class="cover-obstacle" points="'+pts(o.polygon)+'"><title>'+esc(o.id||'장애물')+'</title></polygon>').join('');
 const marker=(list,cls,text)=>(list||[]).filter(e=>Array.isArray(e.point)).map(e=>{
  const cx=X(Number(e.point[0])),cy=Y(Number(e.point[1])),right=Number(cx)>w/2;
  // Labels sit inside the outline, away from the wall line they mark.
  return '<g class="'+cls+'"><title>'+esc(e.id||text)+'</title><circle cx="'+cx+'" cy="'+cy+'" r="'+f(fs*.55)+'"/>'+
   '<text x="'+f(Number(cx)+(right?-fs*.9:fs*.9))+'" y="'+f(Number(cy)+fs*.3)+'" font-size="'+f(fs*.8)+'" text-anchor="'+(right?'end':'start')+'">'+text+'</text></g>'}).join('');
 const tick=fs*.4,dy=h+pad*.45,dx=-pad*.45,tx=dx-fs*.7;
 const dims='<g class="cover-dim">'+
  '<line x1="0" y1="'+f(dy)+'" x2="'+f(w)+'" y2="'+f(dy)+'"/><line x1="0" y1="'+f(dy-tick)+'" x2="0" y2="'+f(dy+tick)+'"/><line x1="'+f(w)+'" y1="'+f(dy-tick)+'" x2="'+f(w)+'" y2="'+f(dy+tick)+'"/>'+
  '<text x="'+f(w/2)+'" y="'+f(dy+fs*1.4)+'" font-size="'+f(fs)+'" text-anchor="middle">'+trimNumber(w/k)+' m</text>'+
  '<line x1="'+f(dx)+'" y1="0" x2="'+f(dx)+'" y2="'+f(h)+'"/><line x1="'+f(dx-tick)+'" y1="0" x2="'+f(dx+tick)+'" y2="0"/><line x1="'+f(dx-tick)+'" y1="'+f(h)+'" x2="'+f(dx+tick)+'" y2="'+f(h)+'"/>'+
  '<text x="'+f(tx)+'" y="'+f(h/2)+'" font-size="'+f(fs)+'" text-anchor="middle" transform="rotate(-90 '+f(tx)+' '+f(h/2)+')">'+trimNumber(h/k)+' m</text></g>';
 return '<svg viewBox="'+f(-pad)+' '+f(-pad*.5)+' '+f(w+pad*1.5)+' '+f(h+pad*1.5)+'" preserveAspectRatio="xMidYMid meet" '+
  'role="img" aria-label="입력된 현장 외곽 평면 · 가로 '+trimNumber(w/k)+'m, 세로 '+trimNumber(h/k)+'m · 장애물 '+(site.obstacles||[]).length+'개 · 입구 '+(site.entrances||[]).length+'개 · 출구 '+(site.exits||[]).length+'개">'+
  '<defs><clipPath id="coverClip"><polygon points="'+pts(b)+'"/></clipPath></defs>'+
  '<polygon class="cover-site" points="'+pts(b)+'"/><g class="cover-grid" clip-path="url(#coverClip)">'+grid+'</g>'+
  '<polygon class="cover-site-edge" points="'+pts(b)+'"/>'+obstacles+marker(site.entrances,'cover-in','IN')+marker(site.exits,'cover-out','OUT')+dims+'</svg>';
}
function renderCover(program){
 if(!$('coverTitle'))return;
 if(!String($('program')?.value||'').trim())return; // first example still loading: keep the skeleton
 const site=program.site||{},brief=program.brief||{},zones=program.zones||[],assets=program.assets||[],refs=program.references||[];
 const cand=coverCandidate(),next=coverNextStep(Object.keys(program).length?program:null);
 const boundary=Array.isArray(site.boundary)?site.boundary.map(p=>[Number(p[0]),Number(p[1])]):[];
 const area=boundary.length>2?polygonArea(boundary):NaN;
 const xs=boundary.map(p=>p[0]),ys=boundary.map(p=>p[1]);
 const size=boundary.length>2?trimNumber(Math.max(...xs)-Math.min(...xs))+' × '+trimNumber(Math.max(...ys)-Math.min(...ys))+' m':'—';
 const projectId=String(program.project_id||'프로젝트 ID 미지정');
 $('coverTitle').textContent=String(brief.title||activeProject?.title||brief.brand||projectId);
 $('coverTitle').title=$('coverTitle').textContent;
 $('coverId').textContent=(brief.brand?[projectId,program.case_id]:[program.case_id||'케이스 ID 미지정']).filter(Boolean).join(' · ');
 const siteLabel=coverSiteStatus[site.status]||(site.status?String(site.status):'현장 상태 미기재');
 $('coverSubtitle').textContent=[brief.brand,Number.isFinite(area)?trimNumber(area)+'㎡':null,siteLabel].filter(Boolean).join(' · ');
 $('coverChips').innerHTML='<span class="cover-chip cover-chip--draft">미승인 기획안</span><span class="cover-chip">'+esc(siteLabel)+'</span>';
 $('coverGoal').innerHTML='<span class="cover-goal-label">경험 목표</span>'+(brief.goal?'<span class="cover-goal-text">'+esc(brief.goal)+'</span>'+
  (brief.audience?'<span class="cover-goal-aud">관람객 · '+esc(brief.audience)+'</span>':''):
  '<span class="cover-goal-empty">아직 브리프가 없습니다. 목표와 관람객을 적으면 컨셉 초안을 비교할 수 있습니다.</span>');
 $('coverPlan').innerHTML=coverPlanSvg(site);
 $('coverPlanCaption').textContent='입력 외곽 평면 · 화면 맞춤, 축척 없음 · '+(site.evidence?'근거: '+site.evidence:'근거 미기재');
 const art=$('coverCandidateArt'),outline=$('coverInputOutline'),hasCandidateArt=Boolean(cand&&assetModel);
 const conceptState=conceptContext(program,cand),concepts=conceptState.options,picked=concepts.find(c=>c.id===conceptState.selectedId);
 $('coverProposal').hidden=!(hasCandidateArt&&outputSnapshot);
 const model=hasCandidateArt?assetModel:null, review=model?.experience_review;
 const route=review?.status==='computed_proxy'?review:null;
 const byId=new Map((model?.zones||zones).map(z=>[z.id,z]));
 const stops=(picked?.sequence||route?.sequence||model?.visitor_sequence||[]).map(id=>byId.get(id)).filter(Boolean);
 const hero=byId.get(picked?.hero_zone_id),feature=$('coverExperience');
 feature.hidden=!hero;
 feature.innerHTML=hero?`<div><small>대표 경험 · ${esc(hero.id)}</small><h2>${esc(hero.name||hero.id)}</h2><p>${esc(hero.message||'')}</p></div>`:'';
 const journey=stops.length?`<section class="visit-ledger" aria-label="관람 동선"><div class="visit-heading"><h3>관람 동선</h3><small>${route?esc(trimNumber(route.itinerary_length_m))+' m · 계산값':'기획 순서'}</small></div><ol>${stops.map((z,i)=>`<li${hero?.id===z.id?' class="main-stop"':''}><span>${String(i+1).padStart(2,'0')}</span><div><strong>${esc(z.name||z.id)}</strong><small>${esc(z.id)}${hero?.id===z.id?' · 대표 경험':''}</small></div></li>`).join('')}</ol></section>`:'';
 const canvas=$('coverPlan'),parent=hasCandidateArt?outline.querySelector('.cover-plan'):art.parentElement;
 if(canvas.parentElement!==parent)parent.prepend(canvas);
 // Do not close an outline the reader chose to expand unless the candidate state changes.
 if(art.hidden===hasCandidateArt)outline.open=!hasCandidateArt;
 art.hidden=!hasCandidateArt;
 $('coverPlanTitle').textContent=hasCandidateArt?'배치안 '+candidateLetter(plan.candidates.indexOf(cand))+' · '+(cand.label||'후보'):'현장 평면 · 가정 도면';
 art.innerHTML=hasCandidateArt?`<div class="cover-hero-layout">${candidateThumbnail(assetModel,{detail:true,zoneLabels:'id',inline:true,heroId:hero?.id,routeIds:route?.route_edge_ids})}${journey||`<div class="cover-plan-meta"><p class="cover-area"><b>${trimNumber(area)}</b><span>㎡</span></p><p class="cover-size">${esc(size)} · ${assetModel.zones.length}개 존</p><ul>${assetModel.zones.map(z=>`<li data-zone-role="${zoneRole(z)}"><i aria-hidden="true"></i><span><small>${esc(z.id)}</small> ${esc(z.name||z.id)}</span><b>${trimNumber(polygonArea(z.polygon))}<small>㎡</small></b></li>`).join('')}</ul><p class="cover-plan-key"><span></span>계산한 동선 · 현장 미검증</p></div>`}</div><figcaption>후보 Rev ${esc(assetModel.revision)} · 축척 없음 · 미승인</figcaption>`:'';
 const target=zones.reduce((sum,z)=>sum+(Number(z.target_area_m2)||0),0);
 $('coverZones').innerHTML=zones.length?zones.map(z=>'<li><span class="cover-zone-id" data-zone-role="'+zoneRole(z)+'">'+esc(z.id)+'</span><span class="cover-zone-name">'+esc(z.name||'')+(z.role?'<small class="zone-access-role">'+esc(zoneAccessLabel(z))+'</small>':'')+'</span>'+
  '<span class="cover-zone-area">'+(Number.isFinite(Number(z.target_area_m2))?trimNumber(z.target_area_m2)+' ㎡':'—')+'</span></li>').join(''):
  '<li class="cover-zone-empty">입력된 존이 없습니다.</li>';
 $('coverZoneSum').textContent='목표 합계 '+trimNumber(target)+' ㎡'+(Number.isFinite(area)?' / 외곽 '+trimNumber(area)+' ㎡':'')+' · 전시품 '+assets.length+'개';
 const cells=[['프로젝트',esc(projectId),'cover-tb-id'],['Revision',plan?'입력 '+esc(shortRevision(plan.source_revision))+(assetModel&&cand?' · 후보 '+esc(assetModel.revision):''):'생성 전',''],
  ['배치 대안',cand&&plan?esc(cand.id)+' · '+candidateLetter(plan.candidates.indexOf(cand))+'안':'생성 전',''],['면적',Number.isFinite(area)?trimNumber(area)+' ㎡':'—',''],
  ['검토 상태','UNAPPROVED · CONCEPT ONLY','cover-tb-status'],['화면 축척','화면용 · 실측 아님','cover-tb-scale']];
 $('coverTitleBlock').innerHTML=cells.map(([k,v,c])=>'<div'+(c?' class="'+c+'"':'')+'><dt>'+k+'</dt><dd>'+v+'</dd></div>').join('');

 const reviews=(cand?.expert_reviews||[]).filter(r=>r.concept_id===cand.selected_concept_id&&r.source_revision===assetModel?.revision).length;
 const reviewedRefs=new Set((cand?.human_source_reviews||[]).filter(r=>r.source_revision===assetModel?.revision).map(r=>r.reference_id));
 const briefDone=!!(brief.goal&&brief.audience);
 const rows=[
  ['brief',briefDone?'done':'todo',briefDone?'목표·관람객 입력 · 레퍼런스 '+refs.length+'건':'목표 또는 관람객 미입력',briefDone?'입력됨':'입력 필요'],
  ['concept',picked?'done':'todo',!concepts.length?'브리프·존으로 초안 작성':picked?esc(picked.title):concepts.length+'안 · 아직 선택 안 함',
   picked?'선택됨':concepts.length?'선택 필요':'작성 전'],
  ['spatial',plan?'done':'todo',plan?esc(plan.valid_count)+'/'+esc(plan.requested_count)+'안 기하 통과 · '+esc(cand?.id||'')+' 보는 중':'배치안 생성 전',plan?plan.candidates.length+'안 생성':'생성 전'],
  ['critique',reviews?'done':'todo','사람 BX 평가 '+reviews+'건 · 출처 검토 '+reviewedRefs.size+'건',reviews?'평가 '+reviews+'건':'평가 대기'],
  ['deliver','todo',plan?'HTML 기획서·발표자료·SVG·JSON · 미승인':'배치안 생성 후 열람',cand?'미승인 출력':'생성 전']
 ];
 $('coverFlow').innerHTML=rows.map(([stage,state,detail,label],i)=>{
  const now=stage===next.stage?'current':state;
  return '<li><button type="button" data-overview-go="'+stage+'" class="cover-flow-row" data-state="'+now+'" title="'+detail+'"'+(now==='current'?' aria-current="step"':'')+'>'+
   '<span class="cover-flow-mark" aria-hidden="true"></span><span class="cover-flow-no">'+String(i+1).padStart(2,'0')+'</span>'+
   '<span class="cover-flow-text"><b>'+coverStageNames[stage]+'</b><small class="sr-only">'+detail+'</small></span>'+
   '<span class="cover-flow-state">'+esc(label)+'</span></button></li>'}).join('');
 // Attention rows: noun + state + action. Explanations live in the title tooltip, not on the sheet.
 const open=[];
 const pendingRefs=refs.filter(r=>!reviewedRefs.has(r.id)).length;
 if(site.status!=='surveyed')open.push(['현장 실측 대조',esc(siteLabel),'warn','go:critique','확인 항목','도면 단위·기둥·출입 위치를 현장에서 확인하기 전입니다.']);
 if(site.cad_review)open.push(['CAD 개구부','기하만 반영','warn','','','문 폭·방화 등급·개폐 방식은 승인되지 않았습니다.']);
 if(refs.length)open.push(['레퍼런스 출처·권리',pendingRefs?pendingRefs+'/'+refs.length+'건 미검토':refs.length+'건 검토 기록','' +(pendingRefs?'warn':'ok'),pendingRefs&&plan?'go:critique':'','출처 검토',
  '검토 기록은 법적 허가 증명이 아닙니다.']);
 open.push(['BX 기획자 평가',reviews?reviews+'건':'0건',reviews?'ok':'warn',plan&&!reviews?'go:critique':'','평가 기록','점수 평균이나 자동 순위는 만들지 않습니다.']);
 open.push(['피난·접근성·소방·하중','판정 안 함','muted','','','이 프로그램은 판정하지 않습니다. 전문가 검토가 필요합니다.']);
 $('coverOpen').innerHTML=open.map(([t,state,tone,act,label,why])=>'<li title="'+esc(why)+'"><b>'+t+'</b>'+
  '<span class="cover-open-state" data-tone="'+tone+'">'+state+'</span>'+
  (act?'<button type="button" '+(act.startsWith('go:')?'data-overview-go="'+act.slice(3)+'"':'data-cover-action="'+act+'"')+'>'+label+'</button>':'<span aria-hidden="true"></span>')+
  '<span class="sr-only">'+esc(why)+'</span></li>').join('');
  const conceptPreview=concepts.length?`<span class="work-concepts">${concepts.map((c,i)=>`<span data-number="${String(i+1).padStart(2,'0')}">${esc(c.title)}</span>`).join("")}</span>`:`<span class="work-brief-preview"><span><small>경험 목표</small><b>${brief.goal?"입력됨":"미입력"}</b></span><span><small>관람객</small><b>${brief.audience?"입력됨":"미입력"}</b></span><span><small>공간 프로그램</small><b>${zones.length}개 존</b></span></span>`;
 const reviewPreview=`<span class="work-review">${open.slice(0,4).map(([title,,tone])=>`<span data-tone="${tone}">${esc(title)}</span>`).join('')}</span>`;
 $('projectWork').innerHTML=[['concept','컨셉 보드',picked?esc(picked.title):concepts.length?concepts.length+'개 규칙 기반 초안':'브리프·존으로 작성',conceptPreview],['spatial','공간 배치',plan?plan.valid_count+'안 · '+esc(cand.id):'생성 전',hasCandidateArt?`<img src="${esc(candidateThumbnail(assetModel))}" alt="" width="320" height="190">`:`<span class="work-outline">${coverPlanSvg(site).replaceAll("coverClip","coverThumbClip")}</span>`],['critique','검토 체크리스트',open.length+'개 확인 항목 · '+reviews+'건 평가 · '+reviewedRefs.size+'건 출처',reviewPreview]].map(([stage,label,state,visual])=>`<button type="button" data-overview-go="${stage}"><span class="work-visual" aria-hidden="true">${visual}</span><b>${label}</b><small>${state}</small></button>`).join('');
}
window.exhibitNextStep=()=>coverNextStep();

function rememberWorkspaceResponse(out){
 if(out?.workspace_token)workspaceToken=out.workspace_token;
 const version=out?.workspace_version??out?.version;
 if(Number.isInteger(version))workspaceVersion=version;
}
function registerWorkspaceConflict(){
 projectConflict=true;projectSaveError='다른 창에서 프로젝트 또는 후보가 변경되었습니다. 프로젝트 화면에서 입력을 백업하거나 서버 저장본을 다시 열어 주세요.';
 message(projectSaveError,true);updateActions();
}
function resetProjectReviewForms(){
 for(const panel of ['sourceReviewPanel','expertReviewPanel']){
  for(const field of $(panel).querySelectorAll('input,textarea,select')){
   if(field.tagName==='SELECT')field.selectedIndex=Math.max(0,[...field.options].findIndex(option=>option.defaultSelected));
   else if(field.type==='checkbox'||field.type==='radio')field.checked=field.defaultChecked;
   else field.value=field.defaultValue;
   field.removeAttribute('aria-invalid');field.classList.remove('is-shaking');
  }
 }
 for(const id of ['sourceFormError','bxFormError','briefFormError']){$(id).hidden=true;$(id).textContent=''}
 for(const id of Object.values(briefFields)){$(id).removeAttribute('aria-invalid');$(id).classList.remove('is-shaking')}
}
function workspaceDraft(){
 return {program_text:$('program').value,brief:briefFormValues(),stage:workbenchStage,
  option_count:Number($('optionCount').value),resolution:Number($('resolution').value),
  authoring:typeof getAuthoringDraft==='function'?getAuthoringDraft():null};
}
function updateProjectSaveState(){
 const label=$('projectSaveState');if(!label)return;
 const waiting=projectBusy||sampleLoading||loading||candidateBusy||cadPending||conceptPreviewBusy||authoringBusy();
 label.textContent=projectBusy?'프로젝트를 여는 중…':!workspaceReady?'저장본 확인 중…':projectConflict?'다른 창의 변경 확인 필요':projectSaveError?'저장하지 못함':projectSavePromise?'저장 중…':projectDirty?'변경 사항 저장 대기':'저장됨';
 label.dataset.state=projectConflict||projectSaveError?'error':projectDirty?'pending':'saved';
 $('saveProject').disabled=!workspaceReady||waiting||!!projectSavePromise||projectConflict;
 $('saveProject').textContent=projectSaveError?'다시 저장':'저장';
 $('newProject').disabled=$('openProject').disabled=waiting||!workspaceReady;
 const error=$('projectSaveError');
 error.hidden=!projectSaveError;
 if(projectSaveError){
  error.replaceChildren(document.createTextNode(projectSaveError+' 입력 내용은 현재 화면에 남아 있습니다. '));
  if(projectConflict){
   const backup=document.createElement('button');backup.type='button';backup.textContent='입력 백업 받기';backup.onclick=downloadWorkspaceDraft;
   const reopen=document.createElement('button');reopen.type='button';reopen.textContent='서버 저장본 다시 열기';reopen.onclick=reloadSavedWorkspace;
   error.append(backup,reopen);
  }
  else if(!workspaceReady){const retry=document.createElement('button');retry.type='button';retry.textContent='저장본 다시 불러오기';retry.onclick=initializeProjectWorkspace;error.append(retry)}
 }
}
function markWorkspaceDraft(){
 if(!workspaceReady||projectHydrating)return;
 projectDirty=true;projectEditSerial++;clearTimeout(projectSaveTimer);
 if(!projectConflict)projectSaveTimer=setTimeout(()=>flushWorkspaceSave(),700);
 updateProjectSaveState();
}
async function flushWorkspaceSave(force=false){
 clearTimeout(projectSaveTimer);
 if(!workspaceReady||projectHydrating)return false;
 if(projectConflict)return false;
 if(projectSavePromise){await projectSavePromise;return projectDirty?flushWorkspaceSave(force):!projectSaveError}
 if(!projectDirty&&!force)return true;
 if(loading||candidateBusy||cadPending||sampleLoading||projectBusy||conceptPreviewBusy){projectSaveTimer=setTimeout(()=>flushWorkspaceSave(),700);return false}
 const serial=projectEditSerial,draft=workspaceDraft();
 let program=lastPersistedProgram;
 try{program=parseInput()}catch{/* The raw, incomplete JSON is saved separately from the last valid input. */}
 projectSaveError='';
 projectSavePromise=(async()=>{
  try{
   const out=await post('/api/general/workspace/save',{program,draft,...(selected?{selected}:{}),expected_version:workspaceVersion});
   activeProject=out.project;lastPersistedProgram=program;
   if(serial===projectEditSerial)projectDirty=false;
   return true;
  }catch(err){
   projectConflict=err.status===409;
   projectSaveError=projectConflict?'다른 창에서 프로젝트가 변경되었습니다.':err.message;
   message('프로젝트를 저장하지 못했습니다. '+projectSaveError+' 프로젝트 화면에서 입력 백업과 복구를 진행하세요.',true);
   return false;
  }
 })();
 updateProjectSaveState();
 const ok=await projectSavePromise;projectSavePromise=null;
 if(projectConflict)projectSaveError='다른 창에서 프로젝트가 변경되었습니다. 입력을 백업하거나 서버 저장본을 다시 열어 주세요.';
 updateProjectSaveState();
 if(ok&&projectDirty)return flushWorkspaceSave();
 return ok;
}
async function hydrateProjectWorkspace(out){
 if(!out?.project||!out.program)throw Error('저장된 프로젝트 응답이 올바르지 않습니다.');
 const changedProject=activeProject?.id!==out.project.id;
 projectHydrating=true;workspaceReady=false;clearTimeout(projectSaveTimer);
 try{
  invalidatePlans();stalePlan=null;previewKey='';drawingSheetKey='';
  activeProject=out.project;workspaceToken=out.workspace_token;rememberWorkspaceResponse(out);
  if(changedProject)resetProjectReviewForms();
  sourceRev=out.source_revision;lastPersistedProgram=out.program;
  const draft=out.draft||{};
  $('program').value=draft.program_text??JSON.stringify(out.program,null,2);
  if(typeof restoreAuthoringDraft==='function')restoreAuthoringDraft(draft.authoring??null);
  conceptPreviewError='';
  $('program').removeAttribute('aria-invalid');pendingCad=null;$('cadReview').classList.add('hide');
  refreshWorkbench(true);
  for(const [key,id] of Object.entries(briefFields))if(typeof draft.brief?.[key]==='string')$(id).value=draft.brief[key];
  $('optionCount').value=String(draft.option_count??3);
  $('resolution').value=String(draft.resolution??0.5);
  let matching=false;
  try{matching=JSON.stringify(parseInput())===JSON.stringify(out.program)}catch{}
  if(out.plan&&matching){
   const bundle=await readSpatialSnapshot(out.plan,out.plan.snapshots,true);
   plan=out.plan;selected=plan.candidates.some(c=>c.id===out.selected)?out.selected:plan.candidates[0]?.id;
   comparison=bundle.comparison;spatialModels=bundle.models;
   for(const id of out.undo_available||[])undoCandidates.set(id,out.undo_counts?.[id]||1);
   $('alternatives').textContent=`${plan.valid_count}/${plan.requested_count}`;render();
  }
  briefSavedInput=null;projectDirty=false;projectConflict=false;projectSaveError='';workspaceReady=true;
  message('');
  showWorkbench(views[draft.stage]?draft.stage:'dashboard');
  $('projectName').textContent=out.program.brief?.title||activeProject.title;
  if(!out.program.brief?.title&&!out.program.brief?.brand)$('coverTitle').textContent=activeProject.title;
  if(out.restoration_notice)message(out.restoration_notice);
 }catch(err){projectSaveError='프로젝트를 온전히 복원하지 못했습니다. '+err.message;throw err}
 finally{projectHydrating=false;updateActions()}
}
async function initializeProjectWorkspace(){
 projectBusy=sampleLoading=true;updateActions();
 try{
  // All measured plans originate from the hydrated workspace. On a font error use the normal fallback stack.
  const [workspace]=await Promise.all([call('/api/general/workspace'),document.fonts.load('700 16px ExhibitPretendard','입구').catch(()=>[])]);
  await hydrateProjectWorkspace(workspace);
 }
 catch(err){
  projectSaveError='저장본을 열지 못했습니다. '+err.message;
  $('coverTitle').textContent='프로젝트를 열지 못했습니다.';
  $('coverPlan').replaceChildren(document.createTextNode('저장본을 확인한 뒤 작업을 시작할 수 있습니다. '));
  const retry=document.createElement('button');retry.type='button';retry.textContent='다시 불러오기';retry.onclick=initializeProjectWorkspace;$('coverPlan').append(retry);
 }finally{projectBusy=sampleLoading=false;updateActions()}
}
function downloadWorkspaceDraft(){
 const blob=new Blob([JSON.stringify({project:activeProject,draft:workspaceDraft()},null,2)],{type:'application/json'});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='exhibit-project-draft.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
async function reloadSavedWorkspace(){
 if(projectDirty&&!confirm('현재 화면의 미저장 입력을 서버 저장본으로 바꾸시겠습니까? 필요하면 먼저 입력 백업을 받아 주세요.'))return;
 workspaceToken='';await initializeProjectWorkspace();
}
async function showProjectDialog(mode){
 const dialog=$('projectDialog');dialog.returnFocus=document.activeElement;
 $('projectDialogError').hidden=true;$('projectCreate').hidden=mode!=='new';$('projectRecent').hidden=mode==='new';
 $('projectDialogTitle').textContent=mode==='new'?'새 프로젝트':'프로젝트 불러오기';
 if(!dialog.open)dialog.showModal();
 if(mode==='new'){$('newProjectTitle').value='';$('newProjectTitle').focus();return}
 const list=$('projectList');list.innerHTML=coverSkeleton([80,55,70],'저장된 프로젝트를 불러오는 중…');
 try{
  const out=await call('/api/general/projects');list.replaceChildren();
  for(const item of out.projects){
   const button=document.createElement('button');button.type='button';button.className='project-recent-item';
   button.dataset.projectId=item.id;button.setAttribute('aria-current',String(item.id===out.active_id));
   const name=document.createElement('b');name.textContent=item.title;
   const detail=document.createElement('span');const date=new Date(item.saved_at);
   detail.textContent=[item.id===out.active_id?'현재 프로젝트':'',item.has_candidate?'배치안 저장됨':'입력 초안',Number.isNaN(date.valueOf())?'':date.toLocaleString('ko-KR')].filter(Boolean).join(' · ');
   button.append(name,detail);button.onclick=()=>changeProject(item.id);list.append(button);
  }
  if(!out.projects.length)list.textContent='저장된 프로젝트가 없습니다.';
 }catch(err){list.textContent='목록을 불러오지 못했습니다. '+err.message}
}
async function changeProject(id){
 if(projectBusy)return;
 if(!await flushWorkspaceSave()){$('projectDialogError').textContent=projectSaveError||'현재 작업을 저장한 뒤 다시 열어 주세요.';$('projectDialogError').hidden=false;return}
 if(projectBusy||sampleLoading||loading||candidateBusy||cadPending)return;
 projectBusy=sampleLoading=true;updateActions();$('projectDialogError').hidden=true;
 $('projectDialog').querySelectorAll('button').forEach(b=>b.disabled=true);
 try{
  const url=id?'/api/general/projects/'+encodeURIComponent(id)+'/open':'/api/general/projects/new';
  const out=await post(url,{...(id?{}:{title:$('newProjectTitle').value.trim()}),expected_version:workspaceVersion});
  await hydrateProjectWorkspace(out);$('projectDialog').close();
  showWorkbench(id?(views[out.draft?.stage]?out.draft.stage:'dashboard'):'brief',true);
  exhibitToast(id?'저장된 프로젝트를 열었습니다.':'새 프로젝트를 만들었습니다. 브리프부터 입력하세요.');
 }catch(err){$('projectDialogError').textContent=err.message;$('projectDialogError').hidden=false}
 finally{projectBusy=sampleLoading=false;$('projectDialog').querySelectorAll('button').forEach(b=>b.disabled=false);updateActions()}
}
function setupProjectWorkspace(){
 const dialog=document.createElement('dialog');dialog.id='projectDialog';dialog.className='project-dialog';dialog.setAttribute('aria-labelledby','projectDialogTitle');
 dialog.innerHTML=`<header class="detail-head"><h2 id="projectDialogTitle">프로젝트 불러오기</h2><button type="button" data-close-dialog aria-label="프로젝트 창 닫기">닫기</button></header><div id="projectDialogError" class="error" role="alert" hidden></div><form id="projectCreate" hidden><label for="newProjectTitle">프로젝트 이름</label><input class="input" id="newProjectTitle" maxlength="160" autocomplete="off" required placeholder="예: 현대자동차 CES 2027"><p class="minor">브리프와 공간 조건을 직접 입력하는 빈 프로젝트입니다.</p><button type="submit" class="primary">프로젝트 만들기</button></form><section id="projectRecent" aria-label="저장된 프로젝트"><div id="projectList"></div></section>`;
 document.body.append(dialog);dialog.addEventListener('close',()=>dialog.returnFocus?.focus());
 dialog.addEventListener('cancel',event=>{if(projectBusy)event.preventDefault()});
 $('projectCreate').addEventListener('submit',event=>{event.preventDefault();if($('projectCreate').reportValidity())changeProject()});
 $('newProject').onclick=()=>showProjectDialog('new');$('openProject').onclick=()=>showProjectDialog('open');
 $('saveProject').onclick=async()=>{if(await flushWorkspaceSave(true))exhibitToast('프로젝트와 작업 초안을 저장했습니다.')};
 document.addEventListener('input',event=>{if(['program',...Object.values(briefFields)].includes(event.target.id))markWorkspaceDraft()});
 for(const id of ['optionCount','resolution'])$(id).addEventListener('change',markWorkspaceDraft);
 document.addEventListener('keydown',event=>{if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='s'){event.preventDefault();$('saveProject').click()}});
 window.addEventListener('beforeunload',event=>{if(projectDirty||projectSavePromise){event.preventDefault();event.returnValue=''}});
 document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden'&&projectDirty)flushWorkspaceSave()});
}
setupWorkbench();
setupProjectWorkspace();
