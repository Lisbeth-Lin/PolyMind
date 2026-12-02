'use strict';
// Marketing-only sequential replay. Each expert must finish before the next starts.
// Original full text remains in the HTML for no-JS and reduced-motion users.
(()=>{
 const root=document.getElementById('stream-showcase');if(!root)return;
 const $=id=>document.getElementById(id);
 const rows=[...root.querySelectorAll('[data-stream-role]')].map(el=>({el,text:el.querySelector('p'),role:el.dataset.streamRole}));
 if(rows.length!==4||rows.some(r=>!r.text)||rows.map(r=>r.role).join(',')!=='proposer,skeptic,pragmatist,moderator')return;
 rows.forEach(r=>r.full=Array.from(r.text.textContent));
 const toggle=$('stream-toggle'),restart=$('stream-restart'),result=$('stream-result'),status=$('stream-status'),panel=$('stream-panel'),version=$('stream-version'),runtime=$('stream-runtime');
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const labels=['方案专家','质疑专家','执行专家','主持人'];
 let playing=!reduced.matches,visible=false,timer=null,phase=-1,index=0,holding=false,delay=650;
 const clear=()=>{if(timer!==null){clearTimeout(timer);timer=null}};
 const allowed=()=>playing&&visible&&!document.hidden;
 function rowState(row,waiting,active){row.el.classList.toggle('stream-wait',waiting);row.el.classList.toggle('stream-active',active);row.el.setAttribute('aria-hidden',String(waiting))}
 function showResult(on){result.classList.toggle('stream-wait',!on);result.setAttribute('aria-hidden',String(!on))}
 function controls(){toggle.disabled=false;restart.disabled=false;toggle.textContent=playing?'暂停演示':'播放演示';toggle.setAttribute('aria-pressed',String(playing))}
 function reset(){
   clear();phase=-1;index=0;holding=false;delay=650;
   rows.forEach(r=>{r.text.textContent='';rowState(r,true,false)});showResult(false);
   status.textContent='等待合议';panel.textContent='3 专家 + 主持人';version.textContent='Draft V0';runtime.textContent='待开始 · 模拟';
 }
 function complete(){
   rows.forEach(r=>{r.text.textContent=r.full.join('');rowState(r,false,false)});showResult(true);
   phase=rows.length;holding=true;delay=4800;status.textContent='合议完成';version.textContent='Draft V1';runtime.textContent='完成 · 模拟';
 }
 function begin(i){phase=i;index=0;rows[i].text.textContent='';rowState(rows[i],false,true);status.textContent=labels[i]+'输出中';runtime.textContent='审议中 · 模拟';delay=30}
 function advance(){
   if(!allowed())return;
   if(holding){reset();schedule();return}
   if(phase<0){begin(0);schedule();return}
   const row=rows[phase];
   index=reduced.matches?row.full.length:Math.min(index+2,row.full.length);
   row.text.textContent=row.full.slice(0,index).join('');
   if(index===row.full.length){
     rowState(row,false,false);
     if(phase===rows.length-1){complete();schedule();return}
     phase++;index=0;delay=650;status.textContent=labels[phase]+'准备发言';
     // During the gap the next role remains hidden, and no characters are emitted.
     schedule(true);return;
   }
   delay=30;schedule();
 }
 let nextRole=false;
 function schedule(startNext=false){
   if(startNext)nextRole=true;
   if(!allowed()||timer!==null)return;
   timer=setTimeout(()=>{
     timer=null;
     if(!allowed())return;
     if(nextRole){nextRole=false;begin(phase);schedule();return}
     advance();
   },delay);
 }
 function refresh(){controls();if(!allowed()){clear();return}schedule()}
 function measure(){
   const r=root.getBoundingClientRect();
   const h=Math.max(0,Math.min(r.bottom,window.innerHeight)-Math.max(r.top,0));
   const w=Math.max(0,Math.min(r.right,window.innerWidth)-Math.max(r.left,0));
   const next=h>=Math.min(100,r.height*.2)&&w>0&&r.height>0;
   if(next!==visible){visible=next;refresh()}
 }
 function restartPlayback(){nextRole=false;reset();playing=true;refresh()}
 toggle.addEventListener('click',()=>{
   if(!playing&&holding){restartPlayback();return}
   playing=!playing;refresh();
 });
 restart.addEventListener('click',restartPlayback);
 document.addEventListener('visibilitychange',()=>{measure();refresh()});
 window.addEventListener('scroll',measure,{passive:true});window.addEventListener('resize',measure);
 let watcher=null;
 function watch(){if(watcher!==null){clearInterval(watcher);watcher=null}if(!document.hidden)watcher=setInterval(measure,200)}
 document.addEventListener('visibilitychange',watch);
 const motion=e=>{if(e.matches){playing=false;nextRole=false;clear();complete();refresh()}};
 if(typeof reduced.addEventListener==='function')reduced.addEventListener('change',motion);else if(typeof reduced.addListener==='function')reduced.addListener(motion);
 if(playing)reset();else complete();
 watch();measure();refresh();
})();
