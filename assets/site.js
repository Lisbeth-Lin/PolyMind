'use strict';
(()=>{
const steps=[["独立研究","三位专家分别分析自研、采购及实施可行性，不提前共享观点。",[0,1,2],"收集独立观点","Initial opinions × 3"],["争议识别","主持人归纳交付周期、首年总成本、数据安全与长期维护四项争议。",[],"识别四项争议","Issue list × 4"],["动态调度","围绕成本与安全，调度方案、质疑及执行专家核查报价、权限与团队容量。",[0,1,2],"委派任务","Dynamic panel"],["多轮审议","对比自研与采购后提出混合方案；保留供应商报价、数据流向等证据缺口。",[0,1,2],"修订候选","Plan draft V1"],["用户干预","用户确认 60 万首年预算、12 周上线、敏感数据不得未经授权出域。",[],"更新约束","Context V1"],["决策报告","先过滤不满足硬约束的方案，再比较可行候选；条件推荐混合方案进入 POC。",[],"综合评价","Conditional report"]];
const views=[["DELIBERATION","每个观点都有位置。","围绕企业 AI 建设，比较自研、采购与混合建设的优劣。",[["PROPOSER","自研提升自主性，采购可能缩短交付。"],["SKEPTIC","报价、权限隔离与退出机制尚未核实。"],["PRAGMATIST","提出混合方案，先验证再投入。"]],"Round 01","动态专家组 · 模拟审议"],["EVIDENCE","结论必须可以追溯。","区分示例需求、核查清单与尚未获得的证据。",[["S-01","虚构业务需求及预算、周期、安全约束。"],["S-02","虚构供应商尽调清单（待验证）。"],["GAP","真实报价、数据流向、POC 结果均待补充。"]],"02 sources","合成材料 · 非真实供应商数据"],["VERSIONS","每次修订都保留记录。","从二选一扩展为三条建设路线，保留修订依据。",[["V0","A 自研；B 采购成熟解决方案。"],["V1","新增 C 混合方案：采购基础能力，自研业务层。"],["NEXT","核验硬约束、首年总成本与验收指标。"]],"Draft V1","版本记录示意"],["TRACE","运行过程可被检查。","展示议题调度、用户约束更新和方案修订的模拟记录。",[["EVENT","panel.assigned · 成本与安全议题"],["COMMAND","update_decision_contract · 确认预算与安全约束"],["VERSION","Draft V0 → V1 · 新增混合方案"]],"Trace","合成事件 · 非真实运行"],["REPORT","保留不确定性。","对三条建设路线进行条件评价，不把未知成本或安全能力当作已验证事实。",[["A / B","自研：团队与周期待验证；采购：权限与成本待验证。"],["C","混合建设：条件推荐进入 POC，不代表已通过验收。"],["NEXT","核实报价、权限、质量及交付计划；失败则重新选型。"]],"Conditional","合成报告示意"]];
const $=id=>document.getElementById(id);let step=0,view=0;function setStep(i){step=i;const s=steps[i];$('step-number').textContent='STEP 0'+(i+1)+' / 06';$('step-title').textContent=s[0];$('step-text').textContent=s[1];$('mod-label').textContent=s[3];$('step-output').textContent=s[4];document.querySelectorAll('[data-step]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.step)===i)));document.querySelectorAll('[data-agent]').forEach(b=>{const on=s[2].includes(Number(b.dataset.agent));b.classList.toggle('active',on);b.querySelector('small').textContent=on?'ACTIVE':'STANDBY'});$('step-prev').disabled=i===0;$('step-next').textContent=i===5?'重新开始 ↻':'下一步 →'}
function setView(i){view=i;const v=views[i];$('feature-kicker').textContent='VIEW 0'+(i+1)+' / '+v[0];$('feature-title').textContent=v[1];$('feature-text').textContent=v[2];$('feature-stat').textContent=v[4];$('feature-detail').textContent=v[5];const wrap=$('feature-rows');wrap.replaceChildren();for(const r of v[3]){const line=document.createElement('div');line.className='feature-row';for(const item of r){const span=document.createElement('span');span.textContent=item;line.append(span)}wrap.append(line)}document.querySelectorAll('[data-feature]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.feature)===i)))}
// Viewport-aware autoplay: pointer position must never block playback.
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
function makeAutoplay({region,panel,toggle,live,interval,advance}){
  let playing=!reduced.matches,visible=false,timer=null,first=true;
  const eligible=()=>playing&&visible&&!document.hidden;
  const clear=()=>{if(timer!==null){clearTimeout(timer);timer=null}};
  function refresh(){
    toggle.disabled=false;
    toggle.setAttribute('aria-pressed',String(playing));
    toggle.textContent=playing?'暂停演示':'播放演示';
    const active=eligible();
    live.setAttribute('aria-live',active?'off':'polite');
    if(!active){clear();return}
    if(timer!==null)return;
    timer=setTimeout(()=>{
      timer=null;
      measure();
      if(!eligible())return;
      first=false;advance();
      if(!reduced.matches&&typeof panel.animate==='function')panel.animate([{opacity:.65},{opacity:1}],{duration:260,easing:'ease-out'});
      refresh();
    },first?1000:interval);
  }
  function pause(){playing=false;refresh()}
  function setVisible(next){if(next===visible)return;visible=next;refresh()}
  function measure(){
    const r=panel.getBoundingClientRect();
    const h=Math.max(0,Math.min(r.bottom,window.innerHeight)-Math.max(r.top,0));
    const w=Math.max(0,Math.min(r.right,window.innerWidth)-Math.max(r.left,0));
    setVisible(h>0&&w>0);
  }
  toggle.addEventListener('click',()=>{playing=!playing;refresh()});
  // Keyboard focus on a manual control pauses; scrolling/hovering does not.
  region.addEventListener('focusin',e=>{
    if(e.target!==toggle&&e.target.matches('button:focus-visible,a:focus-visible')&&playing)pause();
  });
  document.addEventListener('visibilitychange',()=>{measure();refresh()});
  const motionChanged=e=>{if(e.matches)pause()};
  if(typeof reduced.addEventListener==='function')reduced.addEventListener('change',motionChanged);
  else if(typeof reduced.addListener==='function')reduced.addListener(motionChanged);
  // Scroll events can be delayed on mobile. A lightweight geometry check is
  // the fallback; repeated visible measurements never reset the playback timer.
  let watcher=null;
  function watch(){
    if(watcher!==null){clearInterval(watcher);watcher=null}
    if(!document.hidden)watcher=setInterval(measure,200);
  }
  window.addEventListener('scroll',measure,{passive:true});
  window.addEventListener('resize',measure);
  document.addEventListener('visibilitychange',watch);
  watch();
  measure();refresh();
  return {pause};
}
const workflow=makeAutoplay({region:$('process'),panel:document.querySelector('.process-panel'),toggle:$('step-autoplay'),live:$('step-text'),interval:2400,advance:()=>setStep((step+1)%steps.length)});
const features=makeAutoplay({region:$('demo'),panel:document.querySelector('.feature-view'),toggle:$('feature-autoplay'),live:document.querySelector('.feature-body'),interval:2800,advance:()=>setView((view+1)%views.length)});
document.querySelectorAll('[data-step]').forEach(b=>b.addEventListener('click',()=>{workflow.pause();setStep(Number(b.dataset.step))}));
$('step-prev').addEventListener('click',()=>{workflow.pause();setStep(Math.max(0,step-1))});
$('step-next').addEventListener('click',()=>{workflow.pause();setStep((step+1)%steps.length)});
document.querySelectorAll('[data-feature]').forEach(b=>b.addEventListener('click',()=>{features.pause();setView(Number(b.dataset.feature))}));

// Hero roundtable: a synthetic six-beat deliberation, not a real agent run.
const roundScenes=[["human","你 · 明确目标","企业要建设内部 AI 知识助手，自研还是采购？","企业 AI","自研 / 采购"],["proposer","方案专家 · 独立分析","采购可能更快上线，自研更有利于能力自主。","候选路线","自研与采购"],["skeptic","质疑专家 · 发现分歧","许可、集成、数据权限和退出机制都需要核实。","关键争议","成本与安全"],["pragmatist","执行专家 · 修订方案","提出第三条路线：采购基础能力，自研核心业务层。","修订方案","混合建设"],["human","你 · 确认约束","首年不超 60 万，12 周上线，敏感数据不得未经授权出域。","硬约束","预算 / 安全"],["moderator","主持人 · 条件推荐","混合方案先进入 POC；通过验收再决定实施。","条件推荐","先验证再决策"]];
let roundIndex=0;
function setRound(i){
  roundIndex=i;const s=roundScenes[i];
  $('round-number').textContent=String(i+1).padStart(2,'0')+' / 06';
  $('round-speaker').textContent=s[1];$('round-message').textContent=s[2];
  $('round-doc1').textContent=s[3];$('round-doc2').textContent=s[4];
  document.querySelectorAll('[data-round-seat]').forEach(e=>e.classList.toggle('is-active',e.dataset.roundSeat===s[0]));
  document.querySelectorAll('[data-round-line]').forEach(e=>e.classList.toggle('is-active',e.dataset.roundLine===s[0]));
  document.querySelectorAll('[data-round-dot]').forEach(e=>e.classList.toggle('is-active',Number(e.dataset.roundDot)===i));
}
const roundtable=makeAutoplay({region:$('roundtable'),panel:document.querySelector('.roundtable-stage'),toggle:$('round-autoplay'),live:$('round-live'),interval:2600,advance:()=>setRound((roundIndex+1)%roundScenes.length)});
$('round-next').addEventListener('click',()=>{roundtable.pause();setRound((roundIndex+1)%roundScenes.length)});
// Scroll storytelling: prepare only offscreen elements; a geometry fallback
// also catches rapid scrolling, deep links and mobile viewport changes.
function setupReveal(){
  if(reduced.matches)return;
  const targets=[...document.querySelectorAll('.section-head,.editorial-grid article,.brand-signature,.product,.process,.view-tabs,.feature-view,.engineering li,.closing > div,.footer-brand-content')];
  const pending=new Set(targets.filter(el=>el.getBoundingClientRect().top>window.innerHeight+24));
  let observer=null,watcher=null;
  const show=el=>{if(!pending.delete(el))return;el.classList.remove('reveal-wait');el.classList.add('scroll-enter');observer?.unobserve(el)};
  function stop(){if(watcher!==null){clearInterval(watcher);watcher=null}observer?.disconnect();window.removeEventListener('scroll',measure);window.removeEventListener('resize',measure)}
  function measure(){for(const el of pending){if(el.getBoundingClientRect().top<window.innerHeight-18)show(el)}if(!pending.size)stop()}
  pending.forEach(el=>el.classList.add('reveal-wait'));
  if('IntersectionObserver' in window){
    observer=new IntersectionObserver(entries=>{for(const e of entries){if(e.isIntersecting)show(e.target)}if(!pending.size)stop()},{threshold:0,rootMargin:'0px 0px -18px 0px'});
    pending.forEach(el=>observer.observe(el));
  }
  window.addEventListener('scroll',measure,{passive:true});window.addEventListener('resize',measure);
  if(pending.size)watcher=setInterval(measure,200);
  measure();
  const finish=e=>{if(e.matches){for(const el of pending)el.classList.remove('reveal-wait');pending.clear();targets.forEach(el=>el.classList.remove('scroll-enter'));stop()}};
  if(typeof reduced.addEventListener==='function')reduced.addEventListener('change',finish);
  else if(typeof reduced.addListener==='function')reduced.addListener(finish);
}
setupReveal();
})();