/* Structured program drafts. Geometry and workspace ownership remain server-validated. */
(function(){
 'use strict';
 const SECTIONS={site:'현장',zones:'존',assets:'전시품',references:'레퍼런스',concept:'컨셉'};
 const NUMBER=/^[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$/;
 const copy=value=>JSON.parse(JSON.stringify(value));
 const list=value=>Array.isArray(value)?value:[];
 const h=value=>esc(value??'');
 const sectionName=value=>({zone:'zones',asset:'assets',reference:'references',concepts:'concept'}[value]||value);
 let draft=null,owner='',dialog=null,busy=false,preparing=false,serial=0,errors=[],notice='',seedConcepts=null;
 let picked={zones:0,assets:0,references:0,concept:0};
 const projectId=()=>activeProject?.id||'';
 const pathParts=path=>path.split('/').filter(Boolean);
 function get(object,path){return pathParts(path).reduce((value,key)=>value?.[key],object)}
 function put(object,path,value){
  const keys=pathParts(path),last=keys.pop();let target=object;
  for(let i=0;i<keys.length;i++){const key=keys[i];if(target[key]==null)target[key]=/^\d+$/.test(keys[i+1]||last)?[]:{};target=target[key]}
  target[last]=value;
 }
 function drop(object,path){const keys=pathParts(path),last=keys.pop();let target=object;for(const key of keys)target=target?.[key];if(target)delete target[last]}
 function stable(value){
  if(Array.isArray(value))return '['+value.map(stable).join(',')+']';
  if(value&&typeof value==='object')return '{'+Object.keys(value).sort().map(key=>JSON.stringify(key)+':'+stable(value[key])).join(',')+'}';
  return JSON.stringify(value);
 }
 function numeric(value){return typeof value==='number'?Number.isFinite(value):typeof value==='string'&&NUMBER.test(value.trim())&&Number.isFinite(Number(value))}
 function issue(path,message){return {path,message}}
 function numericProgram(source,{strict=false,preview=false}={}){
  const program=copy(source),problems=[];
  function number(path,label,{optional=false,minimum=null,positive=false}={}){
   const value=get(program,path);
   if(value===undefined)return;
   if(optional&&(value==null||value==='')){drop(program,path);return}
   if(!numeric(value)){if(strict)problems.push(issue(path,label+'에 완성된 숫자를 입력하세요.'));return}
   const n=Number(value);put(program,path,n);
   if(strict&&((positive&&n<=0)||(minimum!==null&&n<minimum)))problems.push(issue(path,label+(positive?'는 0보다 커야 합니다.':'는 '+minimum+' 이상이어야 합니다.')));
  }
  list(program.zones).forEach((zone,index)=>{
   number('/zones/'+index+'/target_area_m2','목표 배분 면적',{positive:true});
   if(!preview){number('/zones/'+index+'/min_area_m2','최소 가용 면적',{minimum:0});number('/zones/'+index+'/min_shared_boundary_m','최소 공유 경계',{optional:true,positive:true})}
  });
  if(!preview){
   number('/site/height_m','현장 높이',{optional:true,positive:true});
   number('/route_width_m','동선 폭',{positive:true});
   list(program.site?.boundary).forEach((point,i)=>list(point).forEach((_,j)=>number('/site/boundary/'+i+'/'+j,'외곽 좌표')));
   for(const kind of ['entrances','exits'])list(program.site?.[kind]).forEach((row,i)=>list(row.point).forEach((_,j)=>number('/site/'+kind+'/'+i+'/point/'+j,'출입점 좌표')));
   list(program.assets).forEach((asset,i)=>{
    list(asset.dimensions_m).forEach((_,j)=>number('/assets/'+i+'/dimensions_m/'+j,['가로','깊이','높이'][j],{positive:true}));
    number('/assets/'+i+'/z_m','바닥에서 높이',{optional:true,minimum:0});
    number('/assets/'+i+'/service_clearance_m','서비스 여유 공간',{minimum:0});
   });
  }
  if(problems.length)throw Object.assign(Error(problems[0].message),{issues:problems});
  return program;
 }
 function defaultForm(program){
  const points=list(program.site?.boundary),valid=points.length>=3&&points.every(p=>Array.isArray(p)&&p.length===2&&p.every(numeric));
  if(!valid)return {geometry_mode:'rectangle',rectangle:{x:'',y:'',width:'',depth:''}};
  const xs=points.map(p=>Number(p[0])),ys=points.map(p=>Number(p[1]));
  const x=Math.min(...xs),y=Math.min(...ys),width=Math.max(...xs)-x,depth=Math.max(...ys)-y;
  const rectangular=points.length===4&&points.every(p=>[x,x+width].includes(Number(p[0]))&&[y,y+depth].includes(Number(p[1])));
  return {geometry_mode:rectangular?'rectangle':'polygon',rectangle:{x:String(x),y:String(y),width:String(width),depth:String(depth)}};
 }
 function startDraft(){
  const program=parseInput();draft={base_program_text:$('program').value,program:copy(program),section:'site',min_area_confirmations:{},form_state:defaultForm(program)};
  owner=projectId();picked={zones:0,assets:0,references:0,concept:0};errors=[];notice='';seedConcepts=null;serial++;
 }
 function authoredProgram(){const program=copy(draft.program);if(seedConcepts&&stable(program.concept_drafts)===seedConcepts)delete program.concept_drafts;return program}
 function seedCurrentConcepts(){
  if(draft.program.concept_drafts||typeof conceptContext!=='function'||typeof conceptEditableFields!=='function')return;
  const candidate=coverCandidate();if(!candidate)return;
  try{if(stable(JSON.parse(draft.base_program_text))!==stable(parseInput()))return}catch{return}
  const context=conceptContext(draft.program,candidate);if(!context.options?.length)return;
  const concepts={input_fingerprint:'',options:copy(context.options.map(conceptEditableFields)),selected_id:context.selectedId||null};
  draft.program.concept_drafts=concepts;seedConcepts=stable(concepts);
 }
 function hasAuthoringDraft(){
  if(!draft)return false;
  if(Object.keys(draft.min_area_confirmations||{}).length||draft.form_state?.rectangle_pending||draft.form_state?.polygon_pending)return true;
  try{return stable(numericProgram(authoredProgram()))!==stable(numericProgram(JSON.parse(draft.base_program_text)))}catch{return true}
 }
 function getAuthoringDraft(){return hasAuthoringDraft()?{...copy(draft),program:authoredProgram()}:null}
 function restoreAuthoringDraft(value){
  serial++;errors=[];notice='';seedConcepts=null;picked={zones:0,assets:0,references:0,concept:0};owner=projectId();
  if(value&&typeof value.base_program_text==='string'&&value.program&&typeof value.program==='object'&&!Array.isArray(value.program)){
   draft=copy(value);draft.section=SECTIONS[sectionName(draft.section)]?sectionName(draft.section):'site';
   draft.min_area_confirmations=draft.min_area_confirmations||{};draft.form_state={...defaultForm(draft.program),...(draft.form_state||{})};
  }else draft=null;
  if(dialog?.open)dialog.close();
 }
 function isAuthoringBusy(){return busy}
 function changed(){
  serial++;notice='';errors=[];renderErrors();updateFooter();markWorkspaceDraft();
  if(typeof updateActions==='function')updateActions();
 }
 function ensureDialog(){
  if(dialog)return;
  dialog=document.createElement('dialog');dialog.id='programEditor';dialog.className='authoring-dialog';dialog.setAttribute('aria-labelledby','authoringTitle');
  dialog.innerHTML='<header class="authoring-header"><div><h2 id="authoringTitle">공간 프로그램 편집</h2><p class="authoring-note">입력 초안을 편집합니다. 반영한 조건으로 배치안을 다시 생성할 수 있습니다.</p></div><button type="button" data-authoring-action="close" aria-label="프로그램 편집 창 닫기">닫기</button></header>'+
   '<nav class="authoring-nav" aria-label="프로그램 편집 영역">'+Object.entries(SECTIONS).map(([key,label])=>'<button type="button" data-authoring-section="'+key+'" aria-pressed="false">'+label+'</button>').join('')+'</nav>'+
   '<div class="authoring-body"><div id="authoringError" class="authoring-error error" role="alert" tabindex="-1" hidden></div><div id="authoringNotice" class="authoring-note" role="status" hidden></div><div id="authoringEditor" class="authoring-editor"></div></div>'+
   '<footer class="authoring-footer"><p id="authoringDraftState" class="authoring-note" role="status"></p><div class="authoring-actions"><button type="button" data-authoring-action="discard">초안 버리기</button><button type="button" id="authoringApply" class="primary" data-authoring-action="apply">변경사항 반영</button></div></footer>';
  document.body.append(dialog);
  dialog.addEventListener('cancel',event=>{if(busy||preparing)event.preventDefault()});
  dialog.addEventListener('close',()=>{const target=dialog.returnFocus;if(target?.isConnected&&target.getClientRects().length)target.focus({preventScroll:true})});
  dialog.addEventListener('click',handleClick);
  dialog.addEventListener('input',event=>{if(event.target.tagName!=='SELECT'&&event.target.type!=='checkbox'&&event.target.type!=='file')handleField(event.target)});
  dialog.addEventListener('change',event=>{if(event.target.tagName==='SELECT'||event.target.type==='checkbox')handleField(event.target)});
 }
 function openProgramEditor(section='site',entity='',trigger=document.activeElement){
  if(busy||preparing||!workspaceReady||projectBusy)return;
  try{
   if(!hasAuthoringDraft()&&hasBriefDraft(parseInput().brief)){focusBriefSave();exhibitToast('브리프 변경사항을 먼저 입력에 반영한 뒤 공간 프로그램을 편집하세요.');return}
   if(owner!==projectId()||!draft||(!hasAuthoringDraft()&&stable(JSON.parse(draft.base_program_text))!==stable(parseInput())))startDraft();
   section=sectionName(section);draft.section=SECTIONS[section]?section:'site';
   if(draft.section==='concept')seedCurrentConcepts();
   if(entity){const rows=section==='concept'?list(draft.program.concept_drafts?.options):list(draft.program[section]);const index=rows.findIndex(row=>row.id===entity);if(index>=0)picked[section]=index}
   ensureDialog();dialog.returnFocus=trigger;render();if(!dialog.open)dialog.showModal();
   requestAnimationFrame(()=>{const first=$('authoringEditor').querySelector('input:not([readonly]),textarea,select,button');(first||$('authoringApply')).focus({preventScroll:true})});
  }catch(error){message(error.message,true);exhibitToast('프로그램 입력을 읽을 수 없습니다. 고급 설정에서 원본 입력을 확인하세요.')}
 }
 function focusAuthoringApply(){openProgramEditor(draft?.section||'site');requestAnimationFrame(()=>$('authoringApply')?.focus())}
 function field(path,label,value,{kind='text',options=[],note='',wide=false,readonly=false,optional=false,max=null}={}){
  const id='authoring-'+path.replace(/[^a-zA-Z0-9_-]/g,'-'),attrs=' id="'+id+'" data-authoring-path="'+h(path)+'" class="input'+(readonly?' authoring-id':'')+'"'+(readonly?' readonly':'')+(max?' maxlength="'+max+'"':'');
  let control;
  if(kind==='select')control='<select'+attrs+'>'+options.map(([key,text])=>'<option value="'+h(key)+'"'+(String(key)===String(value??'')?' selected':'')+'>'+h(text)+'</option>').join('')+'</select>';
  else if(kind==='textarea')control='<textarea'+attrs+' rows="3">'+h(value)+'</textarea>';
  else control='<input'+attrs+' type="text"'+(kind==='number'?' inputmode="decimal" spellcheck="false"':'')+' value="'+h(value)+'" autocomplete="off">';
  return '<div class="authoring-field'+(wide?' authoring-field--wide':'')+'"><label for="'+id+'">'+h(label)+(optional?' <span class="minor">선택</span>':'')+'</label>'+control+(note?'<small class="authoring-note">'+h(note)+'</small>':'')+'</div>';
 }
 const button=(label,action,extra='',primary=false)=>'<button type="button"'+(primary?' class="primary"':'')+' data-authoring-action="'+action+'" '+extra+'>'+h(label)+'</button>';
 function fieldset(title,body){return '<fieldset class="authoring-card"><legend>'+h(title)+'</legend>'+body+'</fieldset>'}
 function portalId(marker,kind,index){return marker.id||kind.toUpperCase()+'-'+(index+1)}
 function preservePortalIds(){for(const kind of ['entrances','exits'])list(draft.program.site?.[kind]).forEach((row,i)=>{if(row.id===undefined)row.id=portalId(row,kind,i)})}
 function zoneName(id){const zone=list(draft.program.zones).find(row=>row.id===id);return zone?(zone.name||id)+' · '+id:id+' · 연결된 존 없음'}
 function role(zone){return zone.role||(zone.code==='ZN-BOH'?'operational':'public')}
 function evidenceLabel(value){return ({user_supplied_unverified:'사용자 제공 · 미검증',input_not_professionally_verified:'입력 조건 · 전문 검증 전',assumed_not_surveyed:'가정 · 현장 실측 전',drawing_imported_unverified:'도면 가져옴 · 현장 미검증',surveyed_unapproved:'실측 자료 · 승인 전',surveyed_approved:'기존 자료의 실측 승인 표시 · 이번 편집 승인 아님',concept_unapproved:'개념 가정 · 미승인',unverified:'미검증',assumed:'가정값'})[value]||'제공된 근거 · 검증 상태 확인 필요'}
 function visitorScope(){return Array.isArray(draft.program.visitor_sequence)?draft.program.visitor_sequence.slice():list(draft.program.zones).filter(z=>role(z)==='public'&&z.code!=='ZN-COR').map(z=>z.id)}
 function choices(rows,selected,{empty='선택하세요',label=row=>row.name||row.title||row.id}={}){
  const options=[['',empty],...rows.map(row=>[row.id,label(row)+' · '+row.id])];
  if(selected&&!rows.some(row=>row.id===selected))options.push([selected,selected+' · 연결 없음']);return options;
 }
 function siteEditor(){
  const site=draft.program.site||{},form=draft.form_state,rect=form.rectangle||{},boundary=list(site.boundary),mode=form.geometry_mode;
  const geometryControls='<div class="authoring-inline" role="group" aria-label="외곽 입력 방식">'+button('직사각형','geometry-mode','data-mode="rectangle" aria-pressed="'+(mode==='rectangle')+'"')+button('다각형 좌표','geometry-mode','data-mode="polygon" aria-pressed="'+(mode==='polygon')+'"')+'</div>';
  const rectangle='<div class="authoring-grid">'+['x','y','width','depth'].map((key,index)=>field('/@rectangle/'+key,['원점 X (m)','원점 Y (m)','가로 (m)','깊이 (m)'][index],rect[key],{kind:'number'})).join('')+'</div>'+button('직사각형 외곽을 초안에 적용','rectangle')+'<p class="authoring-note">출입점과 기존 장애물 좌표는 유지됩니다. 변경한 외곽 안에 있는지 반영 단계에서 검사합니다.</p>';
  const points=boundary.map((point,i)=>'<div class="authoring-inline">'+field('/site/boundary/'+i+'/0',(i+1)+'번 점 X (m)',point?.[0],{kind:'number'})+field('/site/boundary/'+i+'/1','Y (m)',point?.[1],{kind:'number'})+button('점 삭제','remove-point','data-index="'+i+'" aria-label="'+(i+1)+'번 외곽 점 삭제"')+'</div>').join('');
  const polygon='<p class="authoring-note">점은 외곽을 따라 순서대로 입력합니다. 구멍 없는 단일 외곽이며 마지막 점에서 첫 점으로 연결됩니다.</p>'+points+button('외곽 점 추가','add-point')+
   '<details><summary>좌표 텍스트 붙여넣기</summary>'+field('/@polygon_text','한 줄에 X, Y (m)',form.polygon_text||'',{kind:'textarea',wide:true,note:'각 행에 두 좌표를 쉼표나 공백으로 구분합니다. 원본 CAD 파일은 기존 현장 도면 가져오기에서 검토합니다.'})+button('붙여넣은 좌표를 초안에 적용','polygon')+'</details>';
  let preview='';try{const normalized=numericProgram({...draft.program,zones:[],assets:[]},{strict:true});if(boundary.length>=3)preview='<div class="authoring-outline">'+coverPlanSvg(normalized.site).replaceAll('coverClip','authoringClip')+'</div>'}catch{}
  const route=draft.program.route_selection||{},entrances=list(site.entrances),exits=list(site.exits);
  const portals=['entrances','exits'].map(kind=>fieldset(kind==='entrances'?'입구 좌표':'출구 좌표',list(site[kind]).map((marker,index)=>'<div class="authoring-card"><div class="authoring-inline"><b class="authoring-id">'+h(portalId(marker,kind,index))+'</b>'+button('출입점 삭제','remove-portal','data-kind="'+kind+'" data-index="'+index+'"')+'</div><div class="authoring-grid">'+field('/site/'+kind+'/'+index+'/name','출입점 이름',marker.name,{max:160,optional:true,wide:true})+field('/site/'+kind+'/'+index+'/point/0','X (m)',marker.point?.[0],{kind:'number'})+field('/site/'+kind+'/'+index+'/point/1','Y (m)',marker.point?.[1],{kind:'number'})+'</div><p class="authoring-note">'+h(evidenceLabel(marker.status))+'</p></div>').join('')+button(kind==='entrances'?'입구 추가':'출구 추가','add-portal','data-kind="'+kind+'"'))).join('');
  const pairFields='<div class="authoring-grid">'+field('/route_selection/entrance_id','계산할 출발 입구',route.entrance_id||portalId(entrances[0]||{},'entrances',0),{kind:'select',options:entrances.map((row,i)=>[portalId(row,'entrances',i),(row.name?row.name+' · ':'')+portalId(row,'entrances',i)])})+field('/route_selection/exit_id','계산할 도착 출구',route.exit_id||portalId(exits[0]||{},'exits',0),{kind:'select',options:exits.map((row,i)=>[portalId(row,'exits',i),(row.name?row.name+' · ':'')+portalId(row,'exits',i)])})+field('/route_width_m','동선 폭 (m)',draft.program.route_width_m,{kind:'number',note:'입력한 한 쌍만 동선망에 연결합니다. 나머지 출입점은 미계산 상태로 유지됩니다.'})+'</div>';
  return '<div class="authoring-detail">'+fieldset('현장 외곽 · m',geometryControls+(mode==='rectangle'?rectangle:polygon)+preview)+fieldset('현장 높이와 근거','<div class="authoring-grid">'+field('/site/height_m','현장 높이 (m)',site.height_m,{kind:'number',optional:true,note:'미확인이면 비워 둡니다. 전시품 높이는 별도로 입력합니다.'})+field('/site/evidence','현장 치수·운영 조건의 근거와 가정',site.evidence,{kind:'textarea',wide:true,optional:true})+'</div><p class="authoring-note">'+h(evidenceLabel(site.status))+' · 근거를 편집해도 검증·승인 상태는 바뀌지 않습니다.</p><p class="authoring-note">기존 장애물 '+list(site.obstacles).length+'개와 도면 메타데이터를 보존합니다.</p>')+portals+fieldset('동선 계산 범위',pairFields)+'</div>';
 }
 function collectionEditor(section,rows,detail){
  const index=Math.min(Math.max(picked[section]||0,0),Math.max(0,rows.length-1));picked[section]=index;
  const labels={zones:'존',assets:'전시품',references:'레퍼런스',concept:'컨셉'};
  const picker=rows.length?'<label class="authoring-mobile-picker">편집할 '+labels[section]+'<select class="input" data-authoring-select="'+section+'">'+rows.map((row,i)=>'<option value="'+i+'"'+(index===i?' selected':'')+'>'+h(row.name||row.title||'이름 입력 전')+' · '+h(row.id)+'</option>').join('')+'</select></label>':'';
  return '<aside class="authoring-list" aria-label="'+labels[section]+' 목록"><div class="authoring-inline"><h3>'+labels[section]+' '+rows.length+'</h3>'+button('추가','add','data-collection="'+section+'"')+'</div>'+picker+rows.map((row,i)=>'<button type="button" data-authoring-pick="'+i+'" aria-current="'+(index===i)+'"><b>'+h(row.name||row.title||'이름 입력 전')+'</b><small class="authoring-id">'+h(row.id)+'</small></button>').join('')+'</aside><div class="authoring-detail">'+(rows.length?detail(rows[index],index):'<p class="authoring-note">'+labels[section]+'을 추가해 입력을 시작하세요.</p>')+'</div>';
 }
 function sequenceEditor(path,sequence,{add=false}={}){
  const selected=list(sequence),scope=list(draft.program.zones).filter(z=>role(z)!=='operational'&&z.code!=='ZN-COR');
  return '<ol class="authoring-sequence">'+selected.map((id,index)=>'<li><span>'+h(zoneName(id))+'</span><div class="authoring-inline">'+button('위','move-sequence','data-path="'+h(path)+'" data-index="'+index+'" data-direction="-1"'+(!index?' disabled':''))+button('아래','move-sequence','data-path="'+h(path)+'" data-index="'+index+'" data-direction="1"'+(index===selected.length-1?' disabled':''))+(add?button('제외','remove-sequence','data-path="'+h(path)+'" data-index="'+index+'"'):'')+'</div></li>').join('')+'</ol>'+(add?field('/@sequence_add','방문 존 추가','',{kind:'select',options:[['','추가할 존 선택'],...scope.filter(z=>!selected.includes(z.id)).map(z=>[z.id,zoneName(z.id)])]}):'');
 }
 function visitorEditor(){
  const explicit=Array.isArray(draft.program.visitor_sequence),sequence=visitorScope();
  return fieldset('관람 방문 범위','<label class="authoring-inline"><input type="checkbox" data-authoring-explicit'+(explicit?' checked':'')+'>방문 존과 순서를 직접 지정</label><p class="authoring-note">'+(explicit?'공개·파트너 존 중 방문할 존을 2개 이상 선택합니다. 운영 존은 관람 순서에 포함할 수 없습니다.':'역할이 공개인 존을 입력 순서대로 사용합니다. 파트너 존은 직접 지정할 때 포함할 수 있습니다.')+'</p>'+(explicit?sequenceEditor('/visitor_sequence',sequence,{add:true}):'<p>'+sequence.map(id=>h(zoneName(id))).join(' → ')+'</p>'));
 }
 function zonesEditor(){
  return collectionEditor('zones',list(draft.program.zones),(zone,index)=>{
   const path='/zones/'+index,unknown=list(draft.program.input_provenance?.unknown_min_area_zone_ids).includes(zone.id),confirmed=Object.hasOwn(draft.min_area_confirmations||{},zone.id);
   const minimum=unknown&&!confirmed?'':zone.min_area_m2;
   const selected=list(zone.adjacent_to),neighbors=list(draft.program.zones).filter(row=>row.id!==zone.id),missing=selected.filter(id=>!neighbors.some(row=>row.id===id));
   return fieldset('존 조건','<div class="authoring-inline"><b class="authoring-id">'+h(zone.id)+'</b>'+button('존 삭제','remove','data-collection="zones" data-index="'+index+'"')+'</div><div class="authoring-grid">'+field(path+'/name','존 이름',zone.name,{max:160})+field(path+'/role','공간 역할',role(zone),{kind:'select',options:[['public','공개 관람'],['partner','파트너·초청'],['operational','운영 공간']]})+field(path+'/message','전달 메시지',zone.message,{kind:'textarea',wide:true})+field(path+'/target_area_m2','목표 배분 면적 (㎡)',zone.target_area_m2,{kind:'number',note:draft.program.input_provenance?.target_area_source==='saved_geometry'?'저장 도면에서 복원한 면적입니다. 원래 요구 면적은 확인되지 않았습니다.':'전체 공간에서 이 존에 배분할 면적 비율의 목표입니다.'})+field(path+'/min_area_m2','최소 가용 면적 (㎡)',minimum,{kind:'number',note:unknown&&!confirmed?'미확인 · 복원된 0은 요구 조건이 아닙니다. 하한이 없음을 확인한 경우에도 0을 직접 입력하세요.':'장애물 면적을 제외하고 확보해야 할 최소 면적입니다.'})+'</div>')+
    fieldset('직접 연결할 존','<div class="authoring-checks">'+[...neighbors.map(row=>[row.id,zoneName(row.id)]),...missing.map(id=>[id,id+' · 연결 없음'])].map(([id,label])=>'<label><input type="checkbox" data-authoring-array="'+path+'/adjacent_to" value="'+h(id)+'"'+(selected.includes(id)?' checked':'')+'>'+h(label)+'</label>').join('')+'</div>'+field(path+'/min_shared_boundary_m','최소 공유 경계 (m)',zone.min_shared_boundary_m,{kind:'number',optional:true})+'<p class="authoring-note">'+(zone.code==='ZN-COR'?'기존 통로 존(ZN-COR)은 관람 스톱에서 제외합니다. ':'')+'공간 역할은 관람 시나리오 구분이며 물리적 동선 분리의 검증 결과가 아닙니다.</p>')+visitorEditor();
  });
 }
 function assetsEditor(){return collectionEditor('assets',list(draft.program.assets),(asset,index)=>{
  const path='/assets/'+index;
  return fieldset('전시품 조건','<div class="authoring-inline"><b class="authoring-id">'+h(asset.id)+'</b>'+button('전시품 삭제','remove','data-collection="assets" data-index="'+index+'"')+'</div><div class="authoring-grid">'+field(path+'/name','전시품 이름',asset.name,{max:160})+field(path+'/zone_id','배치할 존',asset.zone_id,{kind:'select',options:choices(list(draft.program.zones),asset.zone_id)})+field(path+'/type','전시품 유형',asset.type,{optional:true})+list([0,1,2]).map(axis=>field(path+'/dimensions_m/'+axis,['가로 (m)','깊이 (m)','높이 (m)'][axis],asset.dimensions_m?.[axis],{kind:'number'})).join('')+field(path+'/z_m','바닥에서 높이 (m)',asset.z_m,{kind:'number',optional:true,note:'전시품 하단의 높이입니다. 빈칸이면 기존 0m 기준을 사용합니다.'})+field(path+'/service_clearance_m','서비스 여유 공간 (m)',asset.service_clearance_m,{kind:'number',note:'전시품 주위에 확보할 여유 공간입니다. 0도 명시적인 입력입니다.'})+field(path+'/evidence','크기·운영 조건의 근거',asset.evidence,{kind:'textarea',wide:true,optional:true})+'</div><p class="authoring-note">'+h(evidenceLabel(asset.evidence_status||asset.status))+' · 위치는 생성한 배치에서 검토합니다.</p>');
 })}
 function referencesEditor(){return collectionEditor('references',list(draft.program.references),(reference,index)=>{
  const path='/references/'+index;
  return fieldset('사용자 제공 자료 · 미검증','<div class="authoring-inline"><b class="authoring-id">'+h(reference.id)+'</b>'+button('레퍼런스 삭제','remove','data-collection="references" data-index="'+index+'"')+'</div><div class="authoring-grid">'+field(path+'/title','자료 제목',reference.title,{max:160,wide:true})+field(path+'/source','작성자·발행처 / 출처',reference.source,{max:300,wide:true})+field(path+'/source_url','출처 URL',reference.source_url,{max:1000,optional:true,wide:true})+field(path+'/zone_id','관련 존',reference.zone_id,{kind:'select',options:choices(list(draft.program.zones),reference.zone_id,{empty:'특정 존 미지정'})})+field(path+'/observation','직접 확인한 내용과 적용 근거',reference.observation,{kind:'textarea',max:1000,wide:true})+'</div><p class="authoring-note">수동 입력은 독립 검증이나 이용 허가를 의미하지 않습니다. 출처 대조와 이용권 검토는 검토 화면에 기록합니다.</p>');
 })}
 function conceptsEditor(){
  const concepts=list(draft.program.concept_drafts?.options),selected=draft.program.concept_drafts?.selected_id||'';
  const toolbar='<section class="authoring-field--wide">'+field('/concept_drafts/selected_id','사용할 컨셉 초안',selected,{kind:'select',options:choices(concepts,selected,{empty:'선택 전',label:row=>row.title||row.id})})+'<details class="authoring-concept-tools"><summary>초안 도구</summary><p class="authoring-note">브리프·존·레퍼런스를 기반으로 작성하는 배치 전 초안입니다. 기하·동선은 계산하지 않습니다.</p><div class="authoring-actions">'+button('규칙 기반 초안 만들기','preview-generate')+button('작성한 컨셉의 연결 확인','preview-validate')+(draft.program.concept_drafts?button('컨셉 초안 비우기','clear-concepts'):'')+'</div></details></section>';
  return toolbar+collectionEditor('concept',concepts,(option,index)=>{
   const path='/concept_drafts/options/'+index,scope=visitorScope(),references=list(draft.program.references),selectedRefs=list(option.reference_ids),missingRefs=selectedRefs.filter(id=>!references.some(row=>row.id===id));
   return fieldset('컨셉 서술','<div class="authoring-inline"><b class="authoring-id">'+h(option.id)+'</b>'+button('컨셉 삭제','remove','data-collection="concept" data-index="'+index+'"')+'</div><div class="authoring-grid">'+field(path+'/title','컨셉 제목',option.title,{max:160,wide:true})+field(path+'/tagline','한 줄 요약',option.tagline,{max:300,wide:true,optional:true})+field(path+'/spatial_thesis','공간·경험 구성 논리',option.spatial_thesis,{kind:'textarea',max:4000,wide:true})+field(path+'/hero_zone_id','경험의 중심 존',option.hero_zone_id,{kind:'select',options:[...scope.map(id=>[id,zoneName(id)]),...(!scope.includes(option.hero_zone_id)&&option.hero_zone_id?[[option.hero_zone_id,option.hero_zone_id+' · 방문 범위 밖']]:[])]})+field(path+'/impact_hypothesis','기대하는 경험 변화 · 검증 전 가설',option.impact_hypothesis,{kind:'textarea',max:2000,wide:true,optional:true})+field(path+'/production_caveat','제작·운영 검토 사항',option.production_caveat,{kind:'textarea',max:2000,wide:true,optional:true})+field(path+'/portal_note','출입·운영 조건',option.portal_note,{kind:'textarea',max:2000,wide:true,optional:true})+'</div>')+fieldset('기획 가정',Array.isArray(option.assumptions)?option.assumptions.map((value,i)=>field(path+'/assumptions/'+i,(i+1)+'번 가정',value,{kind:'textarea',max:1000,wide:true})+button('가정 삭제','remove-assumption','data-index="'+index+'" data-assumption="'+i+'"')).join('')+button('가정 추가','add-assumption','data-index="'+index+'"'):field(path+'/assumptions','현재 가정과 확인할 조건',option.assumptions,{kind:'textarea',max:4000,wide:true,optional:true}))+fieldset('이야기 순서',sequenceEditor(path+'/sequence',option.sequence)+button('현재 방문 범위로 순서 구성','sync-sequence','data-index="'+index+'"')+'<p class="authoring-note">선언한 방문 범위의 존을 각각 한 번씩 사용합니다. 대상 존의 변경은 존 편집에서 합니다.</p>')+fieldset('근거 레퍼런스','<div class="authoring-checks">'+[...references.map(row=>[row.id,row.title||row.id]),...missingRefs.map(id=>[id,id+' · 연결 없음'])].map(([id,label])=>'<label><input type="checkbox" data-authoring-array="'+path+'/reference_ids" value="'+h(id)+'"'+(selectedRefs.includes(id)?' checked':'')+'>'+h(label)+'</label>').join('')+'</div>');
  });
 }
 function render(){
  if(!draft||!dialog)return;
  for(const button of dialog.querySelectorAll('[data-authoring-section]'))button.setAttribute('aria-pressed',String(button.dataset.authoringSection===draft.section));
  $('authoringTitle').textContent=SECTIONS[draft.section]+' 편집';
  $('authoringEditor').dataset.section=draft.section;
  $('authoringEditor').innerHTML=({site:siteEditor,zones:zonesEditor,assets:assetsEditor,references:referencesEditor,concept:conceptsEditor}[draft.section])();
  renderErrors();updateFooter();
 }
 function updateFooter(){
  if(!dialog)return;
  const modified=hasAuthoringDraft();
  $('authoringDraftState').textContent=busy?'입력과 연결을 확인하는 중…':preparing?'현재 작업 초안을 저장하는 중…':modified?'초안 변경 있음 · 닫아도 보존됩니다. 명시적으로 반영하기 전에는 현재 배치가 바뀌지 않습니다.':'현재 입력과 같습니다.';
  for(const element of dialog.querySelectorAll('button,input,select,textarea')){
   if(element.dataset.authoringDisabled===undefined)element.dataset.authoringDisabled=String(element.disabled);
   element.disabled=busy||preparing||element.dataset.authoringDisabled==='true';
  }
  $('authoringApply').disabled=busy||preparing||!modified||projectConflict;
  dialog.setAttribute('aria-busy',String(busy||preparing));
  $('authoringNotice').hidden=!notice;$('authoringNotice').textContent=notice;
 }
 function renderErrors(){
  if(!dialog)return;const box=$('authoringError');box.hidden=!errors.length;
  box.innerHTML=errors.length?'<strong>입력 내용을 확인하세요.</strong><ul>'+errors.map(error=>'<li>'+h(error.message)+(error.sourceMessage&&error.sourceMessage!==error.message?'<details><summary>원본 오류 상세</summary><p>'+h(error.sourceMessage)+'</p></details>':'')+'</li>').join('')+'</ul>':'';
  for(const input of dialog.querySelectorAll('[data-authoring-path]'))input.removeAttribute('aria-invalid');
  for(const error of errors){const target=[...dialog.querySelectorAll('[data-authoring-path]')].find(input=>input.dataset.authoringPath===error.path);if(target){target.setAttribute('aria-describedby','authoringError');exhibitRejectInput(target)}}
 }
 function showError(error){
  const visitorMessage='직접 지정한 방문 순서에는 운영 공간을 제외한 존이 2개 이상 필요합니다. 존에서 방문 범위를 수정하거나 직접 지정을 해제하세요.';
  errors=list(error.issues||error.detail?.issues||error.detail?.details?.issues).map(row=>{
   const path=String(row.path||'').replace(/^\/program(?=\/)/,''),sourceMessage=row.message||row.code||'입력 연결을 확인하세요.';
   const visitor=row.code==='VISITOR_SEQUENCE'||error.detail?.code==='VISITOR_SEQUENCE';
   return {path:visitor&&!path?'/visitor_sequence':path,message:visitor?visitorMessage:sourceMessage,...(visitor?{sourceMessage}:{})};
  });
  if(!errors.length&&error.detail?.code==='VISITOR_SEQUENCE')errors=[{path:'/visitor_sequence',message:visitorMessage,sourceMessage:error.detail.message||error.message}];
  if(!errors.length)errors=[issue('',error.detail?.code==='AUTHORING_BASE_CHANGED'?'편집을 시작한 뒤 현재 입력이 바뀌었습니다. 이 초안은 유지됩니다. 변경 내용을 확인한 뒤 초안을 버리고 현재 입력을 다시 열 수 있습니다.':error.detail?.message||error.message||'입력을 반영하지 못했습니다. 초안은 그대로 남아 있습니다.')];
  const path=errors[0].path,parts=pathParts(path),section=parts[0]==='visitor_sequence'?'zones':parts[0]==='concept_drafts'?'concept':['route_selection','route_width_m','site'].includes(parts[0])?'site':parts[0];
  if(SECTIONS[section]){draft.section=section;if(['zones','assets','references'].includes(section)&&/^\d+$/.test(parts[1]))picked[section]=Number(parts[1]);if(section==='concept'&&/^\d+$/.test(parts[2]))picked.concept=Number(parts[2]);render()}else renderErrors();
  requestAnimationFrame(()=>{const invalid=dialog?.querySelector('[aria-invalid="true"]');(invalid||$('authoringError'))?.focus({preventScroll:true});(invalid||$('authoringError'))?.scrollIntoView({block:'nearest'})});
 }
 function handleField(input){
  if(!draft||busy||preparing)return;
  if(input.dataset.authoringSelect){
   const section=input.dataset.authoringSelect,rows=section==='concept'?list(draft.program.concept_drafts?.options):list(draft.program[section]),index=Number(input.value);
   if(!Number.isInteger(index)||index<0||index>=rows.length)return;
   picked[section]=index;render();requestAnimationFrame(()=>dialog.querySelector('[data-authoring-select="'+section+'"]')?.focus({preventScroll:true}));return;
  }
  if(input.hasAttribute('data-authoring-explicit')){draft.program.visitor_sequence=input.checked?visitorScope():null;changed();render();return}
  if(input.dataset.authoringArray){const values=list(get(draft.program,input.dataset.authoringArray)).slice(),value=input.value;put(draft.program,input.dataset.authoringArray,input.checked?[...new Set([...values,value])]:values.filter(id=>id!==value));changed();return}
  const path=input.dataset.authoringPath;if(!path)return;
  if(path.startsWith('/@rectangle/')){draft.form_state.rectangle[pathParts(path)[1]]=input.value;draft.form_state.rectangle_pending=true}
  else if(path==='/@polygon_text'){draft.form_state.polygon_text=input.value;draft.form_state.polygon_pending=true}
  else if(path==='/@sequence_add'){if(!input.value)return;draft.program.visitor_sequence=[...list(draft.program.visitor_sequence),input.value];changed();render();return}
  else{
   if(path.startsWith('/site/entrances/')||path.startsWith('/site/exits/'))preservePortalIds();
   if(path.startsWith('/route_selection/')){
    preservePortalIds();const site=draft.program.site;
    draft.program.route_selection={entrance_id:site.entrances?.[0]?.id||'',exit_id:site.exits?.[0]?.id||'',...(draft.program.route_selection||{})};
   }
   put(draft.program,path,path==='/concept_drafts/selected_id'?(input.value||null):input.value);
   const match=path.match(/^\/zones\/(\d+)\/min_area_m2$/);
   if(match){const zone=draft.program.zones[Number(match[1])];if(list(draft.program.input_provenance?.unknown_min_area_zone_ids).includes(zone.id))draft.min_area_confirmations[zone.id]=input.value}
  }
  changed();
  if(input.tagName==='SELECT')render();
 }
 function uniqueId(prefix){
  const used=new Set([draft.program.site?.id,...list(draft.program.zones).map(r=>r.id),...list(draft.program.assets).map(r=>r.id),...list(draft.program.references).map(r=>r.id),...list(draft.program.concept_drafts?.options).map(r=>r.id),...['entrances','exits','obstacles'].flatMap(kind=>list(draft.program.site?.[kind]).map((r,i)=>r.id||portalId(r,kind,i)))]);
  let n=1;while(used.has(prefix+n))n++;return prefix+n;
 }
 function addRow(section){
  let row,rows;
  if(section==='zones'){rows=draft.program.zones||(draft.program.zones=[]);row={id:uniqueId('Z'),name:'',role:'public',target_area_m2:'',min_area_m2:'',message:'',adjacent_to:[]}}
  else if(section==='assets'){rows=draft.program.assets||(draft.program.assets=[]);row={id:uniqueId('EXHIBIT-'),name:'',zone_id:'',dimensions_m:['','',''],service_clearance_m:'',type:'exhibit',evidence:'',evidence_status:'user_supplied_unverified'}}
  else if(section==='references'){rows=draft.program.references||(draft.program.references=[]);if(rows.length>=30)throw Error('레퍼런스는 30개까지 입력할 수 있습니다.');row={id:uniqueId('REF-'),title:'',source:'',source_url:'',observation:'',zone_id:''}}
  else{draft.program.concept_drafts=draft.program.concept_drafts||{input_fingerprint:'',options:[],selected_id:null};rows=draft.program.concept_drafts.options;if(rows.length>=12)throw Error('컨셉 초안은 12개까지 입력할 수 있습니다.');const scope=visitorScope();row={id:uniqueId('CON-DRAFT-'),title:'',spatial_thesis:'',hero_zone_id:scope[0]||'',sequence:scope,impact_hypothesis:'',production_caveat:'',reference_ids:[]}}
  rows.push(row);picked[section]=rows.length-1;changed();render();
 }
 function referencesTo(section,id){
  const p=draft.program,refs=[];
  if(section==='zones'){
   for(const a of list(p.assets))if(a.zone_id===id)refs.push('전시품 '+a.id);
   for(const r of list(p.references))if(r.zone_id===id)refs.push('레퍼런스 '+r.id);
   for(const z of list(p.zones))if(z.id!==id&&list(z.adjacent_to).includes(id))refs.push('존 '+z.id+'의 연결 조건');
   if(list(p.visitor_sequence).includes(id))refs.push('관람 방문 순서');
   for(const c of list(p.concept_drafts?.options))if(c.hero_zone_id===id||list(c.sequence).includes(id))refs.push('컨셉 '+c.id);
  }
  if(section==='references')for(const c of list(p.concept_drafts?.options))if(list(c.reference_ids).includes(id))refs.push('컨셉 '+c.id);
  if(section==='concept'&&p.concept_drafts?.selected_id===id)refs.push('사용할 컨셉 선택');return refs;
 }
 function removeRow(section,index){
  const rows=section==='concept'?list(draft.program.concept_drafts?.options):list(draft.program[section]),row=rows[index];if(!row)return;
  const references=referencesTo(section,row.id);if(references.length)throw Error(row.id+'은 '+references.join(', ')+'에서 사용 중입니다. 해당 연결을 먼저 변경한 뒤 삭제하세요.');
  rows.splice(index,1);if(section==='zones')delete draft.min_area_confirmations[row.id];picked[section]=Math.max(0,index-1);changed();render();
 }
 function rectanglePoints(){
  const rect=draft.form_state.rectangle,keys=['x','y','width','depth'],names=['원점 X','원점 Y','가로','깊이'];
  const invalid=keys.flatMap((key,i)=>!numeric(rect[key])||(i>1&&Number(rect[key])<=0)?[issue('/@rectangle/'+key,names[i]+'에 '+(i>1?'0보다 큰 완성된 숫자':'완성된 숫자')+'를 입력하세요.')]:[]);
  if(invalid.length)throw Object.assign(Error(invalid[0].message),{issues:invalid});
  const [x,y,w,d]=keys.map(key=>Number(rect[key]));if(!Number.isFinite(x+w)||!Number.isFinite(y+d))throw Error('현장 좌표 범위를 확인하세요.');
  return [[x,y],[x+w,y],[x+w,y+d],[x,y+d]];
 }
 function polygonPoints(){
  const text=String(draft.form_state.polygon_text||'').trim();let points;
  try{
   points=text.split(/\r?\n/).filter(line=>line.trim()).map(line=>line.trim().split(/[,;\s]+/));
   if(!Array.isArray(points)||points.length<3||points.length>1000||points.some(point=>!Array.isArray(point)||point.length!==2||!point.every(numeric)))throw Error();
   points=points.map(point=>point.map(Number));if(points.length>3&&stable(points[0])===stable(points[points.length-1]))points.pop();return points;
  }catch{throw Object.assign(Error('구멍 없는 외곽의 X, Y 좌표를 3개 이상 입력하세요. 한 줄에 숫자 두 개가 필요합니다.'),{issues:[issue('/@polygon_text','외곽 좌표를 읽을 수 없습니다. 각 점에 X, Y 숫자 두 개가 필요합니다.')]})}
 }
 function applyPendingOutline(program){
  if(draft.form_state.rectangle_pending&&draft.form_state.polygon_pending)throw Error('직사각형과 가져온 좌표가 모두 편집 중입니다. 사용할 외곽을 먼저 초안에 적용하세요.');
  if(draft.form_state.rectangle_pending){program.site=program.site||{};program.site.boundary=rectanglePoints()}
  if(draft.form_state.polygon_pending){program.site=program.site||{};program.site.boundary=polygonPoints()}
 }
 function checkIdentity(snapshot){return draft===snapshot.draft&&owner===snapshot.owner&&projectId()===snapshot.owner&&workspaceToken===snapshot.token&&serial===snapshot.serial}
 function previewOptions(program){return list(program.concept_drafts?.options).map(option=>{const value=copy(option);for(const key of ['source_revision','source_model_sha256','generator','status','approval'])delete value[key];return value})}
 async function previewConcepts(regenerate=false){
  if(busy||preparing||!draft)return;
  if(regenerate&&list(draft.program.concept_drafts?.options).length&&!confirm('현재 컨셉 서술을 새로운 규칙 기반 초안으로 바꾸시겠습니까?'))return;
  const snapshot={draft,owner,token:workspaceToken,serial};busy=true;updateFooter();updateActions();
  try{
   const program=numericProgram(draft.program,{strict:true,preview:true});
   const payload={program,...(regenerate?{}:{options:previewOptions(program)})};
   const out=await post('/api/general/concepts/preview',payload);
   if(!checkIdentity(snapshot))return;
   if(out.geometry_evaluated!==false||out.approved!==false||out.project_modified!==false)throw Error('컨셉 초안 응답의 범위를 확인할 수 없습니다. 입력은 유지됩니다.');
   const prior=program.concept_drafts?.selected_id||null;
   draft.program.concept_drafts={input_fingerprint:out.input_fingerprint,options:out.options,selected_id:regenerate?null:prior};
   changed();notice=regenerate?'규칙 기반 컨셉 초안을 만들었습니다. 기하·동선은 아직 계산하지 않았습니다.':'컨셉의 방문 범위와 레퍼런스 연결을 확인했습니다. 서술은 그대로 유지했습니다.';
  }catch(error){showError(error)}finally{busy=false;render();updateActions()}
 }
 async function applyDraft(){
  if(busy||preparing||!hasAuthoringDraft()||projectConflict)return;
  const local=draft,identity=owner;preparing=true;updateFooter();
  try{
   if(!await flushWorkspaceSave())throw Error(projectSaveError||'현재 작업 초안을 저장한 뒤 다시 반영하세요.');
   if(draft!==local||identity!==projectId())return;
   const snapshot={draft,owner,token:workspaceToken,serial},version=workspaceVersion;
   const program=authoredProgram();applyPendingOutline(program);
   let normalized=numericProgram(program,{strict:true});
   const confirmations={};
   for(const [id,value] of Object.entries(draft.min_area_confirmations||{})){
    if(!numeric(value)||Number(value)<0){const index=list(program.zones).findIndex(zone=>zone.id===id);throw Object.assign(Error('미확인 최소 면적에 0 이상의 숫자를 입력하세요.'),{issues:[issue('/zones/'+index+'/min_area_m2','최소 가용 면적 확인값에 0 이상의 숫자를 입력하세요.')]})}
    confirmations[id]=Number(value);
   }
   preparing=false;busy=true;updateFooter();updateActions();
   if(normalized.concept_drafts){
    const out=await post('/api/general/concepts/preview',{program:normalized,options:previewOptions(normalized)});
    if(!checkIdentity(snapshot))return;
    normalized.concept_drafts={...normalized.concept_drafts,input_fingerprint:out.input_fingerprint,options:out.options};
   }
   if(!checkIdentity(snapshot))return;
   const text=JSON.stringify(normalized,null,2);
   const out=await post('/api/general/workspace/save',{program:normalized,expected_version:version,
    authoring_base_program_text:draft.base_program_text,min_area_confirmations:confirmations,
    draft:{...workspaceDraft(),program_text:text,authoring:null}});
   if(draft!==local||identity!==projectId())return;
   restoreAuthoringDraft(null);await hydrateProjectWorkspace(out);
   exhibitToast('변경한 조건을 입력에 반영했습니다. 이 조건으로 배치안을 생성할 수 있습니다.');
  }catch(error){showError(error)}finally{preparing=false;busy=false;if(dialog?.open)updateFooter();updateActions()}
 }
 async function handleClick(event){
  const item=event.target.closest('[data-authoring-section],[data-authoring-pick],[data-authoring-action]');if(!item||busy||preparing)return;
  if(item.dataset.authoringSection){draft.section=item.dataset.authoringSection;if(draft.section==='concept')seedCurrentConcepts();render();if(hasAuthoringDraft())markWorkspaceDraft();return}
  if(item.dataset.authoringPick!==undefined){picked[draft.section]=Number(item.dataset.authoringPick);render();return}
  const action=item.dataset.authoringAction;
  try{
   if(action==='close'){dialog.close();return}
   if(action==='apply'){await applyDraft();return}
   if(action==='preview-generate'||action==='preview-validate'){await previewConcepts(action==='preview-generate');return}
   if(action==='clear-concepts'){if(!confirm('입력에 반영할 컨셉 초안을 모두 비우시겠습니까?'))return;delete draft.program.concept_drafts;changed();render();return}
   if(action==='sync-sequence'){const option=draft.program.concept_drafts.options[Number(item.dataset.index)],scope=visitorScope();option.sequence=[...list(option.sequence).filter(id=>scope.includes(id)),...scope.filter(id=>!list(option.sequence).includes(id))];changed();render();return}
   if(action==='add-assumption'||action==='remove-assumption'){const rows=draft.program.concept_drafts.options[Number(item.dataset.index)].assumptions;if(action==='add-assumption'){if(rows.length>=20)throw Error('기획 가정은 20개까지 입력할 수 있습니다.');rows.push('')}else rows.splice(Number(item.dataset.assumption),1);changed();render();return}
   if(action==='discard'){
    if(hasAuthoringDraft()&&!confirm('이 구조화 편집 초안을 버리고 현재 입력을 다시 여시겠습니까?'))return;
    const section=draft.section;startDraft();draft.section=section;markWorkspaceDraft();render();return;
   }
   if(action==='add'){addRow(item.dataset.collection);return}
   if(action==='remove'){removeRow(item.dataset.collection,Number(item.dataset.index));return}
   if(action==='geometry-mode'){draft.form_state.geometry_mode=item.dataset.mode;if(item.dataset.mode==='rectangle'&&!draft.form_state.rectangle_pending)draft.form_state.rectangle=defaultForm(draft.program).rectangle;render();return}
   if(action==='rectangle'||action==='polygon'){
    draft.program.site=draft.program.site||{};draft.program.site.boundary=action==='rectangle'?rectanglePoints():polygonPoints();
    draft.form_state={...draft.form_state,...defaultForm(draft.program),geometry_mode:action==='rectangle'?'rectangle':'polygon',rectangle_pending:false,polygon_pending:false};changed();render();return;
   }
   if(action==='add-point'){draft.program.site=draft.program.site||{};(draft.program.site.boundary||(draft.program.site.boundary=[])).push(['','']);changed();render();return}
   if(action==='remove-point'){draft.program.site.boundary.splice(Number(item.dataset.index),1);changed();render();return}
   if(action==='add-portal'){
    preservePortalIds();const kind=item.dataset.kind;draft.program.site=draft.program.site||{};
    (draft.program.site[kind]||(draft.program.site[kind]=[])).push({id:uniqueId(kind==='entrances'?'IN-':'OUT-'),point:['',''],status:'input_not_professionally_verified'});changed();render();return;
   }
   if(action==='remove-portal'){
    const kind=item.dataset.kind,index=Number(item.dataset.index),rows=draft.program.site[kind],id=portalId(rows[index],kind,index),selected=draft.program.route_selection?.[kind==='entrances'?'entrance_id':'exit_id']||portalId(rows[0],kind,0);
    if(id===selected)throw Error(id+'은 계산할 출입점입니다. 다른 출입점을 선택한 뒤 삭제하세요.');
    preservePortalIds();rows.splice(index,1);changed();render();return;
   }
   if(action==='move-sequence'||action==='remove-sequence'){
    const path=item.dataset.path,rows=list(get(draft.program,path)),index=Number(item.dataset.index);
    if(action==='remove-sequence')rows.splice(index,1);else{const next=index+Number(item.dataset.direction);if(next<0||next>=rows.length)return;[rows[index],rows[next]]=[rows[next],rows[index]]}
    changed();render();return;
   }
  }catch(error){showError(error)}
 }
 Object.assign(window,{openProgramEditor,hasAuthoringDraft,getAuthoringDraft,restoreAuthoringDraft,isAuthoringBusy,focusAuthoringApply});
})();
