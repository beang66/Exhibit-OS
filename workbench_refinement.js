/* Exhibit OS v0.9.2 — canvas-first UI and native vector spatial viewport.
   Keeps original geometries, validation, approvals and exports unchanged. */
(() => {
  'use strict';
  const NS='http://www.w3.org/2000/svg';
  const root=document.querySelector('.main');
  const nav=document.querySelector('#workflowNav');
  const controls=document.createElement('div');
  controls.className='shell-tools';
  controls.innerHTML='<button id="quickGenerate" type="button" class="quick-generate" title="현재 브리프로 공간 배치안 생성"><span class="tool-glyph">＋</span> 배치안 생성</button>'+
    '<button id="toggleInput" type="button" aria-expanded="false" aria-controls="inputPane" title="공간 원본 데이터 및 설정 표시"><span class="tool-glyph">☷</span> 데이터</button>'+
    '<button id="toggleInspector" type="button" aria-expanded="true" aria-controls="inspectorPane" title="검증 및 객체 속성 표시"><span class="tool-glyph">◫</span> 속성</button>';
  nav.append(controls);
  // A single, compact workbench header: workflow tabs and actions share one row.
  const header=document.querySelector('.top');
  header.insertBefore(nav,header.querySelector('.workspace-state'));
  document.querySelector('.sidebar.left').id='inputPane';
  document.querySelector('.sidebar.right').id='inspectorPane';
  root.classList.add('input-collapsed');
  function updateToggles(){
    document.querySelector('#toggleInput').setAttribute('aria-expanded',String(!root.classList.contains('input-collapsed')));
    document.querySelector('#toggleInspector').setAttribute('aria-expanded',String(!root.classList.contains('inspector-collapsed')));
  }
  document.querySelector('#quickGenerate').onclick=()=>document.querySelector('#generate').click();
  const legacyClick=document.querySelector('#generate').onclick;
  document.querySelector('#generate').onclick=async()=>{
    const quick=document.querySelector('#quickGenerate');quick.disabled=true;quick.innerHTML='<span class="tool-glyph">◌</span> 생성 중';
    try{await legacyClick();if(plan?.valid_count)showWorkbench('spatial')}
    finally{quick.disabled=false;quick.innerHTML='<span class="tool-glyph">＋</span> 배치안 생성'}
  };
  document.querySelector('#toggleInput').onclick=()=>{root.classList.toggle('input-collapsed');updateToggles()};
  document.querySelector('#toggleInspector').onclick=()=>{root.classList.toggle('inspector-collapsed');updateToggles()};
  updateToggles();

  // Put the spatial drawing before the data summary, making geometry the workbench focus.
  const spatial=document.querySelector('#view-spatial'),preview=document.querySelector('#preview'),metrics=spatial.querySelector('.metrics');
  const toolbar=document.createElement('div');
  toolbar.className='canvas-toolbar';
  toolbar.innerHTML='<div><div class="toolbar-title">공간 배치도</div><div class="toolbar-detail">실제 입력 모델 · Ctrl/⌘+휠 확대 / 드래그 이동</div></div>'+
    '<div class="canvas-actions"><span class="canvas-status">개념 설계</span><button id="toggleCompare" type="button" aria-pressed="false">3안 비교</button><button id="canvasZoomOut" aria-label="축소" type="button">−</button><button id="canvasZoomIn" aria-label="확대" type="button">+</button><button id="canvasFit" type="button">화면 맞춤</button></div>';
  spatial.insertBefore(toolbar,preview);
  document.querySelector('#toggleCompare').onclick=()=>{
    const active=spatial.classList.toggle('compare-mode'),button=document.querySelector('#toggleCompare');
    button.textContent=active?'도면으로 돌아가기':'3안 비교';button.setAttribute('aria-pressed',String(active));
  };
  preview.after(metrics);
  // An architectural drawing title block, outside the regenerated SVG/preview content.
  const sheet=document.createElement('div');
  sheet.className='drawing-title-block';
  sheet.setAttribute('aria-label','공간 배치도 도면 정보');
  sheet.innerHTML='<div class="sheet-identity"><span class="sheet-kicker">EXHIBIT OS / SPATIAL SHEET</span><strong>공간 배치 검토도</strong><span class="sheet-note">도면 축척은 화면 맞춤 · 실측 및 시공 승인 아님</span></div>'+
    '<div class="sheet-cell"><span>INPUT REVISION</span><b id="sheetRevision">—</b></div>'+
    '<div class="sheet-cell"><span>ALTERNATIVE</span><b id="sheetVariant">—</b></div>'+
    '<div class="sheet-cell sheet-status"><span>REVIEW STATUS</span><b>미승인 / DRAFT</b></div>';
  metrics.before(sheet);
  function updateSheet(){
    document.querySelector('#sheetRevision').textContent=plan?.source_revision ? String(plan.source_revision) : '—';
    document.querySelector('#sheetVariant').textContent=selected ? String(selected) : '—';
  }
  new MutationObserver(updateSheet).observe(preview,{childList:true,subtree:false});
  updateSheet();
  const stat=spatial.querySelector('#candidates');
  if(stat){const heading=document.createElement('div');heading.className='canvas-toolbar';heading.innerHTML='<div class="toolbar-title">배치 대안</div><span class="toolbar-detail">선택한 대안의 도면과 지표를 비교합니다</span>';stat.before(heading)}
  let currentSvg=null, currentVB={x:0,y:0,w:1000,h:640}, fitBox={x:0,y:0,w:1000,h:640}, drag=null;
  const palette=[
    ['#d9e8e4','#306d65'],['#e4e5ef','#6979a1'],['#eee5d8','#9e7954'],
    ['#dce9ef','#527c8d'],['#e6e7d8','#78855d'],['#eadfe8','#8c708d']
  ];
  const toNum=v=>{const n=Number(v);return Number.isFinite(n)?n:0};
  const fmt=n=>Math.round(n*100)/100;
  const insidePolygon=(point,vertices)=>{
    let inside=false;const x=point[0],y=point[1];
    for(let i=0,j=vertices.length-1;i<vertices.length;j=i++){
      const a=vertices[i],b=vertices[j];
      if(((a[1]>y)!==(b[1]>y)) && x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])inside=!inside;
    }
    return inside;
  };
  const zoneLabelPoint=(zone,assets,routeSegments)=>{
    const points=zone.polygon,xs=points.map(p=>toNum(p[0])),ys=points.map(p=>toNum(p[1]));
    const left=Math.min(...xs),right=Math.max(...xs),bottom=Math.min(...ys),top=Math.max(...ys);
    const edgeDistance=p=>Math.min(...points.map((a,i)=>{
      const b=points[(i+1)%points.length],dx=b[0]-a[0],dy=b[1]-a[1];
      const t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1)));
      return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);
    }));
    const routeDistance=p=>routeSegments.length?Math.min(...routeSegments.map(([a,b])=>{
      const dx=b[0]-a[0],dy=b[1]-a[1];
      const t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1)));
      return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);
    })):Infinity;
    let best={p:points[0],clearance:0,routeClearance:0,score:-Infinity};
    // Approximate pole of inaccessibility while reserving room for route lines and text.
    for(let ix=0;ix<=24;ix++)for(let iy=0;iy<=24;iy++){
      const p=[left+(right-left)*(ix+.5)/25,bottom+(top-bottom)*(iy+.5)/25];
      if(!insidePolygon(p,points))continue;
      const clearance=edgeDistance(p),routeClearance=routeDistance(p);
      const nearAsset=assets.some(a=>a.zone_id===zone.id&&Math.hypot(a.position[0]-p[0],a.position[1]-p[1])<Math.max(.5,(a.dimensions_m[0]+a.dimensions_m[1])/2+.3));
      const score=Math.min(clearance,Math.max(0,routeClearance-.75))-(nearAsset?Math.max(right-left,top-bottom):0);
      if(score>best.score)best={p,clearance,routeClearance,score};
    }
    return best;
  };
  const svgEl=(tag,attrs,text)=>{
    const e=document.createElementNS(NS,tag);
    for(const [key,value] of Object.entries(attrs||{}))e.setAttribute(key,String(value));
    if(text!==undefined)e.textContent=String(text);
    return e;
  };
  function setVB(box){
    currentVB={...box};
    if(currentSvg)currentSvg.setAttribute('viewBox',[fmt(box.x),fmt(box.y),fmt(box.w),fmt(box.h)].join(' '));
  }
  function zoom(factor){
    if(!currentSvg)return;
    const q=currentVB,nw=Math.max(160,Math.min(2000,q.w/factor)),nh=Math.max(102.4,Math.min(1280,q.h/factor));
    setVB({x:q.x+(q.w-nw)/2,y:q.y+(q.h-nh)/2,w:nw,h:nh});
  }
  document.querySelector('#canvasZoomIn').onclick=()=>zoom(1.3);
  document.querySelector('#canvasZoomOut').onclick=()=>zoom(1/1.3);
  document.querySelector('#canvasFit').onclick=()=>setVB(fitBox);

  function render(model){
    const bounds=model.site.boundary;
    if(!bounds?.length)return;
    const xs=bounds.map(p=>toNum(p[0])),ys=bounds.map(p=>toNum(p[1]));
    const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
    const WORLD_W=1000,WORLD_H=640,fitW=850,fitH=480;
    const scale=Math.min(fitW/Math.max(.01,x1-x0),fitH/Math.max(.01,y1-y0));
    const cx=(x0+x1)/2,cy=(y0+y1)/2;
    const X=x=>WORLD_W/2+(toNum(x)-cx)*scale;
    const Y=y=>WORLD_H/2-(toNum(y)-cy)*scale;
    const path=points=>points.map(p=>fmt(X(p[0]))+','+fmt(Y(p[1]))).join(' ');
    const frame=document.createElement('div');frame.className='canvas-frame';
    frame.setAttribute('aria-label','입력 공간 기반 전시 배치도');
    const svg=svgEl('svg',{class:'spatial-drawing',viewBox:'0 0 1000 640',role:'img','aria-label':'전시 조닝, 동선 및 전시품 위치를 표시한 인터랙티브 배치도'});
    currentSvg=svg;
    const defs=svgEl('defs');
    const pattern=svgEl('pattern',{id:'workbench-grid',width:28,height:28,patternUnits:'userSpaceOnUse'});
    pattern.append(svgEl('path',{d:'M 28 0 L 0 0 0 28',fill:'none',stroke:'#e3e9e7','stroke-width':'.8'}));
    defs.append(pattern);svg.append(defs);
    svg.append(svgEl('rect',{x:0,y:0,width:WORLD_W,height:WORLD_H,fill:'#edf2f1'}));
    svg.append(svgEl('rect',{x:0,y:0,width:WORLD_W,height:WORLD_H,fill:'url(#workbench-grid)'}));
    svg.append(svgEl('text',{x:46,y:49,fill:'#5f7576','font-size':13,'font-weight':700,'letter-spacing':1},'SPATIAL MODEL'));
    svg.append(svgEl('text',{x:954,y:49,fill:'#718384','font-size':12,'text-anchor':'end'},'CONCEPT / REV '+model.revision));
    // Paint all zone polygons first: later polygons must never cover an earlier label.
    for(let i=0;i<model.zones.length;i++){
      const zone=model.zones[i],theme=palette[i%palette.length];
      svg.append(svgEl('polygon',{points:path(zone.polygon),fill:theme[0],stroke:'#879e9f','stroke-width':1.6,'stroke-linejoin':'round'}));
    }
    // Routes stay geometrically faithful to the existing graph.
    const positions=new Map(model.circulation.nodes.map(n=>[n.id,n.point]));
    for(const edge of model.circulation.edges){
      const a=positions.get(edge.from),b=positions.get(edge.to);if(!a||!b)continue;
      svg.append(svgEl('line',{x1:fmt(X(a[0])),y1:fmt(Y(a[1])),x2:fmt(X(b[0])),y2:fmt(Y(b[1])),
        stroke:'#377f75','stroke-width':3.2,'stroke-linecap':'round',opacity:.7}));
    }
    for(const obstacle of model.site.obstacles||[]){
      svg.append(svgEl('polygon',{points:path(obstacle.polygon),fill:'#af7869',stroke:'#805a4c','stroke-width':1.5}));
    }
    // Exhibit footprints are selectable; editing still goes through the server geometry validator.
    for(const [index,asset] of model.assets.entries()){
      const w=toNum(asset.dimensions_m[0]),h=toNum(asset.dimensions_m[1]);
      const ax=X(asset.position[0]),ay=Y(asset.position[1]);
      const rect=svgEl('rect',{x:fmt(ax-w*scale/2),y:fmt(ay-h*scale/2),
        width:fmt(w*scale),height:fmt(h*scale),rx:3,fill:'#273f46',stroke:'#fff','stroke-width':2,
        transform:'rotate('+(-toNum(asset.rotation_deg))+' '+fmt(ax)+' '+fmt(ay)+')'});
      svg.append(rect);
      const pin=svgEl('g',{class:'asset-pin',role:'button',tabindex:0,'aria-label':'전시품 '+asset.id+' 선택',
        'aria-pressed':String(asset.id===assetSelected),'data-asset':asset.id,style:'cursor:pointer'});
      pin.append(svgEl('title',{},'전시품 '+asset.id+' · '+(asset.name||asset.title||asset.zone_id)+' · X '+fmt(asset.position[0])+'m / Y '+fmt(asset.position[1])+'m'));
      pin.append(svgEl('circle',{cx:fmt(ax),cy:fmt(ay),r:14,fill:'#185f58',stroke:'#fff','stroke-width':2}));
      pin.append(svgEl('text',{x:fmt(ax),y:fmt(ay+4.3),fill:'#fff','font-size':11,
        'font-weight':750,'text-anchor':'middle','pointer-events':'none'},String(index+1)));
      pin.addEventListener('click',()=>{selectWorkbenchAsset(asset.id);showWorkbench('spatial');showInspector('properties')});
      pin.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();pin.dispatchEvent(new MouseEvent('click',{bubbles:true}))}});
      svg.append(pin);
    }
    svg.append(svgEl('polygon',{points:path(bounds),fill:'none',stroke:'#294f51','stroke-width':3.2,'stroke-linejoin':'round'}));
    for(const portal of model.site.entrances||[]){
      svg.append(svgEl('circle',{cx:fmt(X(portal.point[0])),cy:fmt(Y(portal.point[1])),r:7,fill:'#307f67',stroke:'#fff','stroke-width':2.5}));
      svg.append(svgEl('text',{x:fmt(X(portal.point[0])+12),y:fmt(Y(portal.point[1])-12),fill:'#336758','font-size':11},'IN'));
    }
    for(const portal of model.site.exits||[]){
      svg.append(svgEl('circle',{cx:fmt(X(portal.point[0])),cy:fmt(Y(portal.point[1])),r:7,fill:'#de9060',stroke:'#fff','stroke-width':2.5}));
      svg.append(svgEl('text',{x:fmt(X(portal.point[0])+12),y:fmt(Y(portal.point[1])-12),fill:'#9c613b','font-size':11},'OUT'));
    }
    // Draw labels above routes and all polygon fills. Hide extra lines in narrow triangular zones.
    for(let i=0;i<model.zones.length;i++){
      const zone=model.zones[i],theme=palette[i%palette.length];
      const segments=model.circulation.edges.map(edge=>[positions.get(edge.from),positions.get(edge.to)]).filter(pair=>pair[0]&&pair[1]);
      const {p:[px,py],clearance,routeClearance}=zoneLabelPoint(zone,model.assets,segments);
      const room=clearance*scale,routeRoom=routeClearance*scale;
      const label=svgEl('g',{class:'zone-label','aria-label':zone.id+' '+(zone.name||'')});
      label.append(svgEl('title',{},zone.id+' · '+(zone.name||'공간 존')+' · '+fmt(zone.intended_area_m2)+' m²'));
      label.append(svgEl('text',{class:'zone-label-id',x:fmt(X(px)),y:fmt(Y(py)+5),'text-anchor':'middle',fill:theme[1],'font-size':15,'font-weight':800},zone.id));
      if(room>34 && routeRoom>34 && (zone.name||'').length*3.1<room){
        label.append(svgEl('text',{class:'zone-label-detail',x:fmt(X(px)),y:fmt(Y(py)+22),'text-anchor':'middle',fill:'#445b5e','font-size':11},zone.name));
      }
      if(room>47&&routeRoom>52)label.append(svgEl('text',{class:'zone-label-detail',x:fmt(X(px)),y:fmt(Y(py)+37),'text-anchor':'middle',fill:'#52686b','font-size':11},fmt(zone.intended_area_m2)+' m²'));
      svg.append(label);
    }
    // Scale and north marker.
    const unit=Math.max(1,Math.round((x1-x0)/6));
    svg.append(svgEl('line',{x1:45,y1:WORLD_H-50,x2:fmt(45+unit*scale),y2:WORLD_H-50,stroke:'#45636a','stroke-width':3}));
    svg.append(svgEl('text',{x:45,y:WORLD_H-59,fill:'#667d80','font-size':11},unit+' m'));
    svg.append(svgEl('text',{x:944,y:WORLD_H-41,fill:'#53696c','font-size':11,'font-weight':800},'N ↑'));
    frame.append(svg);
    const foot=document.createElement('div');foot.className='canvas-overlay';
    foot.innerHTML='<span>'+model.zones.length+'개 존</span><span>'+model.assets.length+'개 전시품</span><span>미승인 배치안</span>';
    frame.append(foot);
    preview.replaceChildren(frame);
    const selector=document.querySelector('#editAssetId');
    selector.replaceChildren(...model.assets.map(asset=>{
      const option=document.createElement('option');option.value=asset.id;option.textContent=asset.id+' · '+asset.zone_id;return option;
    }));
    if(model.assets.length){
      selectWorkbenchAsset(model.assets.some(a=>a.id===assetSelected)?assetSelected:model.assets[0].id);
    }else document.querySelector('#assetStatus').textContent='선택 가능한 전시품이 없습니다.';
    fitBox=window.matchMedia('(max-width:680px)').matches?
      {x:X(x0)-48,y:Y(y1)-48,w:scale*(x1-x0)+96,h:scale*(y1-y0)+96}:
      {x:0,y:0,w:WORLD_W,h:WORLD_H};
    setVB(fitBox);
    svg.addEventListener('wheel',ev=>{if(!ev.ctrlKey&&!ev.metaKey)return;ev.preventDefault();zoom(ev.deltaY<0?1.12:1/1.12)},{passive:false});
    svg.addEventListener('pointerdown',ev=>{
      if(ev.target.closest('.asset-pin'))return;
      drag={x:ev.clientX,y:ev.clientY,box:{...currentVB}};
      svg.setPointerCapture(ev.pointerId);
    });
    svg.addEventListener('pointermove',ev=>{
      if(!drag)return;
      const rect=svg.getBoundingClientRect();
      const sf=Math.min(rect.width/currentVB.w,rect.height/currentVB.h);
      setVB({x:drag.box.x-(ev.clientX-drag.x)/sf,y:drag.box.y-(ev.clientY-drag.y)/sf,w:drag.box.w,h:drag.box.h});
    });
    svg.addEventListener('pointerup',()=>drag=null);
    svg.addEventListener('pointercancel',()=>drag=null);
  }
  // Preserve all original model/UX contracts, replacing only preview drawing.
  refreshAssetOverlay=render;
  const originalUpdate=selectWorkbenchAsset;
  selectWorkbenchAsset=function(id){
    originalUpdate(id);
    document.querySelectorAll('.spatial-drawing .asset-pin').forEach(pin=>{
      pin.setAttribute('aria-pressed',String(pin.dataset.asset===id));
      const circle=pin.querySelector('circle');
      if(circle)circle.setAttribute('fill',pin.dataset.asset===id?'#e17e4f':'#185f58');
    });
  };
  // Thumbnails interpret the same validated candidate JSON as the large spatial canvas.
  function candidateThumbnail(model){
    const boundary=model.site.boundary;
    const xs=boundary.map(p=>p[0]),ys=boundary.map(p=>p[1]);
    const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
    const scale=Math.min(276/Math.max(.01,x1-x0),140/Math.max(.01,y1-y0));
    const X=x=>160+(x-(x0+x1)/2)*scale,Y=y=>95-(y-(y0+y1)/2)*scale;
    const points=vertices=>vertices.map(p=>fmt(X(p[0]))+','+fmt(Y(p[1]))).join(' ');
    const svg=svgEl('svg',{xmlns:NS,viewBox:'0 0 320 190','aria-label':'배치 후보 공간 개요'});
    svg.append(svgEl('rect',{x:0,y:0,width:320,height:190,fill:'#edf2f1'}));
    model.zones.forEach((z,i)=>svg.append(svgEl('polygon',{
      points:points(z.polygon),fill:palette[i%palette.length][0],stroke:'#859e9b','stroke-width':1.2
    })));
    for(const obstacle of model.site.obstacles||[]){
      svg.append(svgEl('polygon',{points:points(obstacle.polygon),fill:'#b18b7e',stroke:'#805a4c','stroke-width':1}));
    }
    for(const asset of model.assets||[]){
      svg.append(svgEl('rect',{x:fmt(X(asset.position[0])-Math.max(2,asset.dimensions_m[0]*scale/2)),
        y:fmt(Y(asset.position[1])-Math.max(2,asset.dimensions_m[1]*scale/2)),
        width:fmt(Math.max(4,asset.dimensions_m[0]*scale)),height:fmt(Math.max(4,asset.dimensions_m[1]*scale)),
        fill:'#294b4f',rx:1}));
    }
    svg.append(svgEl('polygon',{points:points(boundary),fill:'none',stroke:'#315857','stroke-width':2}));
    return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(new XMLSerializer().serializeToString(svg));
  }
  let thumbnailRequest=0;
  const originalRender=window.render;
  window.render=function(){
    originalRender();
    const currentPlan=plan,request=++thumbnailRequest;
    if(!currentPlan)return;
    for(const candidate of currentPlan.candidates){
      call('/api/general/candidates/'+encodeURIComponent(candidate.id)+'/data.json').then(model=>{
        if(plan!==currentPlan||request!==thumbnailRequest)return;
        const image=[...document.querySelectorAll('#candidates img[data-select]')].find(el=>el.dataset.select===candidate.id);
        if(image)image.src=candidateThumbnail(model);
      }).catch(()=>{}); // Keep existing preview if a read-only thumbnail request fails.
    }
  };
})();

