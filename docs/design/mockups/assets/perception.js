// Perception estimate round (M3c). Wording, bands and the card in each state. Sample user as in the other mockups (SESSIONS in shell.js).
(function(){
const Q=new URLSearchParams(location.search);window.PQ=Q;

// Five bands, fixed by bench/PREREGISTRATION_M3_DRAFT.md Amendment 2 item 7 (P(F) cut-points 0.10, 0.35, 0.65, 0.90).
// The cut-points are NOT shown to people. Wording describes how a recording may tend to be heard, never a verdict on the person.
window.BANDS=[
 {k:1,cut:'below 0.10', short:'Masculine',       title:'May sound masculine',   sub:'The cues in this recording line up with masculine-sounding reference voices.'},
 {k:2,cut:'0.10 to 0.35',short:'Leans masculine', title:'May lean masculine',          sub:'Most cues line up with masculine-sounding reference voices; some do not.'},
 {k:3,cut:'0.35 to 0.65',short:'Either way',      title:'Could be either',   sub:'The cues are mixed. Estimates in the middle are the least reliable, and a mixed estimate does not mean a voice sounds androgynous.'},
 {k:4,cut:'0.65 to 0.90',short:'Leans feminine',  title:'May lean feminine',           sub:'Most cues line up with feminine-sounding reference voices; some do not.'},
 {k:5,cut:'0.90 and above',short:'Feminine',      title:'May sound feminine',    sub:'The cues in this recording line up with feminine-sounding reference voices.'}];

// The seven cues of the frozen core model (bench/m3/m3_model.json), quantified. Values are for the sample recording (same as the Result tiles).
// range = central 90% of the reference voices as the fitted model describes them (male and female groups weighted equally), computed from
// m3_model.json class means and covariances; lo/hi/val are in the unit shown, min/max set the drawn axis. dir: +1 higher value pulls toward feminine,
// -1 toward masculine, 0 no consistent direction. eff/mag: effect in THIS recording (+1 toward feminine, -1 toward masculine, 0 little; mag 1..3).
// exp: the "Experimental" badge slot (repeatability under test; which cues carry it, and its final label, follow the test outcome: placeholder).
window.PCUES=[
 {id:'f0', noise:'3.8 st', name:'Pitch',     ic:'audio-lines',    val:193,  fmt:v=>v+' Hz',            lo:96,  hi:236, min:70,  max:330, pull:+1, eff:+1,mag:3, exp:false,
  what:'The middle pitch of your voiced speech, in hertz. Higher pitch is heard as more feminine on average.', same:'Same measure as the Pitch tile above.'},
 {id:'p90', noise:'6.8 st',name:'Upper pitch',  ic:'trending-up',    val:263,  fmt:v=>v+' Hz',            lo:118, hi:314, min:80,  max:400, pull:+1, eff:+1,mag:2, exp:true,
  what:'The pitch your voice reaches in its highest 10%, in hertz. It shows how far up you go when you speak with emphasis.', same:'Same measure as “highest 10% above” in the Pitch tile.'},
 {id:'var', noise:'2.6 st',name:'Pitch variation',    ic:'activity',       val:3.1,  fmt:v=>v.toFixed(1)+' st', lo:1.7, hi:5.5, min:0,   max:8,   pull:0,  eff:+1,mag:1, exp:true,
  what:'How much your pitch moves up and down while you speak, in semitones. Livelier speech has a larger number.', same:'A measure the app already reports with your pitch.'},
 {id:'sc', noise:'7.6 %', name:'Resonance',          ic:'waves',          val:99,   fmt:v=>v+' %',             lo:87,  hi:115, min:80,  max:125, pull:+1, eff:0, mag:0, exp:false,
  what:'How small or large your vocal tract sounds, from the vowels. 100 % is the reference voice. A higher number means a shorter tract, which is heard as brighter.', same:'The same measure as the Resonance tile above (0.99 there; 99 % here).'},
 {id:'f2', noise:'0.11 (about 11 %)', name:'Vowel brightness',   ic:'scan-search',    val:0.06, fmt:v=>(v>=0?'+':'−')+Math.abs(v).toFixed(2), lo:-0.15, hi:0.14, min:-0.25, max:0.25, pull:+1, eff:+1,mag:1, exp:true,
  what:'How high the second formant sits in your vowels, compared with a reference voice saying the same vowels (0 = the reference). Brighter, more forward vowels are a positive number.', same:'Not shown anywhere else in the app.'},
 {id:'sp', noise:'×/÷ 1.24 (about 1,200 Hz)', name:'“s” brightness',     ic:'audio-waveform', val:5.2,  fmt:v=>v.toFixed(1)+' kHz',lo:4.1, hi:6.8, min:3,   max:8,   pull:+1, eff:-1,mag:1, exp:true,
  what:'The pitch of the hiss in your “s” sounds, where the sound is loudest, in kilohertz. A higher, sharper “s” is heard as more feminine.', same:'Not shown anywhere else in the app.'},
 {id:'vd', noise:'0.14', name:'Vowel spread',       ic:'move-horizontal',val:0.37, fmt:v=>v.toFixed(2),       lo:0.29,hi:0.45,min:0.2, max:0.55,pull:+1, eff:0, mag:0, exp:true,
  what:'How far apart your vowels are from each other in the mouth. Clearer, more distinct vowels give a larger number. It is a weak cue, and it hardly depends on voice size.', same:'Not shown anywhere else in the app.'}];
if(Q.get('m')==='1'){const v=PCUES.find(c=>c.id==='vd');v.missing=true;v.why='Too few different vowels were clear enough in this recording (at least 5 are needed). This can happen in up to about 1 in 7 recordings.';}
if(Q.get('exp')==='none')PCUES.forEach(c=>c.exp=false);
if(Q.get('exp')==='all')PCUES.forEach(c=>c.exp=true);
window.PULL={'1':'Higher values pull toward feminine','-1':'Higher values pull toward masculine','0':'No steady direction on its own'};
const WORD={3:'a lot',2:'some',1:'a little'};
window.cueWords=c=>c.eff===0?'Little or no effect':`${WORD[c.mag]} toward ${c.eff>0?'feminine':'masculine'}`;
window.cueArrow=c=>c.eff===0?icon('minus',16):icon(c.eff>0?'arrow-right':'arrow-left',16);
window.expBadge=(c,id)=>c.exp?`<span class="badge exp" ${id?`id="${id}"`:''}>${icon('flask-conical',12)}Experimental</span>`:'';

window.stepsHtml=function(k,opts){opts=opts||{};const none=!k;
 return `<ol class="steps ${none?'none':''}" aria-label="${none?'No estimate for this recording':`Estimate, band ${k} of 5: ${BANDS[k-1].title}`}">${BANDS.map(b=>`<li ${b.k===k?'aria-current="true"':''}><span class="mark">${b.k===k?icon('chevron-down',16):''}</span><span class="blk"></span><span>${b.short}</span></li>`).join('')}</ol>
 <div class="steps-ends" aria-hidden="true"><span>← masculine</span><span>feminine →</span></div>`;};

// Cue list (diverging bars). opts.max limits the rows (card shows 3, detail page all 7).
window.cueRows=function(max,only){const list=(only||PCUES).slice();
 const sorted=list.filter(c=>!c.missing).sort((a,b)=>(b.mag-a.mag));const rows=max?sorted.slice(0,max):sorted;
 const bar=c=>{const w=c.mag*15;return `<div class="div" aria-hidden="true">${c.eff===0?'<span class="dot"></span>':`<span class="f ${c.eff>0?'r':'l'}" style="width:${w}%"></span>`}</div>`;};
 return `<div class="cuelist" role="list">${rows.map(c=>`<div class="cuerow" role="listitem"><div class="nm"><span class="ic">${icon(c.ic,18)}</span><div><b>${c.name}</b><span class="xs">${c.fmt(c.val)}${c.exp?' · experimental':''}</span></div></div>${bar(c)}<div class="w ${c.eff===0?'n':''}">${cueArrow(c)}${cueWords(c)}</div></div>`).join('')}</div>`;};

window.LIMIT_NOTE='This is a model’s estimate of how this recording may sound to listeners. People may hear it differently. It can’t determine your gender.';
window.TEST_NOTE='This version uses labelled reference voices. Its agreement with human listeners is still being tested.';

// The card as built (2026-12-18 trim): "Heard as", the answer, five blocks, three cues as bars with an arrow, one link and one short limit. Everything else is on the cues-and-evidence page.
const TITLE=['May sound masculine','May lean masculine','Could be either','May lean feminine','May sound feminine'];
const head=(menu)=>`<div class="card-head"><span class="ico">${icon('ear',18)}</span><h2 id="ph">Heard as</h2><span class="badge exp">${icon('flask-conical',12)}Experimental</span><span class="spacer"></span>
 <span style="position:relative"><button class="iconbtn" aria-label="Perception estimate options" aria-haspopup="menu" aria-expanded="${menu?'true':'false'}" style="margin:-6px -8px -6px 0">${icon('ellipsis',20)}</button>${menu?`<div class="menu" role="menu"><a role="menuitem" href="#">${icon('circle-help',18)}How it was made</a><button role="menuitem">${icon('eye-off',18)}Hide for good…</button></div>`:''}</span></div>`;
const qrows=(rows)=>`<div class="cuelist" role="list">${rows.map(c=>`<div class="cuerow q" role="listitem"><div class="nm"><span class="ic">${icon(c.ic,18)}</span><div><b>${c.name}</b><span class="xs">${c.fmt(c.val)}</span></div></div>${c.eff===0?'<div class="div"><span class="dot"></span></div>':`<div class="div"><span class="f ${c.eff>0?'r':'l'}" style="width:${c.mag*15}%"></span></div>`}<span class="ar" aria-hidden="true">${icon(c.eff===0?'minus':(c.eff>0?'arrow-right':'arrow-left'),16)}</span></div>`).join('')}</div>`;
const steps=(k)=>`<ol class="steps" aria-label="Band ${k} of 5: ${TITLE[k-1]}">${BANDS.map(b=>`<li ${b.k===k?'aria-current="true"':''}><span class="blk"></span><span class="sl">${b.short}</span></li>`).join('')}</ol>`;
const foot=(note)=>`<div class="row" style="gap:var(--sp-3);flex-wrap:wrap"><a href="perception-why.html" class="btn btn-secondary">${icon('list-checks',18)}Cues and evidence</a><span class="xs muted">${note}</span></div>`;
const top3=()=>PCUES.filter(c=>!c.missing).sort((a,b)=>(b.mag-a.mag)).slice(0,3);

// state: band | less | short | noisy | invite
window.percCard=function(state,k,o){o=o||{};k=k||4;
 if(state==='invite')return `<section class="card perc" aria-labelledby="ph"><div class="optin" style="align-items:center"><span>${iconBadge('ear',64)}</span><div style="flex:1;min-width:0"><h2 id="ph" style="font-size:var(--fs-lg)">See how you may sound?</h2>
   <div class="acts"><button class="btn btn-secondary" data-act="show">${icon('eye',18)}Show</button><button class="btn btn-ghost">Not now</button><button class="btn btn-ghost" style="color:var(--text-muted)">${icon('eye-off',18)}Never</button></div></div></div></section>`;
 if(state==='band')return `<section class="card perc" aria-labelledby="ph">${head(o.menu)}
  <div class="answer" role="status">${TITLE[k-1]}</div>${steps(k)}
  ${qrows(top3())}
  ${PCUES.some(c=>c.missing)?`<p class="miss sm muted row" style="gap:var(--sp-2)">${icon('minus',16)}${PCUES.filter(c=>c.missing).map(c=>c.name).join(', ')}: not measured</p>`:''}
  ${foot('Not your gender.')}</section>`;
 if(state==='less')return `<section class="card perc" aria-labelledby="ph">${head(o.menu)}
  <div class="row" style="gap:var(--sp-4)"><span class="iconbadge" style="width:56px;height:56px;background:var(--warn-soft);color:var(--warn)">${icon('circle-help',26)}</span><div class="answer" role="status">Less certain</div></div>
  <div class="cuelist" role="list">
    <div class="cuerow two" role="listitem"><div class="nm"><div><b>Pitch variation</b><span class="xs">7.9 st</span></div></div><div class="w n">Wider than almost all</div></div>
    <div class="cuerow two" role="listitem"><div class="nm"><div><b>Pitch with resonance</b><span class="xs">193 Hz, 84 %</span></div></div><div class="w n">Few voices share it</div></div>
  </div>
  ${foot('Unusual for the reference voices. No estimate.')}</section>`;
 const short=state==='short';
 const rows=short?[['bad','Voiced speech','1.4 s'],['ok','Volume','Fine'],['ok','Noise','Fine'],['ok','High sounds','Fine']]:[['ok','Voiced speech','38.0 s'],['ok','Volume','Fine'],['bad','Noise','High'],['ok','High sounds','Fine']];
 return `<section class="card perc" aria-labelledby="ph">${head(o.menu)}
  <div class="row" style="gap:var(--sp-4)"><span class="iconbadge" style="width:56px;height:56px;background:var(--warn-soft);color:var(--warn)">${icon(short?'hourglass':'audio-waveform',26)}</span><div class="answer" role="status">${short?'Too little speech':'Too noisy'}</div></div>
  <div class="chkrows" role="list" aria-label="What was checked">${rows.map(r=>`<div class="chkrow ${r[0]}" role="listitem">${icon(r[0]==='ok'?'circle-check':'triangle-alert',18)}<span>${r[1]}</span><span class="s">${r[2]}</span></div>`).join('')}</div>
  <div class="row" style="gap:var(--sp-3);flex-wrap:wrap"><button class="btn btn-secondary">${icon('mic',18)}New recording</button><span class="xs muted">${short?'Read the whole passage.':'Try a quieter room.'}</span></div></section>`;
};
})();
