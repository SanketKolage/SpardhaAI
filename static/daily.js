'use strict';
const daily = {lang: 'en', data: null, answers: [], result: null, busy: false, error: '', streak: 0};
try { daily.lang = localStorage.getItem('lang') === 'mr' ? 'mr' : 'en'; } catch {}
const byId = id => document.getElementById(id);
const tr = (en, mr) => daily.lang === 'mr' ? mr : en;
const el = (tag, cls, value) => {const x = document.createElement(tag); if(cls)x.className=cls;if(value!==undefined)x.textContent=value;return x;};
function link(label,url,cls='btn ghost'){const a=el('a',cls,label);a.href=url;return a;}
function btn(label,fn,cls='btn'){const b=el('button',cls,label);b.type='button';b.addEventListener('click',fn);return b;}
async function fetchDaily(path,body){
  const r=await fetch('/api/daily/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),credentials:'omit'}:{credentials:'omit'});
  if(!r.ok){const err=new Error(String(r.status));err.status=r.status;throw err;}
  return r.json();
}
function streakRead(date){
  try {const v=JSON.parse(localStorage.getItem('spardha_daily_streak')||'null');if(!v||!Number.isSafeInteger(v.count))return 0;
    const diff=(Date.parse(date)-Date.parse(v.date))/86400000;return (diff===0||diff===1)?Math.max(0,v.count):0;
  } catch {return 0;}
}
function streakSave(date){
  let count=1;try {const v=JSON.parse(localStorage.getItem('spardha_daily_streak')||'null');if(v&&Number.isSafeInteger(v.count)&&v.count>0){
    const diff=(Date.parse(date)-Date.parse(v.date))/86400000;if(diff===0)count=v.count;else if(diff===1)count=v.count+1;
  }localStorage.setItem('spardha_daily_streak',JSON.stringify({date,count}));}catch{}
  daily.streak=count;
}
function changeLang(lang){daily.lang=lang;try{localStorage.setItem('lang',lang)}catch{}render();}
byId('en').addEventListener('click',()=>changeLang('en'));byId('mr').addEventListener('click',()=>changeLang('mr'));
function headers(){
  document.documentElement.lang=daily.lang;
  byId('en').classList.toggle('active',daily.lang==='en');byId('mr').classList.toggle('active',daily.lang==='mr');
  byId('en').setAttribute('aria-pressed',String(daily.lang==='en'));byId('mr').setAttribute('aria-pressed',String(daily.lang==='mr'));
  byId('introTag').textContent=tr('FREE DAILY PRACTICE','मोफत दैनंदिन सराव');
  byId('dailyTitle').textContent=tr('Daily MPSC Challenge','दैनंदिन MPSC आव्हान');
  byId('introText').textContent=tr('Try up to three reviewed questions. Learn from the explanations and challenge a friend.','तीन पर्यंत पडताळलेले प्रश्न सोडवा. स्पष्टीकरणातून शिका आणि मित्रांना आव्हान द्या.');
  byId('challengeDate').textContent=daily.data?.date? daily.data.date+' · IST':tr('New challenge daily','दररोज नवीन आव्हान');
  const s=byId('streak');s.hidden=!daily.streak;s.textContent=tr('Device streak: '+daily.streak+' day(s)','या डिव्हाइसवरील सातत्य: '+daily.streak+' दिवस');
  byId('appLink').textContent=tr('Open SpardhaAI','SpardhaAI उघडा');
  byId('policiesLink').textContent=tr('Policies','धोरणे');
  byId('disclaimer').textContent=tr('Independent exam practice. Not affiliated with MPSC. Guest scores are not saved to your student account.','स्वतंत्र परीक्षा सराव. MPSCशी संलग्न नाही. पाहुण्यांचे गुण विद्यार्थी खात्यात जतन होत नाहीत.');
}
function questionCard(q,i,result){
  const card=el('section','card daily-card');
  card.append(el('span','daily-meta',tr('Question','प्रश्न')+' '+(i+1)+' · '+q.subject),el('h2','daily-text',daily.lang==='mr'?q.mr:q.en));
  const opts=el('div','options');
  q.options.forEach((o,j)=>{
    let cls='option';if(result){if(q.correct_index===j)cls+=' correct';else if(q.selected===j)cls+=' incorrect';}
    else if(daily.answers[i]===j)cls+=' selected';
    const b=btn('ABCD'[j]+'. '+o,()=>{daily.answers[i]=j;render();document.getElementById('answer-'+i+'-'+j)?.focus();},cls);
    b.id='answer-'+i+'-'+j;b.disabled=Boolean(result)||daily.busy;b.setAttribute('aria-pressed',String((result?q.selected:daily.answers[i])===j));opts.append(b);
  });
  card.append(opts);
  if(result){const detail=el('div','detail');detail.append(el('strong','',q.correct?tr('Correct!','बरोबर!'):tr('Correct answer: ','योग्य उत्तर: ')+'ABCD'[q.correct_index]),el('p','daily-text',daily.lang==='mr'?q.explanation_mr:q.explanation_en),el('p','daily-meta',tr('Source: ','स्रोत: ')+q.source));card.append(detail);}
  return card;
}
function shareText(){
  const r=daily.result;return tr('I scored '+r.score+'/'+r.total+' in today’s SpardhaAI MPSC Challenge! Can you beat my score?','आजच्या SpardhaAI MPSC आव्हानात माझे गुण '+r.score+'/'+r.total+'! तुम्ही किती मिळवता?')+'\n'+location.origin+'/daily';
}
async function share(){
  const text=shareText();try{if(navigator.share){await navigator.share({text});return;}}catch(e){if(e.name==='AbortError')return;}
  try{await navigator.clipboard.writeText(text);byId('dailyStatus').textContent=tr('Score and link copied.','गुण व लिंक कॉपी झाली.');}catch{const f=byId('shareFallback');f.hidden=false;f.value=text;f.focus();f.select();}
}
function render(){
  headers();const root=byId('dailyContent');root.replaceChildren();byId('dailyStatus').textContent=daily.error==='expired'?tr('The challenge changed or expired. Reload to continue.','आव्हान बदलले किंवा कालबाह्य झाले. पुन्हा लोड करा.'):daily.error?tr('Unable to load or submit. Please retry.','लोड किंवा उत्तर पाठवता आले नाही. पुन्हा प्रयत्न करा.'):daily.busy?tr('Please wait…','कृपया थांबा…'):'';
  if(!daily.data){if(daily.error)root.append(btn(tr('Retry','पुन्हा प्रयत्न करा'),load));return;}
  if(daily.error==='expired'){root.append(btn(tr('Load new challenge','नवीन आव्हान लोड करा'),load));return;}
  if(!daily.data.questions.length){const c=el('section','card');c.append(el('h2','',tr('Challenge not available today','आजचे आव्हान उपलब्ध नाही')),el('p','muted',tr('Check back after more reviewed questions are published.','आणखी पडताळलेले प्रश्न प्रकाशित झाल्यावर पुन्हा या.')),link(tr('Open study space','अभ्यास केंद्र उघडा'),'/'));root.append(c);return;}
  if(daily.result){const r=daily.result;const summary=el('section','daily-summary');
    summary.append(el('strong','',tr('Your score','तुमचे गुण')),el('div','daily-score',r.score+' / '+r.total),el('p','',tr('Come back tomorrow for another challenge.','उद्या नवीन आव्हानासाठी पुन्हा या.')));
    const actions=el('div','daily-actions');actions.append(btn(tr('Save offline review cards','ऑफलाइन उजळणी कार्डे जतन करा'),saveDailyCards),btn(tr('Share my score','माझे गुण शेअर करा'),share),link(tr('Study more for free →','आणखी मोफत अभ्यास करा →'),'/'));summary.append(actions);
    const fb=el('textarea','daily-share-text');fb.id='shareFallback';fb.hidden=true;fb.readOnly=true;fb.setAttribute('aria-label',tr('Share text','शेअर मजकूर'));summary.append(fb);root.append(summary);
    r.results.forEach((q,i)=>root.append(questionCard(q,i,true)));return;
  }
  daily.data.questions.forEach((q,i)=>root.append(questionCard(q,i,false)));
  const answered=daily.answers.filter(Number.isInteger).length;const bar=el('div','daily-progress');bar.append(el('strong','',answered+' / '+daily.data.questions.length+' '+tr('answered','उत्तरे')));const submit=btn(tr('Submit answers','उत्तरे सादर करा'),grade);submit.disabled=daily.busy||answered!==daily.data.questions.length;bar.append(submit);root.append(bar);
}
async function load(){
  if(daily.busy)return;daily.busy=true;daily.error='';daily.data=null;daily.result=null;daily.answers=[];render();
  try{daily.data=await fetchDaily('challenge');daily.answers=new Array(daily.data.questions.length);daily.streak=streakRead(daily.data.date);}catch{daily.error='load';}finally{daily.busy=false;render();}
}
async function grade(){
  if(daily.busy||daily.result||daily.answers.filter(Number.isInteger).length!==daily.data.questions.length)return;
  daily.busy=true;daily.error='';render();
  try{daily.result=await fetchDaily('grade',{token:daily.data.token,answers:daily.answers});streakSave(daily.result.date);window.scrollTo({top:0,behavior:'smooth'});}
  catch(e){daily.error=e.status===409?'expired':'submit';}
  finally{daily.busy=false;render();}
}
load();

function saveDailyCards(){
 const r=daily.result;if(!r)return;try{
 const cards=r.results.slice(0,3).map(q=>({en:q.en,mr:q.mr,explanation_en:q.explanation_en,explanation_mr:q.explanation_mr,source:q.source}));
 localStorage.setItem('spardha_public_review_v1',JSON.stringify({saved_at:r.date,cards}));
 byId('dailyStatus').textContent=tr('Public review cards saved on this device. Open SpardhaAI offline to review or clear them.','सार्वजनिक उजळणी कार्डे या डिव्हाइसवर जतन केली. ऑफलाइन SpardhaAI उघडून पहा किंवा हटवा.');
 }catch{byId('dailyStatus').textContent=tr('Unable to save on this device.','या डिव्हाइसवर जतन करता आले नाही.');}
}