/* ---- Feedback layer: skeleton while loading, toast after a save, shake on rejected input.
   Motion is never the only signal: each state also carries text and aria state, and
   prefers-reduced-motion disables the animations (see refinement.css). ---- */
(function(){
  const $=id=>document.getElementById(id);
  const skeleton=(lines,label)=>'<div class="skeleton" aria-busy="true"><span class="sr-only">'+label+'</span>'+
    lines.map(w=>'<span class="skeleton-bar" aria-hidden="true" style="width:'+w+'%"></span>').join('')+'</div>';
  window.exhibitSkeleton=skeleton;

  // Toast: one polite live region, auto-dismiss after 4 s, at most 3 visible.
  const region=document.createElement('div');
  region.className='toast-region';region.setAttribute('role','status');region.setAttribute('aria-live','polite');
  document.body.appendChild(region);
  function toast(text){
    const item=document.createElement('div');item.className='toast';
    item.innerHTML='<span class="toast-mark" aria-hidden="true"></span><span class="toast-text"></span><button type="button" class="toast-close" aria-label="알림 닫기">닫기</button>';
    item.querySelector('.toast-text').textContent=text;
    const close=()=>{item.classList.add('is-leaving');setTimeout(()=>item.remove(),180)};
    item.querySelector('.toast-close').addEventListener('click',close);
    region.appendChild(item);
    while(region.children.length>3)region.firstElementChild.remove();
    let timer=setTimeout(close,4000);
    item.addEventListener('mouseenter',()=>clearTimeout(timer));
    item.addEventListener('mouseleave',()=>{timer=setTimeout(close,2000)});
  }
  window.exhibitToast=toast;

  // Shake any control that becomes aria-invalid; restart the animation on each new rejection.
  function shake(el){
    if(!el)return;el.classList.remove('is-shaking');void el.offsetWidth;el.classList.add('is-shaking');
  }
  document.addEventListener('animationend',e=>{if(e.animationName==='input-shake')e.target.classList.remove('is-shaking')});
  new MutationObserver(list=>{for(const m of list)if(m.target.getAttribute('aria-invalid')==='true')shake(m.target)})
    .observe(document.body,{subtree:true,attributes:true,attributeFilter:['aria-invalid']});
  window.exhibitRejectInput=el=>{if(!el)return;if(el.getAttribute('aria-invalid')==='true')shake(el);else el.setAttribute('aria-invalid','true')};
  document.addEventListener('input',e=>{if(e.target.getAttribute?.('aria-invalid')==='true'&&e.target.id!=='editAssetX'&&e.target.id!=='editAssetY')e.target.removeAttribute('aria-invalid')});

  // Saves report through message(); successful save wording becomes a toast, rejected input shakes its field.
  const baseMessage=window.message;
  if(typeof baseMessage==='function')window.message=function(text,bad){
    baseMessage(text,bad);
    if(!bad&&/(반영|기록|저장)했습니다/.test(text))toast(String(text).split('. ')[0].replace(/\.$/,'')+'.');
    if(bad&&/JSON 구문 오류/.test(text))window.exhibitRejectInput($('program'));
  };
  const baseSaveBrief=window.saveWorkbenchBrief;
  if(typeof baseSaveBrief==='function')window.saveWorkbenchBrief=function(){
    let first=null;
    for(const id of ['briefGoal','briefAudience']){const el=$(id);if(el&&!el.value.trim()){window.exhibitRejectInput(el);first=first||el}}
    if(first)first.focus(); // focus the first rejected field (Web Interface Guidelines)
    const result=baseSaveBrief.apply(this,arguments);
    for(const id of ['briefGoal','briefAudience']){const el=$(id);if(el&&el.value.trim())el.removeAttribute('aria-invalid')}
    return result;
  };
  if($('saveBrief'))$('saveBrief').onclick=window.saveWorkbenchBrief;

  // Skeleton in the plan preview while a generation request is in flight.
  const baseBusy=window.busy;
  if(typeof baseBusy==='function')window.busy=function(on){
    baseBusy(on);
    const preview=$('preview');
    if(on&&preview)preview.innerHTML='<div class="skeleton skeleton-plan" aria-busy="true"><span class="sr-only">공간 제약과 동선을 계산하는 중…</span><span class="skeleton-block" aria-hidden="true"></span></div>';
  };
})();
