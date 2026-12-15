// Goals round (M4b, 2026-12-15): profile data, cue objectives, label-free map, distance bars.
// Same user as the other mockups (SESSIONS in shell.js): baseline Sun 18 Oct, latest Sat 12 Dec.
(function(){
const Q=new URLSearchParams(location.search);
window.GQ=Q;
const fmtSt=v=>Math.abs(v)<0.05?'0.0':(v>0?'+':'−')+Math.abs(v).toFixed(1);
const fmt2=v=>Math.abs(v)<0.005?'0.00':(v>0?'+':'−')+Math.abs(v).toFixed(2);
window.fmtSt=fmtSt;window.fmt2=fmt2;
const st=(a,b)=>12*Math.log2(b/a);window.stDiff=st;

// Cues the app measures now (plan section 1), with the baseline and latest values of the sample user.
window.CUES=[
 {id:'f0',name:'Pitch',ic:'audio-lines',help:'Middle of your speaking pitch',unit:'Hz',base:168,baseci:[162,174],now:193,ci:[183,204],dom:[120,260],log:true,ticks:[120,150,180,210,240],fmt:v=>Math.round(v)+''},
 {id:'p90',name:'Upper pitch',ic:'trending-up',help:'Your highest 10% of pitch',unit:'Hz',base:214,baseci:[205,223],now:252,ci:[240,263],dom:[150,330],log:true,ticks:[150,200,250,300],fmt:v=>Math.round(v)+''},
 {id:'var',name:'Pitch movement',ic:'activity',help:'How much your pitch moves while you read',unit:'st',base:2.6,baseci:[2.3,2.9],now:3.1,ci:[2.8,3.4],dom:[1,5],log:false,ticks:[1,2,3,4,5],fmt:v=>v.toFixed(1)},
 {id:'sc',name:'Resonance',ic:'waves',help:'How bright or dark your voice sounds. Higher is brighter.',unit:'scale',base:0.94,baseci:[0.91,0.97],now:0.99,ci:[0.95,1.28],dom:[0.82,1.20],log:false,ticks:[0.85,0.95,1.05,1.15],fmt:v=>v.toFixed(2)}];
window.CUE=Object.fromEntries(CUES.map(c=>[c.id,c]));
// Measures that exist in the code but are not shown in the app yet (plan: experimental). Listed, never selectable.
window.LATER=[['Vocal weight','gauge','Being tested. Shown later as change from your baseline only.'],['Brightness of “s”','audio-waveform','Being tested.'],['Vowel spread','scan-search','Being tested.']];

// Starting points. Named by what changes; the hint is optional (open question 1 for the owner).
window.STARTS=[
 {id:'higher',name:'Higher and brighter',d:'Raise pitch and resonance from where you start.',hint:'Often chosen for a more feminine voice',obj:{f0:{o:'raise'},p90:{o:'raise'},var:{o:'ignore'},sc:{o:'raise'}}},
 {id:'lower',name:'Lower and darker',d:'Lower pitch and resonance from where you start.',hint:'Often chosen for a more masculine voice',obj:{f0:{o:'lower'},p90:{o:'lower'},var:{o:'ignore'},sc:{o:'lower'}}},
 {id:'mix',name:'A mix of both',d:'Choose pitch and resonance separately, from voices you like.',hint:'Often chosen for an androgynous voice',obj:{f0:{o:'target',lo:165,hi:185},p90:{o:'ignore'},var:{o:'keep'},sc:{o:'target',lo:1.02,hi:1.08}}},
 {id:'custom',name:'Set each part yourself',d:'Every part starts switched off.',obj:{f0:{o:'ignore'},p90:{o:'ignore'},var:{o:'ignore'},sc:{o:'ignore'}}},
 {id:'explore',name:'Just explore',d:'No target. See what changes, with no score.',obj:null}];
window.START=Object.fromEntries(STARTS.map(s=>[s.id,s]));

// Profiles drawn in the mockups.
window.PROFILES={
 mix:{name:'My mix',start:'mix',obj:START.mix.obj,base:'Sun 18 Oct',favs:3},
 higher:{name:'Higher and brighter',start:'higher',obj:START.higher.obj,base:'Sun 18 Oct',favs:0},
 explore:{name:'Exploring',start:'explore',obj:null,base:'Sun 18 Oct',favs:2},
 // Legacy targets (Progress "Targets" editor) moved into a default profile. No starting point, no gender guessed.
 migrated:{name:'My goal',start:null,obj:{f0:{o:'target',lo:185,hi:215},p90:{o:'ignore'},var:{o:'ignore'},sc:{o:'target',lo:1.05,hi:1.15}},base:'Sun 18 Oct',favs:0}};

const OBJ=[['ignore','Ignore'],['keep','Keep'],['raise','Raise'],['lower','Lower'],['target','Target']];
window.OBJNAME={ignore:'Ignore',keep:'Keep',raise:'Raise',lower:'Lower',target:'Target'};
window.objSeg=function(cue,val,focus){return `<div class="obj" role="radiogroup" aria-label="${cue.name}: what to aim for">${OBJ.map(([k,l])=>`<button role="radio" aria-checked="${k===val}" tabindex="${k===val?0:-1}" class="${focus&&k===val?'is-focus':''}">${l}</button>`).join('')}</div>`;};

// Glyph for a starting point: a tiny pitch x resonance plane with the direction drawn on it (data diagram, not an illustration).
window.startGlyph=function(id){const ax=`<path d="M8 40H42M8 40V6" stroke="currentColor" stroke-opacity=".45" stroke-width="1.5" fill="none"/>`;let g='';
 if(id==='higher')g=`<path d="M17 31L33 15" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/><path d="M25 15H33V23" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>`;
 if(id==='lower')g=`<path d="M33 15L17 31" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/><path d="M17 23V31H25" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>`;
 if(id==='mix')g=`<rect x="19" y="8" width="8" height="30" rx="2" fill="currentColor" fill-opacity=".28"/><rect x="11" y="17" width="30" height="8" rx="2" fill="currentColor" fill-opacity=".28"/><rect x="19" y="17" width="8" height="8" rx="1.5" fill="currentColor"/>`;
 if(id==='custom')g=`<rect x="15" y="12" width="20" height="18" rx="3" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 3"/>`;
 if(id==='explore')return icon('compass',28);
 return `<svg width="48" height="48" viewBox="0 0 48 48" aria-hidden="true">${ax}${g}</svg>`;};

// Scale helpers for a cue's own axis.
const sx=(c,W,pl,pr)=>{const [a,b]=c.dom;return c.log?v=>pl+(Math.log(v)-Math.log(a))/(Math.log(b)-Math.log(a))*(W-pl-pr):v=>pl+(v-a)/(b-a)*(W-pl-pr);};

// Target editor: your own axis with the baseline (dashed), the latest session (diamond + 95% range) and the target band with two thumbs.
window.bandEditor=function(c,lo,hi,focusThumb,ro){const W=window.STRIPW||(innerWidth<640?300:480),H=74,x=sx(c,W,10,10),y=34;let s='';
 s+=c.ticks.map(t=>`<line x1="${x(t)}" x2="${x(t)}" y1="${y-14}" y2="${y+14}" stroke="var(--grid)"/><text x="${x(t)}" y="${H-2}" text-anchor="middle">${c.fmt(t)}</text>`).join('');
 s+=`<line x1="10" x2="${W-10}" y1="${y}" y2="${y}" stroke="var(--axis)" stroke-width="4" stroke-linecap="round"/>`;
 s+=`<rect x="${x(lo)}" y="${y-12}" width="${x(hi)-x(lo)}" height="24" rx="6" fill="var(--accent-soft)" stroke="var(--accent-data)" stroke-width="1.5"/>`;
 s+=`<line x1="${x(c.base)}" x2="${x(c.base)}" y1="${y-20}" y2="${y+20}" stroke="var(--text-muted)" stroke-width="1.5" stroke-dasharray="4 3"/><text x="${x(c.base)}" y="${y-24}" text-anchor="middle" style="font-weight:600">Start</text>`;
 const nx=x(c.now),lx=x(Math.max(c.dom[0],c.ci[0])),hx=x(Math.min(c.dom[1],c.ci[1]));
 s+=`<line x1="${lx}" x2="${hx}" y1="${y}" y2="${y}" stroke="var(--you)" stroke-width="2"/><path d="M${nx} ${y-7}L${nx+7} ${y}L${nx} ${y+7}L${nx-7} ${y}Z" fill="var(--you)" stroke="var(--you-ring)" stroke-width="2"/><text x="${nx}" y="${y-24}" text-anchor="middle" style="font-weight:600;fill:var(--text)">Now</text>`;
 const th=(v,which)=>`<span role="slider" tabindex="0" aria-label="${c.name} target, ${which}" aria-valuemin="${c.dom[0]}" aria-valuemax="${c.dom[1]}" aria-valuenow="${v}" aria-valuetext="${c.fmt(v)} ${c.unit==='scale'?'':c.unit}" class="thumb ${focusThumb===which?'is-focus':''}" style="left:${x(v)/W*100}%;top:${y/H*100}%"></span>`;
 if(ro)return `<div class="band"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${c.name}: target ${c.fmt(lo)} to ${c.fmt(hi)}, start ${c.fmt(c.base)}, now ${c.fmt(c.now)}">${s}</svg></div>`;
 return `<div class="band" style="position:relative"><svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${s}</svg>${th(lo,'lower end')}${th(hi,'upper end')}</div>
 <div class="bandvals"><span class="muted">From</span><span class="numin">${c.fmt(lo)}<span class="u">${c.unit==='scale'?'':c.unit}</span></span><span class="muted">to</span><span class="numin">${c.fmt(hi)}<span class="u">${c.unit==='scale'?'':c.unit}</span></span><span class="spacer"></span><button class="btn btn-ghost" style="min-height:36px" data-i="star" data-s="16">Use my favourite voices</button></div>`;};

// Raise / lower / keep: same axis, an arrow or a "stay near" zone from the baseline.
window.dirStrip=function(c,o){const W=window.STRIPW||(innerWidth<640?300:480),H=56,x=sx(c,W,10,10),y=26;let s='';
 s+=c.ticks.map(t=>`<text x="${x(t)}" y="${H-2}" text-anchor="middle">${c.fmt(t)}</text>`).join('');
 s+=`<line x1="10" x2="${W-10}" y1="${y}" y2="${y}" stroke="var(--axis)" stroke-width="4" stroke-linecap="round"/>`;
 const bx=x(c.base);
 if(o==='raise'||o==='lower'){const d=o==='raise'?1:-1,ex=bx+d*W*0.22;s+=`<line x1="${bx}" x2="${ex}" y1="${y}" y2="${y}" stroke="var(--accent-data)" stroke-width="4"/><path d="M${ex-d*10} ${y-8}L${ex} ${y}L${ex-d*10} ${y+8}" fill="none" stroke="var(--accent-data)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>`;}
 if(o==='keep'){const a=x(c.baseci[0])-6,b=x(c.baseci[1])+6;s+=`<rect x="${a}" y="${y-10}" width="${b-a}" height="20" rx="6" fill="var(--accent-soft)" stroke="var(--accent-data)" stroke-dasharray="3 3"/>`;}
 s+=`<line x1="${bx}" x2="${bx}" y1="${y-16}" y2="${y+16}" stroke="var(--text-muted)" stroke-width="1.5" stroke-dasharray="4 3"/>`;
 const nx=x(c.now);s+=`<path d="M${nx} ${y-7}L${nx+7} ${y}L${nx} ${y+7}L${nx-7} ${y}Z" fill="var(--you)" stroke="var(--you-ring)" stroke-width="2"/>`;
 return `<div class="band"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${c.name}: start ${c.fmt(c.base)}, now ${c.fmt(c.now)}${o==='keep'?', stay near the start':o==='raise'?', aim higher than the start':o==='lower'?', aim lower than the start':''}" style="display:block;width:100%;height:auto">${s}</svg></div>`;};

// Interval bar: a difference with its 95% range around a zero line. dom = symmetric half-width.
window.distBar=function(d,lo,hi,dom,opt){opt=opt||{};const W=300,H=28,x=v=>W/2+Math.max(-1,Math.min(1,v/dom))*(W/2-6);let s='';
 if(opt.band){s+=`<rect x="${x(opt.band[0])}" y="4" width="${x(opt.band[1])-x(opt.band[0])}" height="20" rx="4" fill="var(--accent-soft)"/>`;}
 s+=`<line x1="4" x2="${W-4}" y1="14" y2="14" stroke="var(--grid)" stroke-width="2"/><line x1="${W/2}" x2="${W/2}" y1="3" y2="25" stroke="var(--text-muted)" stroke-width="1.5"/>`;
 const cl=hi>dom||lo<-dom;s+=`<line x1="${x(lo)}" x2="${x(hi)}" y1="14" y2="14" stroke="${opt.color||'var(--accent-data)'}" stroke-width="6" stroke-linecap="round" stroke-opacity=".35"/>`;
 if(hi>dom)s+=`<path d="M${W-12} 9L${W-6} 14L${W-12} 19" fill="none" stroke="var(--accent-data)" stroke-width="1.5"/>`;
 s+=`<circle cx="${x(d)}" cy="14" r="6" fill="${opt.color||'var(--accent-data)'}" stroke="var(--surface)" stroke-width="2"/>`;
 return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">${s}</svg>`;};

// Label-free map. Every reference voice is the same neutral mark unless labels are switched on.
window.freeMap=function(el,o){const W=o.w||el.clientWidth||900,H=o.h||Math.round(W*(o.ar||0.6)),P={l:56,r:18,t:22,b:50};
 const xd=o.xd||[110,280],yd=o.yd||[0.84,1.20];const lx=v=>P.l+(Math.log(v)-Math.log(xd[0]))/(Math.log(xd[1])-Math.log(xd[0]))*(W-P.l-P.r),ly=v=>H-P.b-(v-yd[0])/(yd[1]-yd[0])*(H-P.t-P.b);
 const pts=REF.filter(p=>p[0]>=xd[0]&&p[0]<=xd[1]&&p[1]>=yd[0]&&p[1]<=yd[1]);let s='';
 const xt=(o.xticks||[120,150,180,210,250]).filter(t=>t>=xd[0]&&t<=xd[1]);const yt=[];for(let v=Math.ceil(yd[0]/0.05)*0.05;v<=yd[1]+1e-9;v+=0.05)yt.push(+v.toFixed(2));
 s+=xt.map(t=>`<line x1="${lx(t)}" x2="${lx(t)}" y1="${P.t}" y2="${H-P.b}" class="gl"/><text x="${lx(t)}" y="${H-P.b+16}" text-anchor="middle">${t}</text>`).join('');
 s+=yt.map(t=>`<line x1="${P.l}" x2="${W-P.r}" y1="${ly(t)}" y2="${ly(t)}" class="gl"/><text x="${P.l-8}" y="${ly(t)+4}" text-anchor="end">${t.toFixed(2)}</text>`).join('');
 if(o.strips){const S=o.strips;if(S.f0)s+=`<rect x="${lx(S.f0[0])}" y="${P.t}" width="${lx(S.f0[1])-lx(S.f0[0])}" height="${H-P.t-P.b}" fill="var(--surface-2)" stroke="var(--border-strong)" stroke-dasharray="3 3"/>`;if(S.sc)s+=`<rect x="${P.l}" y="${ly(S.sc[1])}" width="${W-P.l-P.r}" height="${ly(S.sc[0])-ly(S.sc[1])}" fill="var(--surface-2)" stroke="var(--border-strong)" stroke-dasharray="3 3"/>`;}
 const r=o.r||3.4,op=o.op||0.32;
 for(const p of pts){const px=lx(p[0]).toFixed(1),py=ly(p[1]).toFixed(1);
  if(!o.labels)s+=`<circle cx="${px}" cy="${py}" r="${r}" fill="var(--text-muted)" fill-opacity="${op}"/>`;
  else s+=p[2]==='F'?`<circle cx="${px}" cy="${py}" r="${r}" fill="var(--female)" fill-opacity="${op+.15}"/>`:`<path d="M${px} ${py-r*1.2}L${+px+r} ${+py+r*.8}L${px-r} ${+py+r*.8}Z" fill="var(--male)" fill-opacity="${op+.15}"/>`;}
 if(o.goal){const g=o.goal,x0=lx(g.f0?g.f0[0]:xd[0]),x1=lx(g.f0?g.f0[1]:xd[1]),y0=ly(g.sc?g.sc[1]:yd[1]),y1=ly(g.sc?g.sc[0]:yd[0]);
  s+=`<rect x="${x0}" y="${y0}" width="${x1-x0}" height="${y1-y0}" rx="8" fill="var(--accent-soft)" fill-opacity=".55" stroke="var(--accent-data)" stroke-width="2" stroke-dasharray="6 4"/>${W>=420?`<text x="${x0+8}" y="${y0+17}" style="fill:var(--accent-link,var(--accent));font-weight:700">Your target</text>`:''}`;}
 if(o.base){const b=o.base;s+=`<path d="M${lx(b.f0)} ${ly(b.sc)-7}L${lx(b.f0)+7} ${ly(b.sc)}L${lx(b.f0)} ${ly(b.sc)+7}L${lx(b.f0)-7} ${ly(b.sc)}Z" fill="var(--surface)" stroke="var(--you)" stroke-width="2"/><text x="${lx(b.f0)-12}" y="${ly(b.sc)+4}" text-anchor="end" style="font-weight:600">Start</text>`;}
 if(o.you){const u=o.you,cx=lx(u.f0),cy=ly(u.sc),a=lx(u.f0ci[0]),b=lx(u.f0ci[1]),t=ly(Math.min(yd[1],u.scci[1])),bt=ly(u.scci[0]);
  s+=`<rect x="${a}" y="${t}" width="${b-a}" height="${bt-t}" rx="${Math.min(b-a,bt-t)/2}" fill="var(--you-halo)" fill-opacity=".35" stroke="var(--you)" stroke-width="1.25" stroke-dasharray="4 3"/>`;
  if(u.scci[1]>yd[1])s+=`<path d="M${cx-6} ${P.t+8}L${cx} ${P.t+2}L${cx+6} ${P.t+8}" fill="none" stroke="var(--you)" stroke-width="1.5"/>`;}
 if(o.favs)for(const f of o.favs){const fx=lx(f[0]),fy=ly(f[1]);s+=`<g transform="translate(${fx-8} ${fy-8}) scale(.6667)"><path d="${STARPATH}" fill="var(--accent-data)" stroke="var(--surface)" stroke-width="2.5"/></g>`;}
 if(o.picks)for(const p of o.picks){const px=lx(p.f0),py=ly(p.sc);s+=`<circle cx="${px}" cy="${py}" r="11" fill="var(--surface)" stroke="var(--text)" stroke-width="1.5"/><text x="${px}" y="${py+4}" text-anchor="middle" style="fill:var(--text);font-weight:700;font-size:11px">${p.l}</text>`;}
 if(o.sel){const p=o.sel,px=lx(p[0]),py=ly(p[1]);s+=`<circle cx="${px}" cy="${py}" r="14" fill="none" stroke="var(--text)" stroke-width="2"/><circle cx="${px}" cy="${py}" r="6" fill="var(--text)" stroke="var(--surface)" stroke-width="2"/>`;
  if(o.you)s+=`<line x1="${lx(o.you.f0)}" y1="${ly(o.you.sc)}" x2="${px}" y2="${py}" stroke="var(--text)" stroke-width="1.5" stroke-dasharray="2 3"/>`;}
 if(o.you){const u=o.you,cx=lx(u.f0),cy=ly(u.sc);s+=`<circle cx="${cx}" cy="${cy}" r="14" fill="var(--you-halo)"/><path d="M${cx} ${cy-9}L${cx+9} ${cy}L${cx} ${cy+9}L${cx-9} ${cy}Z" fill="var(--you)" stroke="var(--you-ring)" stroke-width="2.5"/><g transform="translate(${cx+14} ${cy+24})"><rect x="0" y="-15" width="44" height="22" rx="11" fill="var(--you)"/><text x="22" y="0" text-anchor="middle" style="fill:var(--you-ring);font-weight:700">You</text></g>`;}
 if(o.focusRing){const p=o.focusRing;s+=`<circle cx="${lx(p[0])}" cy="${ly(p[1])}" r="17" fill="none" stroke="var(--focus-ring)" stroke-width="2.5"/>`;}
 // descriptive axes: what the direction means, not who is there
 const halo='paint-order:stroke;stroke:var(--surface);stroke-width:4px;stroke-linejoin:round;font-weight:600';
 s+=`<text x="${(P.l+W-P.r)/2}" y="${H-8}" text-anchor="middle" style="font-weight:600;fill:var(--text)">Pitch (Hz)</text><text x="${P.l}" y="${H-8}" style="font-weight:600">← lower</text><text x="${W-P.r}" y="${H-8}" text-anchor="end" style="font-weight:600">higher →</text>`;
 s+=`<g transform="translate(14 ${(P.t+H-P.b)/2}) rotate(-90)"><text text-anchor="middle" style="font-weight:600;fill:var(--text)">Resonance (scale)</text></g><text x="${P.l+6}" y="${P.t+14}" style="${halo}">↑ brighter</text><text x="${P.l+6}" y="${H-P.b-8}" style="${halo}">↓ darker</text>`;
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${o.aria||'Map of comparison voices by pitch and resonance'}">${s}</svg>`;return {x:lx,y:ly,count:pts.length};};
window.STARPATH='M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.12 2.12 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.12 2.12 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.12 2.12 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.12 2.12 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.12 2.12 0 0 0 1.597-1.16z';

// Nearest reference voices to a point (log pitch and scale, same weights as the app's "voices near you").
window.nearest=function(f,s,n,filter){return REF.map((p,i)=>({p,i,d:Math.log(p[0]/f)**2*9+(p[1]-s)**2})).filter(o=>!filter||filter(o.p)).sort((a,b)=>a.d-b.d).slice(0,n);};
// About 1 in 130 reference voices has no playable clip (2,008 of 2,023 have one).
window.hasClip=i=>!(window.NOCLIP||[]).includes(i)&&i%131!==7;
window.clipLen=i=>(3+((i*37)%40)/10).toFixed(1);

// One line per cue for Home, Progress and Session. Returns HTML rows.
// Status words follow change.ts: resonance gets a verdict, pitch measures only a difference. Distance to a target is a position, not a grade.
window.goalRows=function(key,opt){opt=opt||{};const P=PROFILES[key],out=[];const pitchRise=st(CUE.f0.base,CUE.f0.now);
 for(const c of CUES){const ob=P.obj?P.obj[c.id]:{o:'none'};if(ob.o==='ignore')continue;
  const from=`${c.fmt(c.base)} → ${c.fmt(c.now)}${c.unit==='scale'?'':' '+c.unit}`;let tag='',stt='',sub='';
  if(ob.o==='target'){tag=`<span class="objtag t">${icon('target',12)}Target ${c.fmt(ob.lo)}–${c.fmt(ob.hi)}</span>`;
   if(c.now>ob.hi){stt=`<span class="state n">${icon('arrow-up',16)}Above target</span>`;sub=`${c.fmt(c.now-ob.hi)}${c.unit==='scale'?'':' '+c.unit} above · 95% range ${c.fmt(c.ci[0])}–${c.fmt(c.ci[1])} reaches it`;}
   else if(c.now<ob.lo){stt=`<span class="state n">${icon('arrow-down',16)}Below target</span>`;sub=`${c.fmt(ob.lo-c.now)}${c.unit==='scale'?'':' '+c.unit} below · 95% range ${c.fmt(c.ci[0])}–${c.fmt(c.ci[1])} reaches it`;}
   else{stt=`<span class="state ok">${icon('circle-check',16)}In target</span>`;sub=`95% range ${c.fmt(c.ci[0])}–${c.fmt(c.ci[1])}`;}}
  else if(ob.o==='none'){sub=c.id==='sc'?'within measurement noise':'difference only';}
  else{tag=`<span class="objtag">${icon(ob.o==='raise'?'arrow-up':ob.o==='lower'?'arrow-down':'equal',12)}${OBJNAME[ob.o]}</span>`;
   if(c.id==='sc'){stt=`<span class="state n">${icon('equal',16)}No clear change yet</span>`;sub='within measurement noise';}
   else{stt=`<span class="state n">${icon('move-up-right',16)}${c.unit==='Hz'?fmtSt(st(c.base,c.now))+' st':fmtSt(c.now-c.base)+' st'}</span>`;sub=opt.short?'difference only':'difference only; pitch has no measurement-noise check yet';}}
  if(ob.o==='none'){stt=`<span class="state n">${c.unit==='Hz'?fmtSt(st(c.base,c.now))+' st':c.unit==='st'?fmtSt(c.now-c.base)+' st':fmt2(c.now-c.base)}</span>`;}
  const flag=c.id==='sc'&&pitchRise>2&&ob.o!=='none'?`<div class="rule warn" style="grid-column:2/-1;margin-top:var(--sp-1)"><span class="i">${icon('triangle-alert',16)}</span><span><b>This reading doesn’t count toward resonance.</b> Your pitch rose ${pitchRise.toFixed(1)} semitones since your start, and resonance reads higher when pitch is higher.${opt.short?'':' Record at your start pitch to check resonance on its own.'}</span></div>`:'';
  out.push(`<div class="grow" role="listitem"><span class="ic">${icon(c.ic,20)}</span><div><div class="n">${c.name}</div>${tag?`<div style="margin-top:4px">${tag}</div>`:''}</div><div class="v"><b>${from}</b><span class="sm muted">${sub}</span></div><div class="stc">${stt}</div>${flag}</div>`);}
 return `<div class="gsum" role="list">${out.join('')}</div>`;};
})();
