/* Mockup-only state switcher. Open any screen with ?state=<name>.
   [data-s="a b"]  visible only in those states ("default" when no ?state)
   [data-hs="a b"] hidden in those states. Not product code. */
(()=>{
  const q=new URLSearchParams(location.search),state=q.get('state')||'default';
  document.body.dataset.state=state;
  document.querySelectorAll('[data-s]').forEach(el=>{el.hidden=!el.dataset.s.split(' ').includes(state)});
  document.querySelectorAll('[data-hs]').forEach(el=>{if(el.dataset.hs.split(' ').includes(state))el.hidden=true});
  document.querySelectorAll('[data-shake]').forEach(el=>{if(el.dataset.shake.split(' ').includes(state))el.classList.add('x-shake')});
  document.querySelectorAll('[data-sel-in]').forEach(el=>{
    const on=el.dataset.selIn.split(' ').includes(state);
    if(el.hasAttribute('aria-selected'))el.setAttribute('aria-selected',String(on));
    if(el.hasAttribute('aria-pressed'))el.setAttribute('aria-pressed',String(on));
  });
  const stage=document.body.dataset.stage;
  document.querySelector('[data-close-toast]')?.addEventListener('click',event=>event.currentTarget.closest('.x-toast').hidden=true);
  if(stage==='deliver'&&state==='stale'){
    document.querySelectorAll('.d-acts button').forEach(button=>button.disabled=true);
    const open=document.querySelector('.d-acts a');
    open.removeAttribute('href');open.setAttribute('aria-disabled','true');
    open.classList.remove('primary');open.textContent='최신 후보 확인 필요';
  }
  document.querySelectorAll('svg clipPath[id]').forEach((clip,i)=>{
    const old=clip.id;
    clip.id=`mock-clip-${i}`;
    clip.ownerSVGElement.querySelectorAll('[clip-path]').forEach(el=>{
      if(el.getAttribute('clip-path')===`url(#${old})`)el.setAttribute('clip-path',`url(#${clip.id})`);
    });
  });
  if(stage==='spatial'){
    const states={
      '[aria-label="고급 설정"],[data-open-settings]':'settings',
      '.s-layers [data-sel-in="selected inputerror"]':'selected',
      '.s-insp [aria-label="속성 닫기"],.s-drawer [aria-label="닫기"]':'default',
      '.s-dock [data-sel-in="route"]':'route',
      '.s-dock [role="tab"]:first-child':'default'
    };
    const compare=document.getElementById('toggleCompare');
    compare.setAttribute('aria-pressed',String(state==='compare'));
    states['#toggleCompare']=state==='compare'?'default':'compare';
    Object.entries(states).forEach(([selector,to])=>document.querySelectorAll(selector).forEach(el=>{
      el.addEventListener('click',()=>location.search=to==='default'?'':'?state='+to);
    }));
    if(['empty','loading','error','stale'].includes(state)){
      document.querySelectorAll('.s-tool [data-cand],#toggleCompare,#applyChoice,#undoTool').forEach(el=>{el.disabled=true});
    }
    if(state==='loading')document.querySelector('.s-tool [data-s-ghost]').disabled=true;
    const bar=document.querySelector('.s-scale .bar');
    const scale=()=>{
      const svg=[...document.querySelectorAll('.s-layer svg.plan')].find(el=>el.checkVisibility());
      const site=svg?.querySelector('clipPath polygon');
      const factor=svg?.getScreenCTM()?.a;
      if(site&&factor)bar.style.width=`${site.getBBox().width*factor*2/9}px`; // fixture boundary is 9 m
    };
    new ResizeObserver(scale).observe(document.getElementById('preview'));
  }
  const m=document.documentElement;m.dataset.state=state;
  document.querySelector('[aria-invalid="true"]:not([hidden])')?.focus({preventScroll:true});
})();
