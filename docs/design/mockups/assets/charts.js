// Mockup charts (SVG). Same encodings the app should implement: female = rose circle, male = cobalt triangle, you = ink diamond.
const css=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const logS=(d,r)=>{const a=Math.log(d[0]),b=Math.log(d[1]);return v=>r[0]+(Math.log(v)-a)/(b-a)*(r[1]-r[0]);};
const linS=(d,r)=>v=>r[0]+(v-d[0])/(d[1]-d[0])*(r[1]-r[0]);
const tri=(x,y,s)=>`M${x} ${y-s*1.15}L${x+s} ${y+s*.75}L${x-s} ${y+s*.75}Z`;
const dia=(x,y,s)=>`M${x} ${y-s}L${x+s} ${y}L${x} ${y+s}L${x-s} ${y}Z`;
const st=f=>12*Math.log2(f/440)+69, NOTES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'];
window.note=f=>{const m=Math.round(st(f));return NOTES[m%12]+(Math.floor(m/12)-1);};

/* Distribution strip: female density above the axis, male below (mirrored), your value + 95% range across both. */
window.strip=function(el,o){const W=el.clientWidth||o.w||560,hasLab=o.labels!==false,A=hasLab?40:30,mid=A+(hasLab?26:10),H=mid+A+(hasLab?48:30),P={l:8,r:8};
 const isF0=o.metric==='f0',dom=isF0?[80,320]:[0.78,1.32];const x=isF0?logS(dom,[P.l,W-P.r]):linS(dom,[P.l,W-P.r]);
 const S=window.REFSTATS,grid=Array.from({length:81},(_,i)=>isF0?80*Math.pow(4,i/80):0.78+0.54*i/80);
 const k=isF0?'f0kde':'scalekde',mx=Math.max(...S.F[k],...S.M[k]);
 const ridge=(g,sgn)=>{const pts=S[g][k].map((v,i)=>[x(grid[i]),mid+sgn*(4+v/mx*(A-4))]);return `M${x(grid[0])} ${mid+sgn*4}`+pts.map(p=>`L${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join('')+`L${x(grid[80])} ${mid+sgn*4}Z`;};
 const q=g=>S[g][isF0?'f0':'scale'];
 const iqr=(g,sgn)=>{const v=q(g);return `<line x1="${x(v[1])}" x2="${x(v[3])}" y1="${mid+sgn*4}" y2="${mid+sgn*4}" stroke="var(--${g==='F'?'female':'male'})" stroke-width="4" stroke-linecap="round"/>`;};
 const ticks=(isF0?(W<420?[100,150,200,300]:[100,150,200,250,300]):(W<420?[0.8,1.0,1.2]:[0.8,0.9,1.0,1.1,1.2,1.3])).map(t=>`<line x1="${x(t)}" x2="${x(t)}" y1="${mid-A-4}" y2="${mid+A+4}" class="gl"/><text x="${x(t)}" y="${H-4}" text-anchor="middle">${isF0?t:t.toFixed(1)}</text>`).join('');
 const y=o.you,lo=o.lo,hi=o.hi;
 const you=`<rect x="${x(lo)}" y="${mid-7}" width="${x(hi)-x(lo)}" height="14" rx="7" fill="var(--you-halo)"/>
  <line x1="${x(y)}" x2="${x(y)}" y1="${mid-A-4}" y2="${mid+A+4}" stroke="var(--you)" stroke-width="1.5"/>
  ${o.p90?`<line x1="${x(o.p90)}" x2="${x(o.p90)}" y1="${mid-6}" y2="${mid+6}" stroke="var(--you)" stroke-width="2"/><text x="${x(o.p90)+4}" y="${mid+18}" font-size="11">p90</text>`:''}
  <path d="${dia(x(y),mid,8)}" fill="var(--you)" stroke="var(--you-ring)" stroke-width="2"/>`;
 const lab=(g,sgn)=>{let v=q(g)[2];let xx=x(v);if(Math.abs(xx-x(y))<40)xx=x(y)+(xx<x(y)?-44:44);return `<text x="${xx}" y="${sgn<0?mid-A-10:mid+A+20}" text-anchor="middle" font-weight="600" style="fill:var(--${g==='F'?'female':'male'}-text)">${g==='F'?'Female':'Male'}</text>`;};
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${o.aria||''}">${ticks}
  <path d="${ridge('F',-1)}" fill="var(--female-band)" stroke="var(--female)" stroke-width="1.5"/>${iqr('F',-1)}
  <path d="${ridge('M',1)}" fill="var(--male-band)" stroke="var(--male)" stroke-width="1.5"/>${iqr('M',1)}
  <line x1="${P.l}" x2="${W-P.r}" y1="${mid}" y2="${mid}" class="ax"/>${o.labels===false?'':lab('F',-1)+lab('M',1)}${you}</svg>`;};

/* Scatter map. */
window.scatter=function(el,o){const W=o.w||el.clientWidth||900,H=o.h||Math.round(W*(o.ar||0.6)),P=o.bare?{l:2,r:2,t:2,b:2}:{l:52,r:16,t:16,b:44};
 const xd=o.xd||[60,330],yd=o.yd||[0.76,1.32];const x=logS(xd,[P.l,W-P.r]),y=linS(yd,[H-P.b,P.t]);
 const f=o.filter||{F:1,M:1,L:1,V:1};const pts=window.REF.filter(p=>f[p[2]]&&f[p[3]]&&p[0]>=xd[0]&&p[0]<=xd[1]&&p[1]>=yd[0]&&p[1]<=yd[1]);
 const r=o.r||3.6,op=o.op||0.6;let s='';
 const xt=(o.xticks||(W<500?[100,200,300]:[60,70,80,90,100,120,150,200,250,300])).filter(t=>t>=xd[0]&&t<=xd[1]);const step=(yd[1]-yd[0])>0.3?(H<300?0.2:0.1):0.05;
 const yt=[];for(let v=Math.ceil(yd[0]/step)*step;v<=yd[1]+1e-9;v+=step)yt.push(+v.toFixed(2));
 if(!o.bare){s+=xt.map(t=>`<line x1="${x(t)}" x2="${x(t)}" y1="${P.t}" y2="${H-P.b}" class="gl"/><text x="${x(t)}" y="${H-P.b+18}" text-anchor="middle">${t}</text>`).join('');
 s+=yt.map(t=>`<line x1="${P.l}" x2="${W-P.r}" y1="${y(t)}" y2="${y(t)}" class="gl"/><text x="${P.l-8}" y="${y(t)+4}" text-anchor="end">${t.toFixed(2)}</text>`).join('');}
 if(o.regions){for(const g of ['M','F']){const P2=window.REF.filter(p=>p[2]===g).map(p=>[Math.log(p[0]),p[1]]);const n=P2.length;
   const mx=P2.reduce((a,p)=>a+p[0],0)/n,my=P2.reduce((a,p)=>a+p[1],0)/n;let sxx=0,syy=0,sxy=0;for(const p of P2){sxx+=(p[0]-mx)**2;syy+=(p[1]-my)**2;sxy+=(p[0]-mx)*(p[1]-my);}sxx/=n;syy/=n;sxy/=n;
   for(const [c,fill] of [[2.146,'band'],[1.177,'band-core']]){let d='';for(let i=0;i<=64;i++){const t=i/64*2*Math.PI;const L1=Math.sqrt(sxx),rho=sxy/Math.sqrt(sxx*syy);const u=Math.cos(t),v=Math.sin(t);const lx=mx+c*L1*u,ly=my+c*Math.sqrt(syy)*(rho*u+Math.sqrt(1-rho*rho)*v);d+=(i?'L':'M')+x(Math.exp(lx)).toFixed(1)+' '+y(ly).toFixed(1);}
    s+=`<path d="${d}Z" fill="var(--${g==='F'?'female':'male'}-${fill})" stroke="var(--${g==='F'?'female':'male'})" stroke-opacity=".6" stroke-width="1"/>`;}}}
if(o.you){const u=o.you,cx=x(u.f0),cy=y(u.sc),rl=cx-x(u.f0ci[0]),rr=x(u.f0ci[1])-cx,rt=cy-y(u.scci[1]),rb=y(u.scci[0])-cy;
   s+=`<path d="M${cx-rl} ${cy} A${rl} ${rt} 0 0 1 ${cx} ${cy-rt} A${rr} ${rt} 0 0 1 ${cx+rr} ${cy} A${rr} ${rb} 0 0 1 ${cx} ${cy+rb} A${rl} ${rb} 0 0 1 ${cx-rl} ${cy}Z" fill="var(--you-halo)" fill-opacity=".3" stroke="var(--you)" stroke-width="1.25" stroke-dasharray="4 3"/>`;}
 for(const p of pts){const px=x(p[0]),py=y(p[1]);s+=p[2]==='F'?`<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${r}" fill="var(--female)" fill-opacity="${op}"/>`:`<path d="${tri(px,py,r*1.05)}" fill="var(--male)" fill-opacity="${op}"/>`;}
 if(o.trail){const T=o.trail;s+=`<path d="${T.map((t,i)=>(i?'L':'M')+x(t.f0)+' '+y(t.sc)).join('')}" fill="none" stroke="var(--you)" stroke-opacity=".35" stroke-width="1.5" stroke-dasharray="3 4"/>`;
   T.slice(0,-1).forEach((t,i)=>s+=i===o.trailHover?`<circle cx="${x(t.f0)}" cy="${y(t.sc)}" r="13" fill="none" stroke="var(--text)" stroke-width="2"/><path d="${dia(x(t.f0),y(t.sc),8)}" fill="var(--surface)" stroke="var(--you)" stroke-width="2.5"/>`:`<path d="${dia(x(t.f0),y(t.sc),5)}" fill="var(--surface)" stroke="var(--you)" stroke-opacity="${0.3+0.5*i/T.length}" stroke-width="1.5"/>`);}
 if(o.you){const u=o.you,cx=x(u.f0),cy=y(u.sc),YT=o.youText||'You',YW=16+YT.length*8;
   s+=`<circle cx="${cx}" cy="${cy}" r="14" fill="var(--you-halo)"/><path d="${dia(cx,cy,9)}" fill="var(--you)" stroke="var(--you-ring)" stroke-width="2.5"/>
   ${o.youLabel!==false?`<g transform="translate(${o.youLabelBelow?cx+12:cx+14} ${o.youLabelBelow?cy+30:cy-14})"><rect x="0" y="-15" width="${YW}" height="22" rx="11" fill="var(--you)"/><text x="${YW/2}" y="0" text-anchor="middle" style="fill:var(--you-ring);font-weight:700">${YT}</text></g>`:''}`;}
 if(o.sel){const p=o.sel,px=x(p[0]),py=y(p[1]);s+=`<circle cx="${px}" cy="${py}" r="15" fill="none" stroke="var(--text)" stroke-width="2"/><circle cx="${px}" cy="${py}" r="${r*1.8}" fill="var(--female)" stroke="var(--surface)" stroke-width="2"/>`;
   if(o.cmp&&o.you){s+=`<line x1="${x(o.you.f0)}" y1="${y(o.you.sc)}" x2="${px}" y2="${py}" stroke="var(--text)" stroke-width="1.5" stroke-dasharray="2 3"/>`;}}
 if(o.hover){const p=o.hover,px=x(p[0]),py=y(p[1]);s+=`<path d="${tri(px,py,r*1.7)}" fill="var(--male)" stroke="var(--surface)" stroke-width="2"/><circle cx="${px}" cy="${py}" r="11" fill="none" stroke="var(--male)" stroke-width="1.5"/>`;}
 if(o.goal){const g=o.goal;s+=`<rect x="${x(g.f0[0])}" y="${y(g.sc[1])}" width="${x(g.f0[1])-x(g.f0[0])}" height="${y(g.sc[0])-y(g.sc[1])}" rx="10" fill="none" stroke="var(--accent-data)" stroke-width="2" stroke-dasharray="6 4"/><text x="${x(g.f0[0])+8}" y="${y(g.sc[1])+16}" style="fill:var(--accent-link,var(--accent));font-weight:600">Goal</text>`;}
 if(!o.bare)s+=`<text x="${(P.l+W-P.r)/2}" y="${H-6}" text-anchor="middle" style="font-weight:600">Pitch (Hz, log scale)</text><text transform="translate(14 ${(P.t+H-P.b)/2}) rotate(-90)" text-anchor="middle" style="font-weight:600">Resonance scale</text>`;
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${o.aria||'Map of reference voices'}">${s}</svg>`;return {x,y,count:pts.length};};

/* Time series with per-session 95% bars, baseline, target band, F0 flag, and a group margin strip on the right. */
window.series=function(el,o){const W=el.clientWidth||o.w||900,H=o.h||230,P={l:W<500?40:52,r:W<500?82:86,t:14,b:30};const S=window.SESSIONS;
 const t0=new Date('2026-10-14'),t1=new Date('2026-12-16');const x=v=>P.l+(new Date(v)-t0)/(t1-t0)*(W-P.l-P.r);
 const isF0=o.metric==='f0',yd=isF0?[140,240]:[0.86,1.20];const y=isF0?logS(yd,[H-P.b,P.t]):linS(yd,[H-P.b,P.t]);
 const yt=isF0?[150,175,200,225]:[0.9,1.0,1.1,1.2];let s='';
 s+=yt.map(t=>`<line x1="${P.l}" x2="${W-P.r}" y1="${y(t)}" y2="${y(t)}" class="gl"/><text x="${P.l-8}" y="${y(t)+4}" text-anchor="end">${isF0?t:t.toFixed(2)}</text>`).join('');
 const months=[['2026-11-01','Nov'],['2026-12-01','Dec']];s+=months.map(m=>`<line x1="${x(m[0])}" x2="${x(m[0])}" y1="${P.t}" y2="${H-P.b}" class="gl"/><text x="${x(m[0])+4}" y="${H-10}">${m[1]}</text>`).join('')+`<text x="${P.l+4}" y="${H-10}">Oct</text>`;
 const tg=o.target;if(tg){const a=y(tg[1]),b=y(tg[0]);s+=`<rect x="${P.l}" y="${Math.max(P.t,a)}" width="${W-P.l-P.r}" height="${b-Math.max(P.t,a)}" fill="var(--accent-soft)"/><line x1="${P.l}" x2="${W-P.r}" y1="${Math.max(P.t,a)}" y2="${Math.max(P.t,a)}" stroke="var(--accent-data)" stroke-dasharray="2 3"/><line x1="${P.l}" x2="${W-P.r}" y1="${b}" y2="${b}" stroke="var(--accent-data)" stroke-dasharray="2 3"/>`;}
 const base=isF0?S[0].f0:S[0].sc;s+=`<line x1="${P.l}" x2="${W-P.r}" y1="${y(base)}" y2="${y(base)}" stroke="var(--text-muted)" stroke-dasharray="6 4"/>`;
 // right margin: group bands (IQR thick, 5-95 thin) + labels for baseline and target
 const R=window.REFSTATS,mx=W-P.r+14;for(const [g,off] of (o.noGroups?[]:[['F',0],['M',12]])){const q=R[g][isF0?'f0':'scale'];const c=`var(--${g==='F'?'female':'male'})`;const cl=v=>Math.max(P.t,Math.min(H-P.b,y(v)));
   const below=q[3]<yd[0],above=q[1]>yd[1];
   if(below||above){const yy=below?H-P.b-4:P.t+4,d=below?1:-1;s+=`<path d="M${mx+off-5} ${yy-5*d}L${mx+off} ${yy}L${mx+off+5} ${yy-5*d}" fill="none" stroke="${c}" stroke-width="2.5" stroke-linecap="round"/>`;}
   else s+=`<line x1="${mx+off}" x2="${mx+off}" y1="${cl(q[0])}" y2="${cl(q[4])}" stroke="${c}" stroke-width="2" stroke-opacity=".5"/><line x1="${mx+off}" x2="${mx+off}" y1="${cl(q[1])}" y2="${cl(q[3])}" stroke="${c}" stroke-width="6" stroke-linecap="round"/>`;
   s+=g==='F'?`<circle cx="${mx}" cy="${H-P.b+14}" r="4" fill="${c}"/>`:`<path d="${tri(mx+12,H-P.b+14,4.5)}" fill="${c}"/>`;}
 s+=`<text x="${mx+24}" y="${y(base)+4}" style="font-weight:600">Start</text>`;if(tg)s+=`<text x="${mx+24}" y="${(y(tg[0])+Math.max(P.t,y(tg[1])))/2+4}" style="fill:var(--accent-link,var(--accent));font-weight:600">Target</text>`;
 const pts=S.map(d=>({cx:x(d.d),v:isF0?d.f0:d.sc,ci:isF0?d.f0ci:d.scci,flag:!isF0&&st(d.f0)-st(S[0].f0)>2,d}));
 s+=`<path d="${pts.map((p,i)=>(i?'L':'M')+p.cx+' '+y(p.v)).join('')}" fill="none" stroke="var(--accent-data)" stroke-width="2.5" stroke-linejoin="round"/>`;
 for(const p of pts){const top=Math.max(P.t,y(p.ci[1])),clip=y(p.ci[1])<P.t;s+=`<rect x="${p.cx-4}" y="${top}" width="8" height="${y(p.ci[0])-top}" rx="4" fill="var(--accent-data)" fill-opacity=".28"/>${clip?`<path d="M${p.cx-5} ${P.t+6}L${p.cx} ${P.t}L${p.cx+5} ${P.t+6}" fill="none" stroke="var(--accent-data)" stroke-width="1.5"/>`:''}`;
   s+=p.flag?`<circle cx="${p.cx}" cy="${y(p.v)}" r="6" fill="var(--surface)" stroke="var(--accent-data)" stroke-width="2.5"/>`:`<circle cx="${p.cx}" cy="${y(p.v)}" r="${p.d.latest?7:5.5}" fill="var(--accent-data)" stroke="var(--surface)" stroke-width="2"/>`;}
 if(o.hoverIdx!=null){const p=pts[o.hoverIdx];s+=`<line x1="${p.cx}" x2="${p.cx}" y1="${P.t}" y2="${H-P.b}" stroke="var(--text)" stroke-opacity=".35"/><circle cx="${p.cx}" cy="${y(p.v)}" r="10" fill="none" stroke="var(--accent-data)" stroke-width="2"/>`;}
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${o.aria||''}">${s}</svg>`;return {x,y,pts};};

/* Contribution calendar: weeks as columns, Mon..Sun rows. */
window.calendar=function(el,o){const days=new Set(window.SESSIONS.map(s=>s.d));const end=new Date('2026-12-13');const weeks=o.weeks||14,c=14,g=4;
 const start=new Date(end);start.setDate(end.getDate()-weeks*7+1);while(start.getDay()!==1)start.setDate(start.getDate()-1);
 let s='',lastM=-1;const P={};for(let w=0;w<weeks+1;w++)for(let d=0;d<7;d++){const dt=new Date(start);dt.setDate(start.getDate()+w*7+d);if(dt>end)continue;const iso=dt.toISOString().slice(0,10);const on=days.has(iso);
   if(d===0&&dt.getMonth()!==lastM&&dt.getDate()<=7){lastM=dt.getMonth();s+=`<text x="${26+w*(c+g)}" y="12" style="fill:var(--text-muted);font-size:12px">${dt.toLocaleString('en',{month:'short'})}</text>`;}
   s+=`<rect x="${26+w*(c+g)}" y="${20+d*(c+g)}" width="${c}" height="${c}" rx="3" fill="${on?'var(--accent-data)':'var(--surface-2)'}" ${iso==='2026-12-12'?'stroke="var(--text)" stroke-width="2"':''}/>`;if(iso===o.hoverIso){P[iso]=[26+w*(c+g)+c/2,20+d*(c+g)];s+=`<rect x="${26+w*(c+g)-3}" y="${20+d*(c+g)-3}" width="${c+6}" height="${c+6}" rx="5" fill="none" stroke="var(--accent-data)" stroke-width="2"/>`;}}
 s+=['M','','W','','F','',''].map((l,i)=>`<text x="0" y="${32+i*(c+g)}" style="fill:var(--text-muted);font-size:12px">${l}</text>`).join('');
 const vw=26+(weeks+1)*(c+g),vh=20+7*(c+g);el.innerHTML=`<svg width="${vw}" height="${vh}" style="max-width:100%;height:auto;display:block" viewBox="0 0 ${vw} ${vh}" role="img" aria-label="Calendar: 7 sessions in the last ${weeks} weeks">${s}</svg>`;return P;};

/* Waveform scrubber. */
window.waveform=function(el,o){const W=el.clientWidth||o.w||800,H=o.h||56,n=o.n||120,prog=o.progress||0;let s='';
 for(let i=0;i<n;i++){const t=i/n;const a=(0.25+0.75*Math.abs(Math.sin(i*0.7)*Math.sin(i*0.13+1)))*(i%17<2?0.15:1);const h=Math.max(3,a*(H-8));const x=i*(W/n);
  s+=`<rect x="${x.toFixed(1)}" y="${((H-h)/2).toFixed(1)}" width="${(W/n*0.6).toFixed(1)}" height="${h.toFixed(1)}" rx="1.5" fill="${t<prog?'var(--accent-data)':'var(--border-strong)'}" ${t<prog?'':'fill-opacity=".55"'}/>`;}
 const px=prog*W;s+=`<line x1="${px}" x2="${px}" y1="0" y2="${H}" stroke="var(--text)" stroke-width="2"/><circle cx="${px}" cy="2" r="5" fill="var(--text)"/>`;
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="slider" aria-label="Recording position" aria-valuetext="0:19 of 0:44">${s}</svg>`;};

window.sparkline=function(el,metric){const S=window.SESSIONS,W=160,H=40;const v=S.map(s=>metric==='f0'?s.f0:s.sc),lo=Math.min(...v),hi=Math.max(...v);
 const p=v.map((a,i)=>[4+i/(v.length-1)*(W-8),H-6-(a-lo)/(hi-lo||1)*(H-12)]);
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><path d="${p.map((q,i)=>(i?'L':'M')+q[0]+' '+q[1]).join('')}" fill="none" stroke="var(--accent-data)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="${p[p.length-1][0]}" cy="${p[p.length-1][1]}" r="4" fill="var(--accent-data)"/></svg>`;};

/* Play ring markup (progress 0..1). */
window.ring=function(prog,opts){opts=opts||{};const R=opts.lg?29:19.5,sz=opts.lg?64:44,C=2*Math.PI*R;
 return `<button class="ring ${opts.lg?'lg':''} ${prog>0?'playing':''}" aria-label="${opts.label||(prog>0?'Pause':'Play')}"><svg class="prog" viewBox="0 0 ${sz} ${sz}" width="${sz}" height="${sz}"><circle cx="${sz/2}" cy="${sz/2}" r="${R}" fill="none" class="track" stroke-width="3"/>${prog>0?`<circle cx="${sz/2}" cy="${sz/2}" r="${R}" fill="none" class="fill" stroke-width="3" stroke-linecap="round" stroke-dasharray="${C}" stroke-dashoffset="${C*(1-prog)}"/>`:''}</svg>${icon(prog>0?'pause':'play',opts.lg?24:18)}${opts.rem?`<span class="rem">${opts.rem}</span>`:''}</button>`;};
