// Perception estimate round (M3c). Wording, bands and the card in each state. Sample user as in the other mockups (SESSIONS in shell.js).
(function(){
const Q=new URLSearchParams(location.search);window.PQ=Q;

// Five bands, fixed by bench/PREREGISTRATION_M3_DRAFT.md Amendment 2 item 7 (P(F) cut-points 0.10, 0.35, 0.65, 0.90).
// The cut-points are NOT shown to people. Wording describes how a recording may tend to be heard, never a verdict on the person.
window.BANDS=[
 {k:1,cut:'below 0.10', short:'Masculine',       title:'May be heard as masculine',   sub:'The cues in this recording line up with masculine-sounding reference voices.'},
 {k:2,cut:'0.10 to 0.35',short:'Leans masculine', title:'May lean masculine',          sub:'Most cues line up with masculine-sounding reference voices; some do not.'},
 {k:3,cut:'0.35 to 0.65',short:'Either way',      title:'Could be heard either way',   sub:'The cues are mixed. Estimates in the middle are the least reliable, and a mixed estimate does not mean a voice sounds androgynous.'},
 {k:4,cut:'0.65 to 0.90',short:'Leans feminine',  title:'May lean feminine',           sub:'Most cues line up with feminine-sounding reference voices; some do not.'},
 {k:5,cut:'0.90 and above',short:'Feminine',      title:'May be heard as feminine',    sub:'The cues in this recording line up with feminine-sounding reference voices.'}];

// The seven cues of the frozen core model (bench/m3/m3_model.json), quantified. Values are for the sample recording (same as the Result tiles).
// range = central 90% of the reference voices as the fitted model describes them (male and female groups weighted equally), computed from
// m3_model.json class means and covariances; lo/hi/val are in the unit shown, min/max set the drawn axis. dir: +1 higher value pulls toward feminine,
// -1 toward masculine, 0 no consistent direction. eff/mag: effect in THIS recording (+1 toward feminine, -1 toward masculine, 0 little; mag 1..3).
// exp: the "Experimental" badge slot (repeatability under test; which cues carry it, and its final label, follow the test outcome: placeholder).
window.PCUES=[
 {id:'f0', noise:'3.8 st', name:'Pitch (median)',     ic:'audio-lines',    val:193,  fmt:v=>v+' Hz',            lo:96,  hi:236, min:70,  max:330, pull:+1, eff:+1,mag:3, exp:false,
  what:'The middle pitch of your voiced speech, in hertz. Higher pitch is heard as more feminine on average.', same:'Same measure as the Pitch tile above.'},
 {id:'p90', noise:'6.8 st',name:'Upper pitch range',  ic:'trending-up',    val:263,  fmt:v=>v+' Hz',            lo:118, hi:314, min:80,  max:400, pull:+1, eff:+1,mag:2, exp:true,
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

const head=(menu)=>`<div class="card-head"><span class="ico">${icon('ear',18)}</span><h2 id="ph">How this recording may be heard</h2><span class="spacer"></span><span class="badge">Model’s estimate</span>
 <span style="position:relative"><button class="iconbtn" aria-label="Perception estimate options" aria-haspopup="menu" aria-expanded="${menu?'true':'false'}" style="margin:-6px -8px -6px 0">${icon('ellipsis',20)}</button>${menu?`<div class="menu" role="menu"><a role="menuitem" href="#">${icon('circle-help',18)}How this estimate was made</a><button role="menuitem">${icon('eye-off',18)}Hide for good…</button></div>`:''}</span></div>`;
const foot=`<div class="note test" role="note">${icon('flask-conical',18)}<div><b>Still being tested.</b> <span>${TEST_NOTE}</span></div></div>`;
const testToggle=true;

// The card. state: band | less | short | noisy | invite
window.percCard=function(state,k,o){o=o||{};k=k||4;
 if(state==='invite')return `<section class="card perc" aria-labelledby="ph">${`<div class="optin"><span>${iconBadge('ear',72)}</span><div style="flex:1;min-width:0"><h2 id="ph" style="font-size:var(--fs-lg)">See how this recording may be heard?</h2>
   <p class="sm muted" style="margin-top:var(--sp-2);max-width:var(--measure)">Optional. A model compares your recording with reference voices and gives a rough estimate in words, not numbers. It is not a score, it does not change your goals, and you can turn it off at any time.</p>
   <div class="note test" style="margin-top:var(--sp-3)" role="note">${icon('flask-conical',18)}<div><b>Still being tested.</b> <span>${TEST_NOTE}</span></div></div>
   <div class="acts"><button class="btn btn-secondary" data-act="show">${icon('eye',18)}Show the estimate</button><button class="btn btn-ghost">Not now</button><button class="btn btn-ghost" style="color:var(--text-muted)">${icon('eye-off',18)}Never show this</button></div></div></div>`}</section>`;
 if(state==='band'){const b=BANDS[k-1];return `<section class="card perc" aria-labelledby="ph">${head(o.menu)}
  <div><div class="answer" role="status">${b.title}</div><p class="answer-sub" style="margin-top:var(--sp-2)">${b.sub}</p></div>
  <div class="col" style="gap:var(--sp-2)">${stepsHtml(k)}</div>
  <p class="sm">${LIMIT_NOTE}</p>
  <div><div class="label sm muted" style="font-weight:var(--fw-semibold);text-transform:uppercase;letter-spacing:.06em;margin-bottom:var(--sp-1)">What moved it most</div>${cueRows(3)}</div>
  ${PCUES.some(c=>c.missing)?`<div class="note" role="note">${icon('info',18)}<div>${PCUES.filter(c=>c.missing).map(c=>c.name).join(', ')} could not be measured in this recording. The estimate uses the other cues.</div></div>`:''}
  ${foot}
  <div class="row" style="gap:var(--sp-3);flex-wrap:wrap"><a href="perception-why.html" class="btn btn-secondary">${icon('list-checks',18)}All cues, limits and evidence</a><span class="xs muted">It never changes your goal or progress.</span></div></section>`;}
 if(state==='less')return `<section class="card perc" aria-labelledby="ph">${head(o.menu)}
  <div class="row" style="gap:var(--sp-4);align-items:flex-start"><span class="iconbadge" style="width:56px;height:56px">${icon('circle-help',26)}</span><div><div class="answer" role="status">Less certain</div>
   <p class="answer-sub" style="margin-top:var(--sp-2)">This recording is unusual compared with the reference voices, so the model gives no estimate. That says something about the model’s limits. It says nothing about your voice being wrong.</p></div></div>
  <div><div class="label sm muted" style="font-weight:var(--fw-semibold);text-transform:uppercase;letter-spacing:.06em;margin-bottom:var(--sp-1)">What is unusual</div>
   <div class="cuelist" role="list">
    <div class="cuerow two" role="listitem"><div class="nm"><span class="ic">${icon('activity',18)}</span><div><b>Pitch variation</b><span class="xs">7.9 st</span></div></div><div class="w n">Wider than almost all reference voices</div></div>
    <div class="cuerow two" role="listitem"><div class="nm"><span class="ic">${icon('audio-lines',18)}</span><div><b>Pitch with resonance</b><span class="xs">193 Hz, 84 %</span></div></div><div class="w n">A combination few reference voices have</div></div>
   </div></div>
  <p class="sm">${LIMIT_NOTE}</p>
  <div class="row" style="gap:var(--sp-3);flex-wrap:wrap"><a href="perception-why.html?s=less" class="btn btn-secondary">${icon('list-checks',18)}Cues, limits and evidence</a><span class="xs muted">Your pitch and resonance readings above are unaffected.</span></div></section>`;
 const bad=state==='short'?{title:'Not enough speech for an estimate',lead:'There was too little voiced speech in this recording. Pitch needs at least 2 seconds of voiced speech, and the estimate needs the rest of the cues too.',
   rows:[['bad','audio-lines','Voiced speech','1.4 s · needs 2 s or more'],['ok','volume-2','Volume','−19 dB · good'],['ok','audio-waveform','Background noise','low'],['ok','waves','High sounds','present']],
   fix:'Read the whole passage, about 45 seconds. Pause only at the commas and full stops.'}
  :{title:'Too much noise for an estimate',lead:'Background noise was loud enough to cover the high sounds the estimate relies on, such as the “s”.',
   rows:[['ok','audio-lines','Voiced speech','38 s · enough'],['ok','volume-2','Volume','−21 dB · good'],['bad','audio-waveform','Background noise','high · hides the “s” sound'],['ok','waves','High sounds','present, but weak']],
   fix:'Move to a quieter room, switch off fans, and keep the microphone about a hand’s width from your mouth.'};
 return `<section class="card perc" aria-labelledby="ph">${head(o.menu)}
  <div class="row" style="gap:var(--sp-4);align-items:flex-start"><span class="iconbadge" style="width:56px;height:56px;background:var(--warn-soft);color:var(--warn)">${icon(state==='short'?'hourglass':'audio-waveform',26)}</span><div><div class="answer" role="status">${bad.title}</div><p class="answer-sub" style="margin-top:var(--sp-2)">${bad.lead}</p></div></div>
  <div class="chkrows" role="list" aria-label="What the estimate checked">${bad.rows.map(r=>`<div class="chkrow ${r[0]}" role="listitem">${icon(r[0]==='ok'?'circle-check':'triangle-alert',18)}${icon(r[1],16)}<span>${r[2]}</span><span class="s">${r[3]}</span></div>`).join('')}</div>
  <div class="note warn" role="note">${icon('info',18)}<div><b>Try a new recording.</b> <span class="muted">${bad.fix}</span></div></div>
  <div class="row" style="gap:var(--sp-3);flex-wrap:wrap"><button class="btn btn-secondary" title="Start a new session; this one stays saved">${icon('mic',18)}New recording</button><span class="xs muted">${state==='short'?'Your short recording stays saved. Only the estimate is missing.':'Your recording stays saved. Only the estimate is missing.'}</span></div></section>`;
};
})();
