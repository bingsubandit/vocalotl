// Mockup shell: theme from ?theme=dark, app chrome (sidebar / rail / top bar / tab bar), mascot, sample sessions.
(function(){const t=new URLSearchParams(location.search).get('theme');document.documentElement.dataset.theme=t||'light';})();

// Axolotl mascot (redesigned: flat, rounded, lagoon-blue morph so it never reads as a gender colour). Poses: wave, listen, sleep.
window.mascot=function(pose,size){size=size||160;const closed=pose==='sleep';
 const eye=x=>closed?`<path d="M${x-6} 74 q6 5 12 0" fill="none" stroke="#15323a" stroke-width="3" stroke-linecap="round"/>`:`<circle cx="${x}" cy="72" r="5.5" fill="#15323a"/><circle cx="${x+2}" cy="70" r="1.8" fill="#fff"/>`;
 const gill=(x,y,r,flip)=>`<g transform="translate(${x} ${y}) rotate(${r}) scale(${flip?-1:1} 1)"><path d="M0 0 C 14 -6 30 -6 40 2 C 30 8 14 8 0 0Z" fill="#5cc8d3" stroke="#0e7490" stroke-width="2.5" stroke-linejoin="round"/></g>`;
 const arm=pose==='wave'?`<path d="M140 128 q20 -4 30 -22" fill="none" stroke="#0e7490" stroke-width="10" stroke-linecap="round"/><path d="M140 128 q20 -4 30 -22" fill="none" stroke="#bfe9ee" stroke-width="5" stroke-linecap="round"/><circle cx="172" cy="102" r="7" fill="#bfe9ee" stroke="#0e7490" stroke-width="2.5"/>`:`<ellipse cx="148" cy="122" rx="10" ry="7" fill="#bfe9ee" stroke="#0e7490" stroke-width="2.5"/>`;
 const extra=pose==='listen'?`<g fill="none" stroke="#0e7490" stroke-width="3" stroke-linecap="round" opacity=".8"><path d="M186 56 q8 14 0 28"/><path d="M196 46 q14 24 0 48"/></g>`:pose==='sleep'?`<g fill="#0e7490" font-family="Outfit Variable,system-ui" font-weight="700"><text x="168" y="40" font-size="18">z</text><text x="184" y="24" font-size="13">z</text></g>`:'';
 return `<svg viewBox="0 0 210 170" width="${size}" height="${size*170/210}" role="img" aria-label="vocalotl axolotl" class="mascot">
  <path d="M138 128 C 170 132 196 120 204 98 C 186 112 168 114 146 112Z" fill="#bfe9ee" stroke="#0e7490" stroke-width="2.5" stroke-linejoin="round"/>
  <ellipse cx="105" cy="128" rx="46" ry="26" fill="#d7f2f5" stroke="#0e7490" stroke-width="2.5"/>
  ${gill(46,58,-150,0)}${gill(42,74,-180,0)}${gill(48,90,150,0)}
  ${gill(164,58,-30,0)}${gill(168,74,0,0)}${gill(162,90,30,0)}
  <ellipse cx="105" cy="76" rx="62" ry="46" fill="#d7f2f5" stroke="#0e7490" stroke-width="2.5"/>
  ${eye(80)}${eye(130)}
  <ellipse cx="66" cy="88" rx="9" ry="5" fill="#f6b8c9" opacity=".55"/><ellipse cx="144" cy="88" rx="9" ry="5" fill="#f6b8c9" opacity=".55"/>
  <path d="M96 90 q9 8 18 0" fill="none" stroke="#15323a" stroke-width="3" stroke-linecap="round"/>
  <ellipse cx="78" cy="150" rx="12" ry="7" fill="#bfe9ee" stroke="#0e7490" stroke-width="2.5"/><ellipse cx="128" cy="150" rx="12" ry="7" fill="#bfe9ee" stroke="#0e7490" stroke-width="2.5"/>
  ${arm}${extra}</svg>`;};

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
 const brand=`<div class="brand">${mascot('wave',34)}<span>vocalotl</span></div>`;
 const rec=live?`<button class="btn-record live" aria-label="Stop recording, 0:41">${icon('square',18)}<span class="lbl">Stop · 0:41</span></button>`:`<button class="btn-record" aria-label="Record">${icon('mic',20)}<span class="lbl">Record</span></button>`;
 const side=`<nav class="sidebar" aria-label="Main">${brand}${rec}${nav.map(link).join('')}<div class="foot"><a class="navlink" href="#" ${page==='settings'?'aria-current="page"':''}>${icon('settings',22)}<span class="lbl">Settings</span></a></div></nav>`;
 const top=`<header class="topbar">${brand}<span class="spacer"></span>${live?'<span class="badge danger"><span class="mk" style="width:8px;height:8px;border-radius:50%;background:var(--record)"></span>REC 0:41</span>':''}<button class="iconbtn" aria-label="Settings">${icon('settings',22)}</button></header>`;
 const tab=(id,ic,l)=>`<a class="tab" href="#" ${page===id?'aria-current="page"':''}><span class="pill">${icon(ic,22)}</span>${l}</a>`;
 const tabs=`<nav class="tabbar" aria-label="Main">${tab('home','house','Home')}${tab('progress','chart-spline','Progress')}<a class="tab rec" href="#"><span class="fab ${live?'live':''}">${icon(live?'square':'mic',26)}</span><span class="lbl">${live?'Stop':'Record'}</span></a>${tab('map','map','Map')}${tab('practice','dumbbell','Practice')}</nav>`;
 const app=document.querySelector('.app');app.insertAdjacentHTML('afterbegin',side);document.body.insertAdjacentHTML('afterbegin',top);document.body.insertAdjacentHTML('beforeend',tabs);};
