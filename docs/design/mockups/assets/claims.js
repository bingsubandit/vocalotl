// Claims, Drive and voice quality mockups (design round 6). Scenarios are chosen with ?v= (pitch/resonance claims) and ?q= (voice quality).
// v: none (default sample, 168 to 193 Hz is +2.4 st, below the 3.8 st rule), up, down, nocomp (different microphone or setup).
// q: noise, shift, nobase, gaps, device. All numbers are invented sample data except the thresholds, which come from the registered results.
window.CL=(function(){
  const Q=new URLSearchParams(location.search),v=Q.get('v')||'',q=Q.get('q')||'';
  const S=window.SESSIONS;
  const st=(a,b)=>12*Math.log2(b/a);
  const sgn=x=>(x<0?'\u2212':'+')+Math.abs(x).toFixed(1);
  const first={none:168,nocomp:168,up:150,down:245}[v]||null;
  if(S&&(v==='up'||v==='down')){
    const f={up:[150,152,160,170,180,188],down:[245,242,230,216,208,199]}[v];
    f.forEach((x,i)=>{S[i].f0=x;S[i].f0ci=[x-6,x+6];});
  }
  const f0a=first||168,stp=st(f0a,193);
  const same=v!=='nocomp';
  const note1='A small real change often shows as \u201Cno clear change yet\u201D.';
  function pitch(){
    if(!same)return{ic:'mic',cls:'nc',t:'Pitch: not compared',l:'Your sessions used different microphones or setups, so a change can\u2019t be trusted.'};
    if(v==='up')return{ic:'move-up-right',cls:'up',t:'Pitch: clear rise',l:f0a+' \u2192 193 Hz ('+sgn(stp)+' semitones). Larger than the usual measurement error.'};
    if(v==='down')return{ic:'move-down-right',cls:'up',t:'Pitch: clear drop',l:f0a+' \u2192 193 Hz ('+sgn(stp)+' semitones). Larger than the usual measurement error.'};
    return{ic:'equal',cls:'flat',t:'Pitch: no clear change yet',l:'168 \u2192 193 Hz ('+sgn(stp)+' semitones). Under 3.8 semitones we can\u2019t tell it from measurement error.'};
  }
  function reson(){
    if(!same)return{ic:'mic',cls:'nc',t:'Resonance: not compared',l:'Same reason: different microphones or setups.'};
    return{ic:'equal',cls:'flat',t:'Resonance: no clear change yet',l:'0.94 \u2192 0.99. Still within measurement noise; keep recording.'};
  }
  const card=c=>`<div class="card tcard"><span class="ic ${c.cls}" data-i="${c.ic}"></span><div><b>${c.t}</b><div class="sm muted">${c.l}</div></div></div>`;
  const how=`<details class="disc" id="how"><summary><span data-i="circle-help"></span>How we decide a change is clear<span class="chev" data-i="chevron-down"></span></summary><div class="body">
<p>Two recordings of the same voice never measure exactly the same. We only call a change clear when it is bigger than that measurement error. Pitch needs 3.8 semitones. Resonance needs 7.6%.</p>
<p><b>Small real changes are often missed.</b> In our tests with recordings of real people, a true change of this size showed as clear this often:</p>
<div class="sens"><span>Pitch, 2 semitones</span><b>1 time in 7</b><span>Pitch, 3 semitones</span><b>1 time in 4</b><span>Resonance, 3%</span><b>1 time in 12</b><span>Resonance, 5%</span><b>1 time in 5</b></div>
<p>When a clear change shows, it is rarely wrong: about 1 in 25 comparisons of unchanged voices shows one by mistake. Changes are only compared between recordings from the same microphone and setup.</p></div></details>`;
  return{v,q,Q,sgn,st,
    // Progress and Home trend cards
    progress(){const a=pitch(),b=reson();return card(a)+card(b);},
    claimNote(){return `<div class="claimnote"><span data-i="info" data-s="16"></span><span>${same?note1+' Real changes are confirmed more often when they are bigger or have gone on for longer.':'To compare, record on the same microphone as 18 Oct. Your charts still show every session.'} <a href="#how">How we decide</a></span></div>`;},
    how:()=>how,
    home(){const a=pitch(),b=reson();
      const row=(c,id,sub)=>`<div class="trend"><span class="ic ${c.cls}" data-i="${c.ic}"></span><div style="flex:1"><b>${c.t}</b><div class="sm muted">${sub}</div></div><div class="sp" id="${id}"></div></div>`;
      return row(a,'sp1',same?f0a+' \u2192 193 Hz \u00B7 '+sgn(stp)+' st':'Different microphone or setup')+row(b,'sp2',same?'0.94 \u2192 0.99 \u00B7 still within measurement noise':'Different microphone or setup');},
    homeNote:()=>`<div class="xs muted">${same?note1:'To compare, record on the same microphone as 18 Oct.'}</div>`,
    // Session compare rows. D is the session page data.
    cmp(D){
      if(!same)return `<div class="m"><span data-i="audio-lines" data-s="16" class="ic"></span><span>Pitch <b>Not compared</b></span><span class="muted">different microphone or setup</span></div>
 <div class="m"><span data-i="waves" data-s="16" class="ic"></span><span>Resonance <b>Not compared</b></span><span class="muted">different microphone or setup</span></div>
 <div class="cmpnote"><span data-i="mic" data-s="14"></span><span>The two sessions were recorded with different microphones or setups, so a change can\u2019t be trusted. To compare, pick a session recorded on the same microphone.</span></div>`;
      const s=st(D.f0,193),big=Math.abs(s)>=3.8,w=v==='up'?'clear rise':v==='down'?'clear drop':'no clear change';
      return `<div class="m"><span data-i="audio-lines" data-s="16" class="ic"></span><span>Pitch <b>${sgn(s)} st</b></span><span class="muted">${D.f0} \u2192 193 Hz \u00B7 ${big?w+', larger than measurement error':'no clear change (under 3.8 st)'}</span></div>
 <div class="m"><span data-i="waves" data-s="16" class="ic"></span><span>Resonance <b>${D.dsc}</b></span><span class="muted">${D.sc.toFixed(2)} \u2192 0.99 \u00B7 no clear change (within measurement noise)</span></div>
 <div class="cmpnote"><span data-i="info" data-s="14"></span><span>${note1} <a href="progress.html${location.search}#how">How we decide</a></span></div>`;},
  };
})();

