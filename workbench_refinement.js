/* Exhibit OS v0.9.2 — canvas-first UI and native vector spatial viewport.
   Keeps original geometries, validation, approvals and exports unchanged. */
(() => {
  'use strict';
  const NS='http://www.w3.org/2000/svg';
  const preview=document.querySelector('#preview'),mobile=matchMedia('(max-width:760px)');
  let currentSvg=null, currentVB={x:0,y:0,w:1000,h:640}, fitBox={x:0,y:0,w:1000,h:640}, drag=null;
  let resetFit,refreshLabels,pinObserver;
  mobile.addEventListener('change',()=>{
    // Relabel in place: preserve selection/focus and never resurrect a cleared/stale drawing.
    if(currentSvg?.isConnected){resetFit?.();refreshLabels?.();}
  });
  // Resolved from CSS tokens in drawingTheme(); no colour literal lives in the drawing code.
  const drawingInk={route:'',obstacleFill:'',obstacleStroke:'',asset:'',boundary:'',entry:'',exit:'',grid:'',sheet:''};
  const textMeasure=document.createElement('canvas').getContext('2d');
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
  const segmentDistance=(p,a,b)=>{
    const dx=b[0]-a[0],dy=b[1]-a[1];
    const t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1)));
    return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);
  };
  const polygonDistance=(p,points)=>Math.min(...points.map((a,i)=>segmentDistance(p,a,points[(i+1)%points.length])));
  const assetFootprint=asset=>{
    const [x,y]=asset.position,[w,h]=asset.dimensions_m,angle=toNum(asset.rotation_deg)*Math.PI/180;
    const c=Math.cos(angle),s=Math.sin(angle);
    return [[-w/2,-h/2],[w/2,-h/2],[w/2,h/2],[-w/2,h/2]].map(([dx,dy])=>[x+dx*c-dy*s,y+dx*s+dy*c]);
  };
  const zoneLabelPoint=(zone,assets,routeSegments,obstacles=[],pinRadius=0)=>{
    const points=zone.polygon,xs=points.map(p=>toNum(p[0])),ys=points.map(p=>toNum(p[1]));
    const left=Math.min(...xs),right=Math.max(...xs),bottom=Math.min(...ys),top=Math.max(...ys);
    const occupied=[...assets.map(assetFootprint),...obstacles.map(o=>o.polygon)];
    let best={p:points[0],clearance:0,score:-Infinity};
    // Reserve a clear text area inside the actual polygon, away from routes and rotated footprints.
    for(let ix=0;ix<=24;ix++)for(let iy=0;iy<=24;iy++){
      const p=[left+(right-left)*(ix+.5)/25,bottom+(top-bottom)*(iy+.5)/25];
      if(!insidePolygon(p,points))continue;
      const edgeClearance=polygonDistance(p,points);
      const routeClearance=routeSegments.length?Math.min(...routeSegments.map(([a,b])=>segmentDistance(p,a,b))):Infinity;
      const objectClearance=occupied.length?Math.min(...occupied.map(poly=>insidePolygon(p,poly)?0:polygonDistance(p,poly))):Infinity;
      const pinClearance=pinRadius&&assets.length?Math.min(...assets.map(a=>Math.hypot(a.position[0]-p[0],a.position[1]-p[1])-pinRadius)):Infinity;
      const clearance=Math.max(0,Math.min(edgeClearance,routeClearance,objectClearance,pinClearance));
      const score=clearance-Math.hypot(p[0]-(left+right)/2,p[1]-(bottom+top)/2)*.0001;
      if(score>best.score)best={p,clearance,score};
    }
    return best;
  };
  const svgEl=(tag,attrs,text)=>{
    const e=document.createElementNS(NS,tag);
    for(const [key,value] of Object.entries(attrs||{}))e.setAttribute(key,String(value));
    if(text!==undefined)e.textContent=String(text);
    return e;
  };
  function drawingTheme(planSheet=false){
    const bodyStyle=getComputedStyle(document.body),token=name=>bodyStyle.getPropertyValue('--'+name).trim();
    const theme={ink:token('color-ink'),muted:token('color-muted'),surface:token('color-surface'),sheet:token('color-sheet'),planPaper:token('plan-paper'),heroFill:token('color-experience-hero'),font:token('font-ui'),zones:{}};
    Object.assign(drawingInk,{route:theme.ink,obstacleFill:token('color-line-strong'),obstacleStroke:token('color-subtle'),asset:theme.ink,boundary:theme.ink,
      entry:token('color-success'),exit:token('color-focus'),grid:token('color-grid'),sheet:theme.sheet});
    // Resolve the existing CSS role palette before serializing an SVG image: document CSS
    // does not cross the image boundary. No second color system is introduced here.
    const probe=svgEl('svg',{class:planSheet?'spatial-drawing plan-palette':'spatial-drawing',style:'display:none','aria-hidden':'true'});
    for(const role of ['entry','core','closing','other'])probe.append(svgEl('polygon',{class:'sheet-zone','data-zone-role':role}));
    document.body.append(probe);
    for(const polygon of probe.children){
      const style=getComputedStyle(polygon);
      theme.zones[polygon.dataset.zoneRole]={fill:style.fill,stroke:style.stroke,dash:style.strokeDasharray};
    }
    probe.remove();
    return theme;
  }
  let patternNumber=0;
  function markAccess(svg,zone,points,theme){
    if(!['partner','operational'].includes(zone.role))return;
    let hatch=svg.querySelector('pattern.plan-access');
    if(!hatch){
      hatch=svgEl('pattern',{class:'plan-access',id:'plan-access-'+(++patternNumber),width:7,height:7,patternUnits:'userSpaceOnUse'});
      hatch.append(svgEl('path',{d:'M-1 1L1 -1 M0 7L7 0 M6 8L8 6',stroke:theme.muted,opacity:.28,'stroke-width':1}));
      const defs=svgEl('defs');defs.append(hatch);svg.append(defs);
    }
    const overlay=svgEl('g',{'data-access-role':zone.role,'pointer-events':'none'});
    overlay.append(svgEl('title',{},zoneAccessLabel(zone)),svgEl('polygon',{points,fill:'url(#'+hatch.id+')'}));
    svg.append(overlay);
  }
  function dimensionLines(svg,model,X,Y,theme){
    if(model.site.status!=='assumed_not_surveyed'||model.geometry_unit!=='m')return;
    const xs=model.site.boundary.map(p=>p[0]),ys=model.site.boundary.map(p=>p[1]);
    const left=Math.min(...xs),right=Math.max(...xs),top=Math.max(...ys),bottom=Math.min(...ys);
    const l=X(left),r=X(right),t=Y(top),b=Y(bottom),x=Math.max(18,l-94),y=t-28;
    const g=svgEl('g',{class:'plan-dimensions','aria-label':'가정 외곽 치수 · 실측 아님','pointer-events':'none'});
    g.append(svgEl('path',{d:`M${l} ${y-5}v10m0 -5H${r}m0 -5v10 M${x-5} ${t}h10m-5 0V${b}m-5 0h10`,
      fill:'none',stroke:theme.muted,'stroke-width':1}));
    const text={'text-anchor':'middle','font-family':'Consolas, monospace','font-size':13,fill:theme.muted};
    g.append(svgEl('text',{...text,x:(l+r)/2,y:y-5},fmt((right-left)*1000)+' mm'),
      svgEl('text',{...text,transform:`translate(${x-5} ${t+(b-t)*.25}) rotate(-90)`},fmt((top-bottom)*1000)+' mm'));
    svg.append(g);
  }
  function addZoneLabel(svg,zone,model,segments,project,theme,{fontSize=18,showMeta=true,pinRadius=0,labelText}={}){
    const {X,Y,scale}=project,{p:[px,py],clearance}=zoneLabelPoint(zone,model.assets||[],segments,model.site.obstacles||[],pinRadius/scale);
    const room=Math.max(0,clearance*scale-5),name=String(labelText??(zone.name||zone.id)),fullName=String(zone.name||zone.id),lineHeight=fontSize*1.2;
    textMeasure.font='700 '+fontSize+'px '+theme.font;
    const width=text=>textMeasure.measureText(text).width;
    const lineWidth=halfHeight=>Math.max(fontSize,2*Math.sqrt(Math.max(0,room*room-halfHeight*halfHeight)));
    let lines=[name];
    if(lineWidth(lineHeight)<fontSize*2.5){
      lines=[zone.id];
    }else if(width(name)>lineWidth(fontSize*.6)){
      const limit=lineWidth(lineHeight),words=name.trim().split(/\s+/);
      const splits=words.slice(1).map((_,i)=>[words.slice(0,i+1).join(' '),words.slice(i+1).join(' ')]);
      lines=splits.find(pair=>pair.every(line=>width(line)<=limit))||[zone.id];
    }
    const area=Number(zone.intended_area_m2),hasArea=Number.isFinite(area)&&zone.intended_area_m2!=null;
    const meta=[zone.name?zone.id:'',hasArea?fmt(area)+' m²':''].filter(Boolean).join(' · '),metaSize=fontSize*.68;
    textMeasure.font='400 '+metaSize+'px '+theme.font;
    const blockHeight=lines.length*lineHeight+(showMeta&&meta?metaSize+7:0);
    const maxWidth=Math.max(...lines.map(line=>{textMeasure.font='700 '+fontSize+'px '+theme.font;return width(line)}));
    textMeasure.font='400 '+metaSize+'px '+theme.font;
    const withMeta=showMeta&&meta&&Math.hypot(Math.max(maxWidth,width(meta))/2,blockHeight/2)<room;
    const totalHeight=lines.length*lineHeight+(withMeta?metaSize+7:0),cy=Y(py),x=fmt(X(px));
    const label=svgEl('g',{class:'zone-label','data-zone-id':zone.id,'aria-label':zone.id+' '+fullName});
    label.append(svgEl('title',{},zone.id+' · '+fullName+(hasArea?' · '+fmt(area)+' m²':'')));
    const nameText=svgEl('text',{class:'zone-label-id zone-label-name',x,'text-anchor':'middle',fill:theme.ink,
      'font-family':theme.font,'font-size':fontSize,'font-weight':700});
    lines.forEach((line,i)=>nameText.append(svgEl('tspan',{x,y:fmt(cy-totalHeight/2+fontSize+i*lineHeight)},line)));
    label.append(nameText);
    if(withMeta)label.append(svgEl('text',{class:'zone-label-detail',x,y:fmt(cy+totalHeight/2-2),'text-anchor':'middle',
      fill:theme.muted,'font-family':theme.font,'font-size':metaSize},meta));
    svg.append(label);
  }
  function setVB(box){
    currentVB={...box};
    if(currentSvg){currentSvg.setAttribute('viewBox',[fmt(box.x),fmt(box.y),fmt(box.w),fmt(box.h)].join(' '));sizePins()}
  }
  function sizePins(){
    const matrix=currentSvg?.getScreenCTM();
    if(!matrix||!currentSvg.getBoundingClientRect().width)return;
    const scale=Math.hypot(matrix.a,matrix.b),pins=[...currentSvg.querySelectorAll('.asset-pin')];
    if(!scale)return;
    for(const pin of pins){
      const x=+pin.dataset.pinX,y=+pin.dataset.pinY;
      const distance=Math.min(Infinity,...pins.filter(other=>other!==pin).map(other=>Math.hypot(x-other.dataset.pinX,y-other.dataset.pinY)*scale));
      // Keep neighbouring hit areas separate; the layer list remains an exact alternative for dense plans.
      const hit=Math.max(0,Math.min(22,(distance-2)/2)),radius=Math.min(14,hit);
      pin.querySelector('.asset-hit').setAttribute('r',hit/scale);
      pin.querySelector('.asset-dot').setAttribute('r',radius/scale);
      pin.querySelector('.asset-dot').setAttribute('stroke-width',2/scale);
      const text=pin.querySelector('text');text.setAttribute('font-size',Math.min(12,radius)/scale);text.setAttribute('y',y+Math.min(4.3,radius/3)/scale);
    }
    // The read-only canvas badges must not cover a portal callout.
    const overlay=currentSvg.parentElement?.querySelector('.canvas-overlay');
    if(overlay){
      const labels=[...currentSvg.querySelectorAll('.portal-label,.zone-label,.asset-dot')].map(e=>e.getBoundingClientRect());
      let free=false;
      const corners=[['12px','auto','auto','12px'],['auto','12px','auto','12px'],['12px','auto','12px','auto'],['auto','12px','12px','auto']];
      for(const [left,right,top,bottom] of corners){
        Object.assign(overlay.style,{left,right,top,bottom});
        const r=overlay.getBoundingClientRect();
        if(!labels.some(b=>r.left<b.right+4&&r.right>b.left-4&&r.top<b.bottom+4&&r.bottom>b.top-4)){free=true;break;}
      }
      // Counts and approval state remain available in the adjacent sheet/inspector.
      overlay.style.visibility=free?'visible':'hidden';
    }
  }
  function zoom(factor){
    if(!currentSvg)return;
    const q=currentVB,nw=Math.max(160,Math.min(2000,q.w/factor)),nh=Math.max(102.4,Math.min(1280,q.h/factor));
    setVB({x:q.x+(q.w-nw)/2,y:q.y+(q.h-nh)/2,w:nw,h:nh});
  }
  document.querySelector('#canvasZoomIn').onclick=()=>zoom(1.3);
  document.querySelector('#canvasZoomOut').onclick=()=>zoom(1/1.3);
  document.querySelector('#canvasFit').onclick=()=>setVB(fitBox);
  for(const button of document.querySelectorAll('[data-canvas-pan]'))button.onclick=()=>{
    if(!currentSvg?.isConnected||!assetModel)return;
    const [x,y]=button.dataset.canvasPan.split(',').map(Number);
    setVB({...currentVB,x:currentVB.x+x*currentVB.w*.2,y:currentVB.y+y*currentVB.h*.2});
  };

  function render(model){
    const bounds=model.site.boundary;
    if(!bounds?.length)return;
    const theme=drawingTheme(true);
    const xs=bounds.map(p=>toNum(p[0])),ys=bounds.map(p=>toNum(p[1]));
    const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
    const WORLD_W=1000,WORLD_H=640,fitW=850,fitH=520;
    const scale=Math.min(fitW/Math.max(.01,x1-x0),fitH/Math.max(.01,y1-y0));
    const cx=(x0+x1)/2,cy=(y0+y1)/2;
    const X=x=>WORLD_W/2+(toNum(x)-cx)*scale;
    const Y=y=>WORLD_H/2-(toNum(y)-cy)*scale;
    const path=points=>points.map(p=>fmt(X(p[0]))+','+fmt(Y(p[1]))).join(' ');
    const frame=document.createElement('div');frame.className='canvas-frame';
    frame.setAttribute('aria-label','입력 공간 기반 전시 배치도');
    const svg=svgEl('svg',{class:'spatial-drawing',viewBox:'0 0 1000 640',role:'group','aria-label':'전시 구역, 동선과 전시품 위치를 표시한 배치도'});
    currentSvg=svg;
    const defs=svgEl('defs');
    const pattern=svgEl('pattern',{id:'workbench-grid',width:28,height:28,patternUnits:'userSpaceOnUse'});
    pattern.append(svgEl('path',{d:'M 28 0 L 0 0 0 28',fill:'none',stroke:drawingInk.grid,'stroke-width':'.6'}));
    defs.append(pattern);svg.append(defs);
    svg.append(svgEl('rect',{x:0,y:0,width:WORLD_W,height:WORLD_H,fill:theme.planPaper}));
    svg.append(svgEl('rect',{x:0,y:0,width:WORLD_W,height:WORLD_H,fill:'url(#workbench-grid)'}));

    dimensionLines(svg,model,X,Y,theme);
    // Paint all zone polygons first: later polygons must never cover an earlier label.
    for(let i=0;i<model.zones.length;i++){
      const zone=model.zones[i],role=zoneRole(zone),colors=theme.zones[role];
      svg.append(svgEl('polygon',{class:'sheet-zone','data-zone-role':role,'data-zone-id':zone.id,points:path(zone.polygon),
        fill:colors.fill,stroke:colors.stroke,'stroke-dasharray':colors.dash,'stroke-width':2,'stroke-linejoin':'round'}));
    }
    for(const zone of model.zones)markAccess(svg,zone,path(zone.polygon),theme);
    // Routes stay geometrically faithful to the existing graph.
    const positions=new Map(model.circulation.nodes.map(n=>[n.id,n.point]));
    for(const edge of model.circulation.edges){
      const a=positions.get(edge.from),b=positions.get(edge.to);if(!a||!b)continue;
      svg.append(svgEl('line',{x1:fmt(X(a[0])),y1:fmt(Y(a[1])),x2:fmt(X(b[0])),y2:fmt(Y(b[1])),
        stroke:drawingInk.route,'stroke-width':2.6,'stroke-linecap':'round','stroke-dasharray':'9 6',opacity:.85}));
    }
    for(const obstacle of model.site.obstacles||[]){
      svg.append(svgEl('polygon',{points:path(obstacle.polygon),fill:drawingInk.obstacleFill,stroke:drawingInk.obstacleStroke,'stroke-width':1.5}));
    }
    // Exhibit footprints are selectable; editing still goes through the server geometry validator.
    const numbers=entityDisplayNumbers(model);
    for(const asset of model.assets){
      const w=toNum(asset.dimensions_m[0]),h=toNum(asset.dimensions_m[1]);
      const ax=X(asset.position[0]),ay=Y(asset.position[1]);
      const rect=svgEl('rect',{class:'asset-footprint','data-asset-id':asset.id,x:fmt(ax-w*scale/2),y:fmt(ay-h*scale/2),
        width:fmt(w*scale),height:fmt(h*scale),rx:3,fill:drawingInk.asset,stroke:theme.surface,'stroke-width':2,
        transform:'rotate('+(-toNum(asset.rotation_deg))+' '+fmt(ax)+' '+fmt(ay)+')'});
      svg.append(rect);
      const pin=svgEl('g',{class:'asset-pin',role:'button',tabindex:0,'aria-label':'전시품 '+asset.id+' 선택',
        'aria-pressed':String(asset.id===assetSelected),'data-asset':asset.id,'data-pin-x':ax,'data-pin-y':ay,style:'cursor:pointer'});
      pin.append(svgEl('title',{},'전시품 '+asset.id+' · '+(asset.name||asset.title||asset.zone_id)+' · X '+fmt(asset.position[0])+'m / Y '+fmt(asset.position[1])+'m'));
      pin.append(svgEl('circle',{class:'asset-hit',cx:fmt(ax),cy:fmt(ay),r:22,fill:'transparent',opacity:0,'pointer-events':'all'}));
      pin.append(svgEl('circle',{class:'asset-dot',cx:fmt(ax),cy:fmt(ay),r:14,fill:drawingInk.asset,stroke:theme.surface,'stroke-width':2}));
      pin.append(svgEl('text',{x:fmt(ax),y:fmt(ay+4.3),fill:theme.surface,'font-size':11,
        'font-weight':750,'text-anchor':'middle','pointer-events':'none'},numbers.get(asset)));
      pin.addEventListener('click',()=>selectWorkbenchAsset(asset.id,pin));
      pin.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();pin.dispatchEvent(new MouseEvent('click',{bubbles:true}))}});
      svg.append(pin);
    }
    svg.append(svgEl('polygon',{points:path(bounds),fill:'none',stroke:drawingInk.boundary,'stroke-width':1.8,'stroke-linejoin':'round'}));
    // Portal markers retain their model coordinates. Pack their two-line callouts
    // outside the nearest drawing edge, not into a shared left/right position.
    const portalBoxes=[],sheet={l:X(x0),r:X(x1),t:Y(y1),b:Y(y0)};
    const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
    const overlaps=(a,b)=>a.l<b.r+5&&a.r>b.l-5&&a.t<b.b+5&&a.b>b.t-5;
    function portalCallout(px,py,label,status){
      textMeasure.font='16px '+theme.font;
      const labelWidth=textMeasure.measureText(label).width;
      textMeasure.font='13px '+theme.font;
      const w=Math.ceil(Math.max(labelWidth,textMeasure.measureText(status).width))+8,h=39;
      const sides=[['left',Math.abs(px-sheet.l)],['right',Math.abs(px-sheet.r)],['top',Math.abs(py-sheet.t)],['bottom',Math.abs(py-sheet.b)]].sort((a,b)=>a[1]-b[1]);
      for(const [side] of sides){
        const horizontal=side==='top'||side==='bottom';
        for(let step=0;step<=90;step++){
          const shift=step===0?0:Math.ceil(step/2)*12*(step%2?1:-1);
          const x=horizontal?clamp(px-w/2+shift,4,WORLD_W-w-4):side==='left'?sheet.l-12-w:sheet.r+12;
          const y=horizontal?(side==='top'?sheet.t-12-h:sheet.b+12):clamp(py-h/2+shift,4,WORLD_H-h-4);
          const box={l:x,r:x+w,t:y,b:y+h};
          if(box.l<4||box.r>WORLD_W-4||box.t<4||box.b>WORLD_H-4)continue;
          const tx=horizontal?x+w/2:side==='left'?x+w-4:x+4;
          const ty=y+16,anchor=horizontal?'middle':side==='left'?'end':'start';
          const leadX=side==='left'?box.r:side==='right'?box.l:tx;
          const leadY=side==='top'?box.b:side==='bottom'?box.t:y+h/2;
          const result={box,tx,ty,anchor,leadX,leadY};
          if(!portalBoxes.some(other=>overlaps(box,other)))return result;
        }
      }
      // Unusually dense inputs still retain the marker title and route state.
      return null;
    }
    for(const [key,label,color] of [['entrances','입구',drawingInk.entry],['exits','출구',drawingInk.exit]]){
      for(const [index,portal] of (model.site[key]||[]).entries()){
        const state=routeMarkerState(model,key,portal,index),used=state==='used';
        const marker=svgEl('g',{'data-portal-id':portalId(portal,key,index),'data-route-state':state});
        const status=used?'경로망 반영':state==='unused'?'미계산':'연결 미확인';
        const px=X(portal.point[0]),py=Y(portal.point[1]),ink=used?color:theme.muted;
        marker.append(svgEl('title',{},label+' · '+portalId(portal,key,index)+' · '+status));
        const placement=portalCallout(px,py,label,status);
        if(placement){
          const {box,tx,ty,anchor,leadX,leadY}=placement;
          portalBoxes.push(box);
          marker.append(svgEl('line',{x1:px,y1:py,x2:leadX,y2:leadY,stroke:ink,'stroke-width':1}));
          const text=svgEl('text',{class:'portal-label',x:tx,y:ty,'text-anchor':anchor,'font-family':theme.font,fill:ink,'font-size':16,'pointer-events':'none'});
          text.append(svgEl('tspan',{x:tx},label),svgEl('tspan',{x:tx,dy:17,'font-size':13},status));marker.append(text);
        }
        marker.append(svgEl('circle',{cx:fmt(px),cy:fmt(py),r:7,fill:used?color:theme.surface,stroke:used?theme.surface:theme.muted,'stroke-width':2.5,'stroke-dasharray':used?'none':'3 2'}));
        svg.append(marker);
      }
    }
    // Names are the primary label; IDs and measured model values remain in the detail/title.
    const segments=model.circulation.edges.map(edge=>[positions.get(edge.from),positions.get(edge.to)]).filter(pair=>pair[0]&&pair[1]);
    refreshLabels=()=>{
      svg.querySelectorAll('.zone-label').forEach(label=>label.remove());
      for(const zone of model.zones)addZoneLabel(svg,zone,model,segments,{X,Y,scale},theme,{fontSize:mobile.matches?28:18,showMeta:!mobile.matches,pinRadius:mobile.matches?40:18});
    };
    refreshLabels();
    svg.dataset.unitsPerMeter=scale;
    svg.dataset.scaleMeters=Math.min(1,Math.max(x1-x0,y1-y0)/4);
    frame.append(svg);
    const foot=document.createElement('div');foot.className='canvas-overlay';
    foot.innerHTML='<span>'+model.zones.length+'개 존</span><span>'+model.assets.length+'개 전시품</span><span>미승인 배치안</span>';
    frame.append(foot);
    preview.replaceChildren(frame);
    pinObserver?.disconnect();
    pinObserver=new ResizeObserver(sizePins);pinObserver.observe(svg);
    const selector=document.querySelector('#editAssetId');
    selector.replaceChildren(...model.assets.map(asset=>{
      const option=document.createElement('option');option.value=asset.id;option.textContent=asset.id+' · '+asset.zone_id;return option;
    }));
    resetFit=()=>{const l=Math.min(X(x0)-48,...portalBoxes.map(b=>b.l-8)),r=Math.max(X(x1)+48,...portalBoxes.map(b=>b.r+8)),t=Math.min(Y(y1)-48,...portalBoxes.map(b=>b.t-8)),b=Math.max(Y(y0)+48,...portalBoxes.map(b=>b.b+8));fitBox=mobile.matches?{x:l,y:t,w:r-l,h:b-t}:{x:0,y:0,w:WORLD_W,h:WORLD_H};setVB(fitBox)};
    resetFit();
    svg.addEventListener('wheel',ev=>{if(!ev.ctrlKey&&!ev.metaKey)return;ev.preventDefault();zoom(ev.deltaY<0?1.12:1/1.12)},{passive:false});
    svg.addEventListener('pointerdown',ev=>{
      if(ev.pointerType==='touch'||ev.button!==0||ev.target.closest('.asset-pin'))return;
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
  // Thumbnails interpret the same validated candidate JSON as the large spatial canvas.
  function candidateThumbnail(model,options={}){
    const boundary=model.site.boundary,detail=Boolean(options.detail);
    const cover=detail&&options.zoneLabels==='id'&&!options.compact;
    const comparison=options.comparison===true;
    const theme=drawingTheme(cover||comparison);
    const width=comparison?400:cover?680:Math.max(120,toNum(options.width)||320),height=comparison?240:cover?476:Math.max(96,toNum(options.height)||190);
    const xs=boundary.map(p=>toNum(p[0])),ys=boundary.map(p=>toNum(p[1]));
    const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
    const padding=comparison?14:cover?52:options.compact?4:detail?14:18;
    const scale=Math.min((width-padding*2)/Math.max(.01,x1-x0),(height-padding*2)/Math.max(.01,y1-y0));
    const X=x=>width/2+(toNum(x)-(x0+x1)/2)*scale,Y=y=>height/2-(toNum(y)-(y0+y1)/2)*scale;
    const points=vertices=>vertices.map(p=>fmt(X(p[0]))+','+fmt(Y(p[1]))).join(' ');
    const svg=svgEl('svg',{xmlns:NS,width,height,viewBox:'0 0 '+width+' '+height,preserveAspectRatio:'xMidYMid meet',role:'img','aria-label':'실제 후보 데이터의 전시 구역·동선·전시품 배치'});
    if(cover&&!comparison)dimensionLines(svg,model,X,Y,theme);
    // Transparent paper: the hosting preview owns the neutral background.
    for(const zone of model.zones){
      const role=zoneRole(zone),colors=theme.zones[role];
      svg.append(svgEl('polygon',{'data-zone-id':zone.id,'data-zone-role':role,points:points(zone.polygon),
        fill:zone.id===options.heroId?theme.heroFill:colors.fill,stroke:colors.stroke,'stroke-dasharray':colors.dash,'stroke-width':detail?1.2:1,'stroke-linejoin':'round'}));
    }
    if(cover)for(const zone of model.zones)markAccess(svg,zone,points(zone.polygon),theme);
    const nodes=new Map((model.circulation?.nodes||[]).map(n=>[n.id,n.point])),segments=[];
    const itinerary=options.routeIds?new Set(options.routeIds):null;
    for(const edge of model.circulation?.edges||[]){
      const a=nodes.get(edge.from),b=nodes.get(edge.to);
      if(!a||!b)continue;
      segments.push([a,b]);
      if(itinerary&&!itinerary.has(edge.id))continue;
      svg.append(svgEl('line',{x1:fmt(X(a[0])),y1:fmt(Y(a[1])),x2:fmt(X(b[0])),y2:fmt(Y(b[1])),
        stroke:itinerary?'#494037':drawingInk.route,'stroke-width':itinerary?2.6:detail?2:1.6,'stroke-linecap':'round','stroke-dasharray':detail?'6 4':'4 3',opacity:.85}));
    }
    for(const obstacle of model.site.obstacles||[]){
      svg.append(svgEl('polygon',{points:points(obstacle.polygon),fill:drawingInk.obstacleFill,stroke:drawingInk.obstacleStroke,'stroke-width':1}));
    }
    const numbers=cover||comparison?entityDisplayNumbers(model):null;
    for(const asset of model.assets||[]){
      const w=toNum(asset.dimensions_m[0])*scale,h=toNum(asset.dimensions_m[1])*scale,ax=X(asset.position[0]),ay=Y(asset.position[1]);
      svg.append(svgEl('rect',{'data-asset-id':asset.id,x:fmt(ax-w/2),y:fmt(ay-h/2),width:fmt(w),height:fmt(h),
        transform:'rotate('+(-toNum(asset.rotation_deg))+' '+fmt(ax)+' '+fmt(ay)+')',fill:drawingInk.asset,stroke:theme.surface,'stroke-width':.6}));
      if(numbers){
        if(Math.min(w,h)<22)svg.append(svgEl('circle',{cx:ax,cy:ay,r:cover?11:9,fill:theme.ink,stroke:theme.surface,'stroke-width':1}));
        svg.append(svgEl('text',{x:ax,y:ay,'dominant-baseline':'central','text-anchor':'middle',fill:theme.surface,'font-size':cover?15:12,'font-weight':650,'font-family':theme.font},numbers.get(asset)));
      }
    }
    svg.append(svgEl('polygon',{points:points(boundary),fill:'none',stroke:drawingInk.boundary,'stroke-width':detail?2:1.6,'stroke-linejoin':'round'}));
    for(const [key,label,color] of [['entrances','입구',drawingInk.entry],['exits','출구',drawingInk.exit]]){
      for(const [index,portal] of (model.site[key]||[]).entries()){
        const x=X(portal.point[0]),y=Y(portal.point[1]);
        const state=routeMarkerState(model,key,portal,index),used=state==='used',status=used?'반영':state==='unused'?'미계산':'미확인';
        const marker=svgEl('g',{'data-portal':key,'data-route-state':state});
        marker.append(svgEl('title',{},label+' · '+portalId(portal,key,index)+' · '+status));
        marker.append(svgEl('circle',{cx:fmt(x),cy:fmt(y),r:detail?4.5:3.2,fill:used?color:theme.surface,stroke:used?theme.surface:theme.muted,'stroke-width':1.6,'stroke-dasharray':used?'none':'2 1'}));
        if(detail&&!options.compact&&!comparison)marker.append(svgEl('text',{x:fmt(x+(x<width/2?8:-8)),y:fmt(y+(y<height/2?16:-8)),
          'text-anchor':x<width/2?'start':'end','font-family':theme.font,'font-size':11,'font-weight':600,
          fill:used?color:theme.muted,'paint-order':'stroke',stroke:theme.surface,'stroke-width':3},label+' · '+status));
        svg.append(marker);
      }
    }
    if(detail)for(const zone of model.zones)addZoneLabel(svg,zone,model,segments,{X,Y,scale},theme,{fontSize:comparison?12:cover?16:13,showMeta:cover&&!comparison,labelText:comparison?zone.id:!cover&&options.zoneLabels==='id'?zone.id:undefined});
    const markup=new XMLSerializer().serializeToString(svg);
    return options.inline?markup:'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(markup);
  }
  window.candidateThumbnail=candidateThumbnail;
})();

