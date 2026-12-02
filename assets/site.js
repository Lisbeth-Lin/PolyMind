'use strict';
(()=>{
const steps=[['独立研究','三位专家独立分析任务，不提前共享彼此观点。',[0,1,2],'等待观点','Initial opinions × 3'],['争议识别','主持人提取观点冲突、关键假设和证据缺口。',[],'识别议题','Issue list'],['动态调度','根据议题与证据缺口，选择最相关的专家组。',[0,1],'委派任务','Dynamic panel'],['多轮审议','相关专家质疑、回应并修订方案；保留未解决的分歧。',[0,1],'提议修订','Plan draft V1'],['用户干预','用户可以补充材料、追问指定专家或调整评价标准。',[2],'应用干预','Context V1'],['决策报告','检查硬约束、评价候选方案，并保留风险与不确定性。',[],'综合评价','Decision report']];
const views=[['DELIBERATION','每个观点都有位置。','在同一个审议记录中查看论点、质疑、引用及主持人的阶段小结。',[['PROPOSER','建议先试点，再扩展完整产品。'],['SKEPTIC','留存假设尚未得到行为证据支持。'],['MODERATOR','保留未决争议，安排后续验证。']],'Round 01','动态专家组 · 模拟审议'],['EVIDENCE','结论必须可以追溯。','按来源组织证据，区分访谈意愿、成本估算与尚未验证的假设。',[['S-01','合成学生访谈摘要 · 可用'],['S-02','合成产品验证预算 · 可用'],['GAP','缺少连续两周的真实行为数据。']],'02 sources','示例材料 · 非真实调研'],['VERSIONS','每次修订都保留记录。','查看方案版本与修订理由，而不是直接覆盖历史判断。',[['V0','完整 App、轻量试点、最小验证。'],['V1','优先验证用户留存及投入约束。'],['NEXT','补充真实验证结果后再评价。']],'Draft V1','版本记录示意'],['TRACE','运行过程可被检查。','观察运行状态、版本、调用计数与检查点；正式系统的持久化恢复尚待实现。',[['EVENT','panel.assigned'],['CHECKPOINT','CP-01 · 模拟检查点'],['BUDGET','模型调用和 Token 为模拟值。']],'Paused','事件追踪示意'],['REPORT','保留不确定性。','将候选、硬约束、证据、评分和未决事项整合为可读报告。',[['A','完整 App · 成本待核实'],['B','轻量试点 · 验证需求'],['NEXT','补充留存证据后复评，不执行高风险决策。']],'Conditional','合成报告示意']];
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
const roundScenes=[
  ['human','你 · 提出问题','想做一个 AI 学习规划 App，应该从哪里开始？','学习规划','App 怎么做？'],
  ['proposer','方案专家 · 提出候选','先考虑个性化规划功能，再比较产品形态。','候选方案','完整 App'],
  ['skeptic','质疑专家 · 发现分歧','使用意愿不等于长期留存，还需要行为证据。','关键风险','留存待验证'],
  ['pragmatist','执行专家 · 权衡可行性','在预算约束下，先做两周轻量试点。','修订方案','轻量试点'],
  ['moderator','主持人 · 综合推荐','条件推荐：先试点，达到验证阈值后再决定完整开发。','条件推荐','先试点验证'],
  ['human','你 · 掌握最终决定','可以补充预算、追问专家，或采纳、调整推荐。','下一步','由你决定']
];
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