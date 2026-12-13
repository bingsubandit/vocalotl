// Mockup shell: theme from ?theme=dark, app chrome (sidebar / rail / top bar / tab bar), icon badge, sample sessions.
(function(){const t=new URLSearchParams(location.search).get('theme');document.documentElement.dataset.theme=t||'light';})();

// Icon in a tinted circle: the only visual for onboarding, loading and empty states (no drawn illustrations: owner rule).
window.iconBadge=function(name,size,pulse){size=size||96;return `<span class="iconbadge ${pulse?'pulse':''}" data-icon="${name}" aria-hidden="true" style="width:${size}px;height:${size}px">${icon(name,Math.round(size*0.44))}</span>`;};

window.SESSIONS=[
 {d:'2026-10-18',f0:168,f0ci:[162,174],sc:0.94,scci:[0.91,0.97]},
 {d:'2026-10-25',f0:171,f0ci:[165,177],sc:0.95,scci:[0.92,0.98]},
 {d:'2026-11-04',f0:176,f0ci:[170,183],sc:0.96,scci:[0.93,1.00]},
 {d:'2026-11-13',f0:181,f0ci:[175,188],sc:0.95,scci:[0.92,0.99]},
 {d:'2026-11-22',f0:186,f0ci:[179,193],sc:0.97,scci:[0.94,1.01]},
 {d:'2026-12-02',f0:190,f0ci:[183,198],sc:0.98,scci:[0.94,1.03]},
 {d:'2026-12-12',f0:193,f0ci:[183,204],sc:0.99,scci:[0.95,1.28],latest:true}];

window.shell=function(){const b=document.body,page=b.dataset.page,live=b.dataset.live==='1';
 const nav=[['home','house','Home'],['progress','chart-spline','Progress'],['map','map','Map'],['practice','dumbbell','Practice']];
 const link=([id,ic,l])=>`<a class="navlink" href="#" ${page===id?'aria-current="page"':''}>${icon(ic,22)}<span class="lbl">${l}</span>${id==='practice'?'<span class="soon">Soon</span>':''}</a>`;
 const brand=`<div class="brand"><span>vocalotl</span></div>`;
 const rec=live?`<button class="btn-record live" aria-label="Stop recording, 0:41">${icon('square',18)}<span class="lbl">Stop · 0:41</span></button>`:`<button class="btn-record" aria-label="Record">${icon('mic',20)}<span class="lbl">Record</span></button>`;
 const side=`<nav class="sidebar" aria-label="Main">${brand}${rec}${nav.map(link).join('')}<div class="foot"><a class="navlink" href="#" ${page==='settings'?'aria-current="page"':''}>${icon('settings',22)}<span class="lbl">Settings</span></a></div></nav>`;
 const top=`<header class="topbar">${brand}<span class="spacer"></span>${live?'<span class="badge danger"><span class="mk" style="width:8px;height:8px;border-radius:50%;background:var(--record)"></span>REC 0:41</span>':''}<button class="iconbtn" aria-label="Settings">${icon('settings',22)}</button></header>`;
 const tab=(id,ic,l)=>`<a class="tab" href="#" ${page===id?'aria-current="page"':''}><span class="pill">${icon(ic,22)}</span>${l}</a>`;
 const tabs=`<nav class="tabbar" aria-label="Main">${tab('home','house','Home')}${tab('progress','chart-spline','Progress')}<a class="tab rec" href="#"><span class="fab ${live?'live':''}">${icon(live?'square':'mic',26)}</span><span class="lbl">${live?'Stop':'Record'}</span></a>${tab('map','map','Map')}${tab('practice','dumbbell','Practice')}</nav>`;
 const app=document.querySelector('.app');app.insertAdjacentHTML('afterbegin',side);document.body.insertAdjacentHTML('afterbegin',top);document.body.insertAdjacentHTML('beforeend',tabs);};