/* ---- Feedback layer: skeleton while loading, toast after a save, shake on rejected input.
   Motion is never the only signal: each state also carries text and aria state, and
   prefers-reduced-motion disables the animations (see refinement.css). ---- */
(function(){
  const $=id=>document.getElementById(id);

  // Toast: one polite live region, auto-dismiss after 4 s, at most 3 visible.
  const region=document.createElement('div');
  region.className='toast-region';region.setAttribute('role','status');region.setAttribute('aria-live','polite');
  document.body.appendChild(region);
  function toast(text,scope='input'){
    // A newer save replaces an older acknowledgement for the same task.
    // Preserve a notification whose close button currently owns keyboard focus.
    for(const previous of [...region.children])if(previous.dataset.scope===scope&&!previous.matches(':focus-within'))previous.remove();
    const item=document.createElement('div');item.className='toast';
    item.dataset.scope=scope;
    item.innerHTML='<span class="toast-mark" aria-hidden="true"></span><span class="toast-text"></span><button type="button" class="toast-close" aria-label="알림 닫기">닫기</button>';
    item.querySelector('.toast-text').textContent=text;
    let timer;
    const close=()=>{clearTimeout(timer);item.classList.add('is-leaving');setTimeout(()=>item.remove(),180)};
    item.querySelector('.toast-close').addEventListener('click',close);
    region.appendChild(item);
    while(region.children.length>3)region.firstElementChild.remove();
    region.scrollTop=region.scrollHeight;
    const resume=()=>{clearTimeout(timer);if(!item.matches(':hover,:focus-within'))timer=setTimeout(close,4000)};
    resume();
    item.addEventListener('mouseenter',()=>clearTimeout(timer));item.addEventListener('focusin',()=>clearTimeout(timer));
    item.addEventListener('mouseleave',resume);item.addEventListener('focusout',()=>setTimeout(resume,0));
  }
  window.exhibitToast=toast;
  window.exhibitClearToasts=scope=>{
    for(const item of [...region.children])if(item.dataset.scope===scope)item.remove();
  };

  // Shake any control that becomes aria-invalid; restart the animation on each new rejection.
  function shake(el){
    if(!el)return;el.classList.remove('is-shaking');void el.offsetWidth;el.classList.add('is-shaking');
  }
  document.addEventListener('animationend',e=>{if(e.animationName==='input-shake')e.target.classList.remove('is-shaking')});
  new MutationObserver(list=>{for(const m of list)if(m.target.getAttribute('aria-invalid')==='true')shake(m.target)})
    .observe(document.body,{subtree:true,attributes:true,attributeFilter:['aria-invalid']});
  window.exhibitRejectInput=el=>{if(!el)return;if(el.getAttribute('aria-invalid')==='true')shake(el);else el.setAttribute('aria-invalid','true')};
})();
/* Move the existing controls together with their keyboard and disclosure behavior. */
(() => {
  const desktop=matchMedia('(min-width:1101px)');
  const work=document.querySelector('.project-work'), flow=document.querySelector('.cover-flow');
  const layout=document.querySelector('.project-main-grid'), lead=layout.querySelector('.project-lead');
  const heading=lead.querySelector('.project-heading'),sheet=layout.querySelector('.project-sheet');
  const details=sheetBlock().querySelector('details'), cells=details.querySelector('.sheet-titleblock');
  function arrange(){
    flow.open=desktop.matches;
    if(desktop.matches){
      layout.before(heading);
      layout.prepend(sheet);
      lead.append(flow,work);
      details.before(cells);
    }else{
      layout.prepend(lead);
      lead.prepend(heading);
      lead.append(work);
      layout.after(flow);
      details.querySelector('summary').after(cells);
    }
  }
  desktop.addEventListener('change',arrange);
  arrange();
})();
