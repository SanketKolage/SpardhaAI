'use strict';
// The tutor's conversation remains in memory. Only explicitly submitted
// questions enter the existing server-side tutor flow; suggestions never send.
const MIVO='/static/mivo-avatar.webp';
function mentorAvatar(){return '<img class="mentor-avatar" src="'+MIVO+'" alt="" width="46" height="46">'}
function mentorPrompts(){return [
 [L('Understand a concept','संकल्पना समजून घ्या'),L('Explain the role of the Finance Commission under Article 280.','कलम २८० अंतर्गत वित्त आयोगाची भूमिका स्पष्ट करा.')],
 [L('Practice aptitude','अंकगणित सराव'),L('What is 20% of 500?','५०० चे २० टक्के किती?')],
 [L('Explore Maharashtra','महाराष्ट्र जाणून घ्या'),L('What are the major rivers of Maharashtra?','महाराष्ट्रातील प्रमुख नद्या कोणत्या?')],
 [L('Review polity','राज्यशास्त्र उजळणी'),L('Explain the fundamental duties in the Constitution of India.','भारतीय संविधानातील मूलभूत कर्तव्ये स्पष्ट करा.')]]}
function mentorPrompt(i){const el=document.getElementById('question'),prompt=mentorPrompts()[i];if(el&&prompt){el.value=prompt[1];el.focus();}}
function mentorSourceList(x){return (x.sources||[]).map(s=>{
 const title=E(s.title||L('Reference','संदर्भ')),ref=s.source_reference&&s.source_reference!==s.title&&s.source_reference!==s.url?' · '+E(s.source_reference):'';
 return '<li>'+(/^https?:\/\//i.test(s.url||'')?'<a href="'+E(s.url)+'" target="_blank" rel="noopener noreferrer">'+title+' ↗</a>':title)+ref+'</li>';
 }).join('')}
function mentorMessages(){
 if(!S.chat.length)return `<section class="mentor-welcome">${mentorAvatar()}<strong class="mentor-welcome-name">Mivo</strong><span class="mentor-role">${L('Your AI study mentor','तुमचा AI अभ्यास मार्गदर्शक')}</span><h2>${L('What are we learning today?','आज आपण काय शिकणार?')}</h2><p>${L('Ask an MPSC question, explore a concept, or solve an aptitude problem.','MPSC प्रश्न विचारा, संकल्पना समजून घ्या किंवा गणित सोडवा.')}</p><div class="mentor-prompts">${mentorPrompts().map((p,i)=>`<button type="button" id="mentorPrompt${i}" onclick="mentorPrompt(${i})"><strong>${E(p[0])}</strong><span>${E(p[1])}</span></button>`).join('')}</div></section>`;
 return S.chat.map((x,i)=>{
  if(x.who==='user')return `<article class="mentor-message student-message"><div class="mentor-message-body"><span class="mentor-author">${L('You','तुम्ही')}</span><div class="bubble user">${E(x.text)}</div></div></article>`;
  const sources=mentorSourceList(x),quotes=(x.sources||[]).flatMap(s=>(s.supporting_quotes||[]).map(q=>`<p>${E(q)}</p>`)).join('');
  return `<article class="mentor-message bot-message">${mentorAvatar()}<div class="mentor-message-body"><span class="mentor-author">Mivo</span><div class="bubble">${x.pending?`<div class="mentor-thinking" role="status" aria-label="${L('Mivo is checking sources','मिवो संदर्भ तपासत आहे')}"><span></span><span></span><span></span><small>${L('Checking sources…','संदर्भ तपासत आहे…')}</small></div>`:E(x.text)}${sources?`<div class="mentor-source-list"><strong>${L('Sources','संदर्भ')}</strong><ul>${sources}</ul></div>`:''}${quotes?`<details class="mentor-quotes mini"><summary>${L('Supporting source passages','समर्थन करणारे मूळ उतारे')}</summary>${quotes}</details>`:''}${x.mode?`<p class="mentor-mode mini">${E(tutorMode(x.mode))}</p>`:''}</div>${x.pending?'':`<button type="button" class="mentor-text-action" onclick="mentorCopy(${i})">${L('Copy answer','उत्तर कॉपी करा')}</button><details class="mentor-report"><summary>${L('Report answer','उत्तर नोंदवा')}</summary><p>${L('Send the first 2,000 characters of this answer to Mentrix for review. Do not submit personal information.','उत्तरातील पहिली २,००० अक्षरे तपासणीसाठी मेंट्रिक्सकडे पाठवा. वैयक्तिक माहिती पाठवू नका.')}</p><button class="btn ghost" type="button" onclick="reportMivo(this,${i})">${L('Send report','तक्रार पाठवा')}</button></details>`}</div></article>`;
 }).join('');
}
function mentorScreen(status){return `<h1>${t('tutor')}</h1><p class="sub">${L('Learn in Marathi or English with source-backed help.','मराठी किंवा इंग्रजीत संदर्भाधारित मार्गदर्शन मिळवा.')}</p>
 <section class="card mentor-card tutor-card"><header class="mentor-header"><div class="mentor-profile">${mentorAvatar()}<div><h2 id="mentor-title">Mivo</h2><p>${L('AI study mentor','AI अभ्यास मार्गदर्शक')}</p></div></div><div class="mentor-toolbar"><button type="button" class="btn ghost" id="mentor-download" onclick="mentorDownload()">${L('Download chat','संवाद डाउनलोड करा')}</button><button type="button" class="btn ghost" id="mentor-clear" onclick="mentorClear()">${L('New chat','नवीन संवाद')}</button></div></header>
 <p class="mini mentor-quota" id="tutor-quota" aria-live="polite">${E(tutorQuotaText(status.tutor_quota))}</p><div class="chat mentor-chat" id="chatlog" role="log" aria-label="${L('Tutor conversation','मार्गदर्शक संवाद')}" aria-live="polite">${mentorMessages()}</div>
 <div class="mentor-composer"><form class="chatinput mentor-form" onsubmit="askTutor(event)"><textarea id="question" class="input mentor-question" aria-label="${E(t('ask'))}" rows="2" minlength="3" maxlength="1000" required placeholder="${E(t('ask'))}" onkeydown="mentorKeydown(event)"></textarea><button id="tutor-send" class="btn" ${tutorPending()?'disabled':''}>${t('send')} <span aria-hidden="true">➜</span></button></form>
 ${status.free_generation_enabled?`<label class="mentor-consent mini"><input type="checkbox" id="tutor-external"> <span>${L('Use external AI for this question. Your question and public excerpts may be shared with the provider. Do not include personal information.','या प्रश्नासाठी बाह्य AI वापरा. प्रश्न व सार्वजनिक उतारे सेवा पुरवठादाराकडे जाऊ शकतात. वैयक्तिक माहिती देऊ नका.')}</span></label>`:''}
 <p class="mini mentor-hint">${L('Each question is answered independently. Enter to send · Shift+Enter for a new line.','प्रत्येक प्रश्नाला स्वतंत्र उत्तर मिळते. Enter पाठवण्यासाठी · Shift+Enter नवीन ओळीसाठी.')}</p><p class="mini mentor-action-status" id="mentor-action-status" role="status"></p></div></section>`}
function mentorControls(){for(const id of ['mentor-download','mentor-clear']){const el=document.getElementById(id);if(el)el.disabled=tutorPending()||!S.chat.length}}
function mentorKeydown(event){if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();if(!tutorPending())event.target.form.requestSubmit()}}
function mentorPlain(x){return [x.text,...(x.mode?[tutorMode(x.mode)]:[]),...(x.sources||[]).map(s=>[s.title,s.source_reference,s.url,...(s.supporting_quotes||[])].filter(Boolean).join('\n'))].join('\n\n')}
function mentorStatus(message){const el=document.getElementById('mentor-action-status');if(el)el.textContent=message}
async function mentorCopy(i){const x=S.chat[i];if(!x||x.pending)return;try{await navigator.clipboard.writeText(mentorPlain(x));mentorStatus(L('Answer copied.','उत्तर कॉपी झाले.'))}catch(_){mentorStatus(L('Could not copy automatically. Select and copy the answer instead.','आपोआप कॉपी झाले नाही. उत्तर निवडून कॉपी करा.'))}}
function mentorDownload(){if(tutorPending()||!S.chat.length)return;const content=S.chat.map(x=>(x.who==='user'?L('You','तुम्ही'):'Mivo')+'\n'+mentorPlain(x)).join('\n\n────────\n\n');const url=URL.createObjectURL(new Blob(['Mentrix · Mivo\n\n',content],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='mentrix-mivo-chat.txt';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function mentorClear(){if(tutorPending()||!S.chat.length)return;if(!confirm(L('Clear this conversation from the page? Download it first if you want to keep it.','हा संवाद हटवायचा? जतन करायचा असल्यास आधी डाउनलोड करा.')))return;S.chat=[];updateTutorChat();mentorStatus('');document.getElementById('question')?.focus()}
// Focus tool: elapsed time is measured against a wall-clock deadline, not
// number of timer ticks. No fabricated study achievements or background alerts.
let focusState={account:null,duration:25*60,remaining:25*60,deadline:null};
function focusAccount(){return S.me?.id??S.me?.email??S.token??null}
function focusResetState(){focusState={account:null,duration:25*60,remaining:25*60,deadline:null}}
function focusSync(){const account=focusAccount();if(focusState.account!==account){focusResetState();focusState.account=account}if(focusState.deadline!==null){focusState.remaining=Math.max(0,Math.ceil((focusState.deadline-Date.now())/1000));if(!focusState.remaining)focusState.deadline=null}}
function focusFormat(n){return String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0')}
function focusPanel(){focusSync();return `<section class="card focus-card"><div><h2>${L('Focus session','एकाग्र अभ्यास')}</h2><p class="muted">${L('Set aside uninterrupted time for your next study task.','पुढील अभ्यासासाठी एकाग्र वेळ राखून ठेवा.')}</p><label class="mini" for="focus-duration">${L('Session length','सत्राचा कालावधी')}</label><select class="select" id="focus-duration" onchange="focusSet(this.value)" ${focusState.deadline!==null?'disabled':''}><option value="25" ${focusState.duration===1500?'selected':''}>25 ${L('min','मि.')}</option><option value="50" ${focusState.duration===3000?'selected':''}>50 ${L('min','मि.')}</option></select></div><div class="focus-clock"><div id="focus-time" class="focus-time" role="timer" aria-live="off">${focusFormat(focusState.remaining)}</div><div class="focus-actions"><button class="btn" id="focus-toggle" onclick="focusToggle()">${focusState.deadline!==null?L('Pause','थांबवा'):L('Start','सुरू करा')}</button><button class="btn ghost" onclick="focusReset()">${L('Reset','पुन्हा सुरू')}</button></div><div class="mini" id="focus-status" role="status">${focusState.remaining===0?L('Session complete!','सत्र पूर्ण!'):''}</div></div></section>`}
function focusSet(value){focusSync();if(focusState.deadline!==null||!['25','50'].includes(String(value)))return;focusState.duration=Number(value)*60;focusState.remaining=focusState.duration;focusUpdate()}
function focusToggle(){focusSync();if(focusState.deadline!==null)focusState.deadline=null;else{if(!focusState.remaining)focusState.remaining=focusState.duration;focusState.deadline=Date.now()+focusState.remaining*1000}focusUpdate()}
function focusReset(){focusSync();focusState.remaining=focusState.duration;focusState.deadline=null;focusUpdate()}
function focusUpdate(){const el=document.getElementById('focus-time');if(!el)return;focusSync();el.textContent=focusFormat(focusState.remaining);const toggle=document.getElementById('focus-toggle'),duration=document.getElementById('focus-duration'),status=document.getElementById('focus-status');if(toggle)toggle.textContent=focusState.deadline!==null?L('Pause','थांबवा'):L('Start','सुरू करा');if(duration)duration.disabled=focusState.deadline!==null;const message=focusState.remaining===0?L('Session complete!','सत्र पूर्ण!'):'';if(status&&status.textContent!==message)status.textContent=message}
setInterval(focusUpdate,250);

async function reportMivo(button,index){
 const message=S.chat[index];
 if(!message||message.who==='user'||message.pending)return;
 button.disabled=true;
 try{
  await api('/tutor/report','POST',{excerpt:Array.from(message.text).slice(0,2000).join('')});
  button.textContent=L('Report sent','तक्रार पाठवली');
 }catch(e){button.disabled=false;mentorStatus(e.message)}
}
async function readMivoReports(button){
 const box=button.nextElementSibling;
 button.disabled=true;
 try{
  const rows=await api('/admin/tutor-reports');
  box.replaceChildren();
  if(!rows.length)box.textContent=L('No reports','तक्रारी नाहीत');
  for(const r of rows){
   const p=document.createElement('p');p.style.overflowWrap='anywhere';
   p.textContent='#'+r.id+' · '+r.date.slice(0,10)+' · '+r.excerpt;box.append(p);
  }
 }catch(e){box.textContent=e.message}finally{button.disabled=false}
}