// Voice quality: weight and breathiness, only as change from the person's own earlier recordings on the same setup.
// Measures: weight = H1*-H2* (dB), breathiness = CPPS (dB). Noise band = the size of change that same-voice recordings often show by themselves.
// Sample bands use the registered cross-session SDCs (H1*-H2* about 6 dB, CPPS about 2.2 dB); the product band comes from same-day repeats (voice-quality.md section 5).
window.VQ=(function(){
  const M={w:{name:'Weight',tech:'H1\u2013H2 difference',band:6.0,span:12,ci:1.6,unit:'dB',ic:'scale'},b:{name:'Breathiness',tech:'cepstral peak (CPPS)',band:2.2,span:5,ci:0.6,unit:'dB',ic:'wind'}};
  // per-session change from baseline (first 3 sessions on this setup), session 1..7
  const SER={
    noise:{w:[-1.4,0.9,0.5,2.2,-2.8,3.4,1.8],b:[0.3,-0.6,0.3,0.8,1.3,0.5,0.9]},
    shift:{w:[-1.4,0.9,0.5,2.2,-2.8,3.4,1.8],b:[0.3,-0.6,0.3,0.8,1.3,2.6,3.1]},
  };
  const sgn=x=>(x<0?'\u2212':'+')+Math.abs(x).toFixed(1);
  const icn=(n,s)=>`<span data-i="${n}" data-s="${s||16}"></span>`;
  function track(m,d,out,hollow){
    const pct=x=>(50+Math.max(-1,Math.min(1,x/m.span))*50);
    const lo=pct(-m.band),hi=pct(m.band),p=pct(d),a=pct(d-m.ci),b=pct(d+m.ci);
    return `<div class="vqtrack" aria-hidden="true"><div class="rail"></div><div class="band" style="left:${lo}%;width:${hi-lo}%"></div><div class="zero" style="left:50%"></div><div class="ci" style="left:${a}%;width:${b-a}%"></div><div class="dot ${out?'':'in'}" style="left:${p}%"></div></div>
<div class="vqaxis" aria-hidden="true"><span>\u2212${m.span} dB</span><span class="mid" style="left:50%">your baseline</span><span>+${m.span} dB</span></div>`;
  }
  function row(k,st,d){
    const m=M[k],id='vq'+k;
    const head=(vd)=>`<div class="vqhead"><span class="nm" id="${id}">${m.name}</span><span class="vqnum">${m.tech}</span>${vd||''}</div>`;
    if(st==='nobase')return `<div class="vqrow">${head()}<div class="vqgrey">${icn('hourglass',18)}<div><b>Not enough earlier recordings yet.</b><br>We compare with your first 3 recordings on this microphone. You have 1.</div></div></div>`;
    if(st==='device')return `<div class="vqrow">${head()}<div class="vqgrey">${icn('mic',18)}<div><b>Not compared: different microphone or setup.</b><br>Your baseline was recorded on another microphone, so a difference here could come from the microphone.</div></div></div>`;
    if(st==='quiet')return `<div class="vqrow">${head()}<div class="vqgrey">${icn('audio-lines',18)}<div><b>Not measured in this recording.</b><br>There was not enough clear, steady speech to measure it.</div></div></div>`;
    if(st==='f0')return `<div class="vqrow">${head()}<div class="vqgrey">${icn('audio-lines',18)}<div><b>Not compared: pitch out of your usual range.</b><br>This measure changes with pitch, so it is only compared when your pitch is close to your baseline recordings.</div></div></div>`;
    const out=Math.abs(d)>m.band;
    const vd=out?`<span class="vd out">${icn(d>0?'move-up-right':'move-down-right')}${d>0?'Higher than your baseline':'Lower than your baseline'}</span>`:`<span class="vd">${icn('equal')}Within noise</span>`;
    const num=`${sgn(d)} dB (95% range ${sgn(d-m.ci)} to ${sgn(d+m.ci)}). Differences under ${m.band.toFixed(1)} dB are within noise.`;
    const aria=`${m.name}: ${sgn(d)} decibels from your baseline, ${out?(d>0?'higher':'lower')+', outside':'within'} the noise band of plus or minus ${m.band} decibels`;
    return `<div class="vqrow" role="group" aria-labelledby="${id}">${head(vd)}<div role="img" aria-label="${aria}">${track(m,d,out)}</div><div class="vqnum">${num}</div></div>`;
  }
  const foot=`<div class="vqfoot">${icn('info',14)}<span>Measures like these change from one recording to the next. Only a difference outside the dashed band means something. They are never compared with other voices, and they say nothing about your health. <a href="#vqhow">How this is measured</a></span></div>`;
  const how=`<details class="disc" id="vqhow"><summary>${icn('circle-help')}How this is measured<span class="chev" data-i="chevron-down"></span></summary><div class="body"><p>Weight is the difference between the two lowest harmonics of your voice. Breathiness is how clearly the voice stands out from the noise in it. Both are measured on steady vowel sounds.</p><p>We compare each recording with the average of your first 3 recordings on the same microphone, at a similar pitch and loudness. The dashed band shows how much two recordings of the same voice differ by chance. In our tests this was large, so only big changes show.</p><p>Higher numbers for weight usually go with a lighter, airier sound; higher numbers for breathiness usually go with a clearer sound.</p></div></details>`;
  const SP={noise:['noise','noise'],shift:['noise','shift'],nobase:['nobase','nobase'],gaps:['quiet','f0'],device:['device','device']};
  function session(q){
    const s=SP[q]||SP.noise,ser=SER[q==='shift'?'shift':'noise'];
    const d=i=>ser[i][5]; // session 6 (2 Dec) for this page
    return `<section class="card vq" aria-labelledby="hv"><div class="card-head"><span class="ico" data-i="activity" data-s="18"></span><h2 id="hv">Weight and breathiness</h2><span class="spacer"></span><span class="badge" data-i="flask-conical" data-s="12">Experimental</span></div>
<p class="sm muted" style="margin-top:calc(var(--sp-2)*-1)">Compared with your own earlier recordings on this microphone. Not compared with other voices.</p>
${row('w',s[0],d('w'))}${row('b',s[1],d('b'))}${foot}</section>${how}`;
  }
  // Progress: change from baseline per session, with the noise band.
  function chart(k,ser,mark){
    const m=M[k],W=Math.max(300,Math.min(900,document.querySelector('.wrap').clientWidth-60)),H=190,L=44,R=12,T=14,B=30,n=ser.length;
    const x=i=>L+(W-L-R)*(i+0.5)/n,y=v=>T+(H-T-B)*(1-(Math.max(-m.span,Math.min(m.span,v))+m.span)/(2*m.span));
    const dates=['18 Oct','25 Oct','4 Nov','13 Nov','22 Nov','2 Dec','12 Dec'];
    let g=`<svg class="vqsvg" width="100%" viewBox="0 0 ${W} ${H}" role="img" aria-label="${m.name} change from baseline over 7 sessions, with the noise band of plus or minus ${m.band} decibels">`;
    g+=`<rect x="${L}" y="${y(m.band)}" width="${W-L-R}" height="${y(-m.band)-y(m.band)}" fill="var(--surface-2)" stroke="var(--border-strong)" stroke-dasharray="4 3"/>`;
    g+=`<rect x="${x(0)-(W-L-R)/n/2}" y="${T}" width="${(W-L-R)/n*3}" height="${H-T-B}" fill="var(--accent-soft)" fill-opacity=".5"/><text x="${x(1)}" y="${T+11}" text-anchor="middle">Baseline</text>`;
    g+=`<line x1="${L}" x2="${W-R}" y1="${y(0)}" y2="${y(0)}" stroke="var(--text-muted)" stroke-width="1.5"/>`;
    [-m.span,0,m.span].forEach(t=>g+=`<text x="${L-6}" y="${y(t)+4}" text-anchor="end">${t>0?'+':t<0?'\u2212':''}${Math.abs(t)}</text>`);
    g+=`<text x="${L-6}" y="${H-B+22}" text-anchor="end">dB</text>`;
    ser.forEach((v,i)=>{const out=i>=3&&Math.abs(v)>m.band,nc=mark&&i>=5;
      g+=`<line x1="${x(i)}" x2="${x(i)}" y1="${y(v+m.ci)}" y2="${y(v-m.ci)}" stroke="var(--accent-data)" stroke-opacity=".45" stroke-width="4" stroke-linecap="round"/>`;
      g+= nc?`<rect x="${x(i)-6}" y="${y(v)-6}" width="12" height="12" fill="var(--surface)" stroke="var(--text-muted)" stroke-width="2" stroke-dasharray="3 2"/>`:`<circle cx="${x(i)}" cy="${y(v)}" r="6" fill="${out?'var(--accent-data)':'var(--surface)'}" stroke="${out?'var(--surface)':'var(--text-muted)'}" stroke-width="2"/>`;
      if(W>=560||i%2===0)g+=`<text x="${x(i)}" y="${H-B+16}" text-anchor="middle">${dates[i]}</text>`;});
    return g+'</svg>';
  }
  function progress(q){
    const mark=q==='device';
    const ser=SER[q==='shift'?'shift':'noise'];
    const legend=`<div class="legend"><span><svg width="16" height="16"><circle cx="8" cy="8" r="5" fill="var(--surface)" stroke="var(--text-muted)" stroke-width="2"/></svg>Within noise</span><span><svg width="16" height="16"><circle cx="8" cy="8" r="6" fill="var(--accent-data)"/></svg>Outside the band</span><span><svg width="22" height="14"><rect x="1" y="2" width="20" height="10" fill="var(--surface-2)" stroke="var(--border-strong)" stroke-dasharray="3 2"/></svg>Noise band</span>${mark?'<span><svg width="16" height="16"><rect x="2" y="2" width="12" height="12" fill="var(--surface)" stroke="var(--text-muted)" stroke-width="2" stroke-dasharray="3 2"/></svg>Different microphone, not compared</span>':''}</div>`;
    if(q==='nobase')return `<section class="card" aria-labelledby="hv"><div class="card-head"><span class="ico" data-i="activity" data-s="18"></span><h2 id="hv">Weight and breathiness</h2><span class="badge" data-i="flask-conical" data-s="12">Experimental</span></div><div class="vqgrey" style="margin-top:var(--sp-3)">${icn('hourglass',18)}<div><b>Needs 3 recordings on one microphone.</b><br>You have 2. After the third, we show how later recordings differ from your first three. They are never compared with other voices.</div></div></section>`;
    const card=(k,t)=>`<section class="card chartcard vqpc" aria-labelledby="h${k}"><div class="card-head"><span class="ico" data-i="${M[k].ic}" data-s="16"></span><h2 id="h${k}">${t}</h2><span class="xs muted">${M[k].tech}, change from your baseline</span></div>${chart(k,ser[k],mark)}<div class="vqnum">${k==='b'&&q==='shift'?'The last 2 recordings are above the band. Keep recording to see whether it holds.':'All recordings are within noise, so none of them shows a change.'}</div></section>`;
    return `<div class="pagehead" style="margin-top:var(--sp-4)"><h2 style="font-size:var(--fs-xl)">Weight and breathiness</h2><span class="sub">Change from your first 3 recordings on this microphone</span></div>${card('w','Weight')}${card('b','Breathiness')}${legend}${foot}${how}`;
  }
  return{session,progress};
})();
