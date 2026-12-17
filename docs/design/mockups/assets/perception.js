// Perception estimate round (M3c). Wording, bands and the card in each state. Sample user as in the other mockups (SESSIONS in shell.js).
(function(){
const Q=new URLSearchParams(location.search);window.PQ=Q;

// Five bands, fixed by bench/PREREGISTRATION_M3_DRAFT.md Amendment 2 item 7 (P(F) cut-points 0.10, 0.35, 0.65, 0.90).
// The cut-points are NOT shown to people. Wording describes how a recording may tend to be heard, never a verdict on the person.
window.BANDS=[
 {k:1,cut:'below 0.10', short:'Male',        title:'May be heard as male-sounding',   sub:'The cues in this recording line up with male-sounding reference voices.'},
 {k:2,cut:'0.10 to 0.35',short:'Leans male',  title:'May lean male-sounding',          sub:'Most cues line up with male-sounding reference voices; some do not.'},
 {k:3,cut:'0.35 to 0.65',short:'Either way',  title:'Could be heard either way',       sub:'The cues are mixed. Estimates in the middle are the least reliable, and a mixed estimate does not mean a voice sounds androgynous.'},
 {k:4,cut:'0.65 to 0.90',short:'Leans female',title:'May lean female-sounding',        sub:'Most cues line up with female-sounding reference voices; some do not.'},
 {k:5,cut:'0.90 and above',short:'Female',    title:'May be heard as female-sounding', sub:'The cues in this recording line up with female-sounding reference voices.'}];

// Which cues moved the estimate. dir: +1 toward female-sounding, -1 toward male-sounding, 0 little or no effect. mag 1..3 = a little, some, a lot.
// Values are shown only for measures the app shows elsewhere. The others have no number yet ("still being tested", goals.js LATER).
window.PCUES=[
 {id:'f0', name:'Pitch',            ic:'audio-lines',    val:'193 Hz',     dir:+1,mag:3},
 {id:'p90',name:'Upper pitch',      ic:'trending-up',    val:'252 Hz',     dir:+1,mag:2},
 {id:'sp', name:'Brightness of “s”',ic:'audio-waveform', val:'no number yet', dir:-1,mag:1},
 {id:'var',name:'Pitch movement',   ic:'activity',       val:'3.1 st',     dir:+1,mag:1},
 {id:'sc', name:'Resonance',        ic:'waves',          val:'0.99',       dir:0, mag:0},
 {id:'f2', name:'Vowel brightness', ic:'scan-search',    val:'no number yet', dir:+1,mag:1},
 {id:'vd', name:'Vowel spread',     ic:'move-horizontal',val:'no number yet', dir:0, mag:0}];
const WORD={3:'a lot',2:'some',1:'a little'};
window.cueWords=c=>c.dir===0?'Little or no effect':`${WORD[c.mag]} toward ${c.dir>0?'female':'male'}-sounding`;
window.cueArrow=c=>c.dir===0?icon('minus',16):icon(c.dir>0?'arrow-right':'arrow-left',16);

window.stepsHtml=function(k,opts){opts=opts||{};const none=!k;
 return `<ol class="steps ${none?'none':''}" aria-label="${none?'No estimate for this recording':`Estimate, band ${k} of 5: ${BANDS[k-1].title}`}">${BANDS.map(b=>`<li ${b.k===k?'aria-current="true"':''}><span class="mark">${b.k===k?icon('chevron-down',16):''}</span><span class="blk"></span><span>${b.short}</span></li>`).join('')}</ol>
 <div class="steps-ends" aria-hidden="true"><span>← male-sounding</span><span>female-sounding →</span></div>`;};

// Cue list (diverging bars). opts.max limits the rows (card shows 3, detail page all 7).
window.cueRows=function(max,only){const list=(only||PCUES).slice();
 const sorted=list.sort((a,b)=>(b.mag-a.mag));const rows=max?sorted.slice(0,max):list;
 const bar=c=>{const w=c.mag*15;return `<div class="div" aria-hidden="true">${c.dir===0?'<span class="dot"></span>':`<span class="f ${c.dir>0?'r':'l'}" style="width:${w}%"></span>`}</div>`;};
 return `<div class="cuelist" role="list">${rows.map(c=>`<div class="cuerow" role="listitem"><div class="nm"><span class="ic">${icon(c.ic,18)}</span><div><b>${c.name}</b><span class="xs">${c.val}</span></div></div>${bar(c)}<div class="w ${c.dir===0?'n':''}">${cueArrow(c)}${cueWords(c)}</div></div>`).join('')}</div>`;};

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
  ${foot}
  <div class="row" style="gap:var(--sp-3);flex-wrap:wrap"><a href="perception-why.html" class="btn btn-secondary">${icon('list-checks',18)}All cues, limits and evidence</a><span class="xs muted">It never changes your goal or progress.</span></div></section>`;}
 if(state==='less')return `<section class="card perc" aria-labelledby="ph">${head(o.menu)}
  <div class="row" style="gap:var(--sp-4);align-items:flex-start"><span class="iconbadge" style="width:56px;height:56px">${icon('circle-help',26)}</span><div><div class="answer" role="status">Less certain</div>
   <p class="answer-sub" style="margin-top:var(--sp-2)">This recording is unusual compared with the reference voices, so the model gives no estimate. That says something about the model’s limits. It says nothing about your voice being wrong.</p></div></div>
  <div><div class="label sm muted" style="font-weight:var(--fw-semibold);text-transform:uppercase;letter-spacing:.06em;margin-bottom:var(--sp-1)">What is unusual</div>
   <div class="cuelist" role="list">
    <div class="cuerow two" role="listitem"><div class="nm"><span class="ic">${icon('activity',18)}</span><div><b>Pitch movement</b><span class="xs">7.9 st</span></div></div><div class="w n">Wider than almost all reference voices</div></div>
    <div class="cuerow two" role="listitem"><div class="nm"><span class="ic">${icon('audio-lines',18)}</span><div><b>Pitch with resonance</b><span class="xs">193 Hz, 0.84</span></div></div><div class="w n">A combination few reference voices have</div></div>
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
