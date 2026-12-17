// Practice round (M4c): live pitch trace and drill data. Sample user: pitch now 193 Hz, goal "Higher and brighter" (raise, no end point).
(function(){
window.PQ=new URLSearchParams(location.search);
window.noSoon=function(){document.querySelectorAll('.soon').forEach(e=>e.remove());};
const NN=['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'];
window.noteOf=f=>{const m=Math.round(12*Math.log2(f/440)+69);return NN[m%12]+(Math.floor(m/12)-1);};
const lg=Math.log;
// Deterministic sample of the last 10 seconds. state: ok (counted), unsure (flagged, not counted), oct (possible octave jump, not counted).
window.sampleTrace=function(kind){const out=[];const segs=kind==='silent'?[[0,2.6]]:[[0,2.4],[3.0,5.6],[6.1,9.9]];
 for(let t=0;t<=10;t+=0.1){if(!segs.some(s=>t>=s[0]&&t<=s[1]))continue;let f=190+7*Math.sin(t*1.3)+3*Math.sin(t*4.1)+(t>6?4:0),st='ok';
  if(t>=4.5&&t<=4.9){f+=15*Math.sin(t*30);st='unsure';}
  if(Math.abs(t-5.3)<0.05){f=f/2;st='oct';}
  if(t>=8.2&&t<=8.4){f=f+22;st='unsure';}
  out.push({t:+t.toFixed(1),f,st});}
 return out;};
// Pitch trace. o: {band:[lo,hi]|null, open:'up'|'down'|null, data, w, h, dom:[140,240]}
window.pitchTrace=function(el,o){const W=o.w||el.clientWidth||800,H=o.h||(W<500?220:260),P={l:44,r:14,t:12,b:28},dom=o.dom||[150,230];
 const x=t=>P.l+t/10*(W-P.l-P.r),y=f=>P.t+(1-(lg(f)-lg(dom[0]))/(lg(dom[1])-lg(dom[0])))*(H-P.t-P.b);let s='';
 for(const t of [160,180,200,220])s+=`<line x1="${P.l}" x2="${W-P.r}" y1="${y(t)}" y2="${y(t)}" stroke="var(--grid)"/><text x="${P.l-8}" y="${y(t)+4}" text-anchor="end">${t}</text>`;
 s+=`<text x="${P.l}" y="${H-8}">10 s ago</text><text x="${W-P.r}" y="${H-8}" text-anchor="end">now</text><line x1="${P.l}" x2="${W-P.r}" y1="${H-P.b}" y2="${H-P.b}" stroke="var(--axis)"/>`;
 if(o.band){const lo=o.band[0],hi=o.band[1],top=o.open==='up'?P.t:y(hi),bot=o.open==='down'?H-P.b:y(lo);
  s+=`<rect x="${P.l}" y="${top}" width="${W-P.l-P.r}" height="${bot-top}" fill="var(--accent-soft)"/>`;
  if(o.open!=='up')s+=`<line x1="${P.l}" x2="${W-P.r}" y1="${y(hi)}" y2="${y(hi)}" stroke="var(--accent-data)" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  if(o.open!=='down')s+=`<line x1="${P.l}" x2="${W-P.r}" y1="${y(lo)}" y2="${y(lo)}" stroke="var(--accent-data)" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  s+=`<text x="${P.l+8}" y="${(o.open==='up'?y(lo)-6:y(hi)-6)}" text-anchor="start" style="fill:var(--accent-link,var(--accent));font-weight:600">${o.open==='up'?'Aim above '+lo+' Hz':'Your range '+lo+'–'+hi+' Hz'}</text>`;}
 const d=o.data||[];let path='',prev=null;
 for(const p of d){if(p.st!=='ok'){prev=null;continue;}const cx=x(p.t),cy=y(Math.max(dom[0],Math.min(dom[1],p.f)));path+=(prev===null||p.t-prev>0.15?'M':'L')+cx.toFixed(1)+' '+cy.toFixed(1);prev=p.t;}
 s+=`<path d="${path}" fill="none" stroke="var(--accent-data)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>`;
 for(const p of d){if(p.st==='unsure')s+=`<circle cx="${x(p.t)}" cy="${y(Math.max(dom[0],Math.min(dom[1],p.f)))}" r="4.5" fill="var(--surface)" stroke="var(--text)" stroke-width="1.5"/>`;
  if(p.st==='oct')s+=`<g transform="translate(${x(p.t)} ${H-P.b-4})"><path d="M-6 -6L0 0L6 -6" fill="none" stroke="var(--warn)" stroke-width="2.5" stroke-linecap="round"/></g><text x="${x(p.t)>W*0.5?x(p.t)-10:x(p.t)+10}" y="${H-P.b-8}" text-anchor="${x(p.t)>W*0.5?'end':'start'}" style="fill:var(--warn);font-weight:600">${W<500?'Octave jump?':'Possible octave jump, not counted'}</text>`;}
 const last=[...d].reverse().find(p=>p.st==='ok');
 if(o.cur&&last&&!o.noCur){s+=`<circle cx="${x(last.t)}" cy="${y(last.f)}" r="11" fill="var(--you-halo)"/><circle cx="${x(last.t)}" cy="${y(last.f)}" r="6" fill="var(--accent-data)" stroke="var(--surface)" stroke-width="2.5"/>`;}
 if(!d.length)s+=`<text x="${(P.l+W-P.r)/2}" y="${H/2}" text-anchor="middle" style="font-size:14px">Your pitch will appear here as you speak</text>`;
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${o.aria||'Live pitch over the last 10 seconds'}">${s}</svg>`;return {x,y};};
window.legendHtml=`<div class="legend"><span><svg width="26" height="10" aria-hidden="true"><path d="M1 5H25" stroke="var(--accent-data)" stroke-width="3" stroke-linecap="round"/></svg>Counted reading</span><span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="4.5" fill="var(--surface)" stroke="var(--text)" stroke-width="1.5"/></svg>Unsure, not counted</span><span><svg width="26" height="10" aria-hidden="true"><path d="M1 5H8M18 5H25" stroke="var(--border-strong)" stroke-width="3" stroke-linecap="round"/></svg>Gap: no voice</span></div>`;
// Range slider markup (display only).
window.rangeSlider=function(lo,hi,dom,label){dom=dom||[140,260];const p=v=>(lg(v)-lg(dom[0]))/(lg(dom[1])-lg(dom[0]))*100;
 return `<div class="slider2" role="group" aria-label="${label||'Practice range'}"><div class="t"></div><div class="f" style="left:${p(lo)}%;width:${p(hi)-p(lo)}%"></div><span class="k" role="slider" tabindex="0" aria-label="Lower end" aria-valuemin="${dom[0]}" aria-valuemax="${dom[1]}" aria-valuenow="${lo}" aria-valuetext="${lo} Hz" style="left:${p(lo)}%"></span><span class="k" role="slider" tabindex="0" aria-label="Upper end" aria-valuemin="${dom[0]}" aria-valuemax="${dom[1]}" aria-valuenow="${hi}" aria-valuetext="${hi} Hz" style="left:${p(hi)}%"></span>${[150,200,250].map(t=>`<span class="tk" style="left:${p(t)}%">${t}</span>`).join('')}</div>`;};
window.AIMS=[['raise','Raise','arrow-up'],['lower','Lower','arrow-down'],['keep','Keep','equal'],['explore','Explore','compass']];
window.aimSeg=function(name,val){return `<div class="obj" role="radiogroup" aria-label="${name}: what to aim for">${AIMS.map(([k,l,ic])=>`<button role="radio" aria-checked="${k===val}" tabindex="${k===val?0:-1}">${icon(ic,14)}${l}</button>`).join('')}</div>`;};
window.rangeNums=function(lo,hi){return `<div class="rangeline"><span class="muted">From</span><span class="numin">${lo}<span class="u">Hz</span></span><span class="muted">to</span><span class="numin">${hi}<span class="u">Hz</span></span><span class="muted">${noteOf(lo)}–${noteOf(hi)}</span></div>`;};
})();
