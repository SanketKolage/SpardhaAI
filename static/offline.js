'use strict';
const key='spardha_public_review_v1';let lang='en';
function renderOffline(){
 const mr=lang==='mr';document.documentElement.lang=lang;
 const e=id=>document.getElementById(id);
 e('heading').textContent=mr?'इंटरनेट उपलब्ध नाही':'You are offline';
 e('description').textContent=mr?'खाते, नवीन प्रश्न आणि देयकांसाठी इंटरनेट आवश्यक. जतन केलेल्या सार्वजनिक उजळणी कार्डांनाच प्रवेश आहे.':'Reconnect for your account, new questions or payments. Only saved public review cards are available. These are offline snapshots, not updated official answers.';
 e('clear').textContent=mr?'जतन केलेली कार्डे हटवा':'Clear saved cards';e('retry').textContent=mr?'पुन्हा प्रयत्न करा':'Reconnect';
 const root=e('cards');root.replaceChildren();let saved;
 try{saved=JSON.parse(localStorage.getItem(key)||'null')}catch{}
 if(!saved||!Array.isArray(saved.cards)||typeof saved.saved_at!=='string'){root.textContent=mr?'जतन केलेली कार्डे नाहीत.':'No saved review cards yet. Complete the public daily challenge online and select Save review cards.';return}
 const note=document.createElement('p');note.textContent=(mr?'जतन केले: ':'Saved: ')+saved.saved_at;root.append(note);
 for(const q of saved.cards.slice(0,3)){if(!q||typeof q!=='object')continue;const card=document.createElement('section'),heading=document.createElement('h2'),ex=document.createElement('p'),b=document.createElement('button'),src=document.createElement('p');heading.textContent=String(mr?q.mr:q.en);ex.textContent=String(mr?q.explanation_mr:q.explanation_en);src.textContent=(mr?'स्रोत: ':'Source: ')+String(q.source);ex.hidden=true;src.hidden=true;b.textContent=mr?'उत्तर पहा':'Reveal explanation';b.onclick=()=>{ex.hidden=!ex.hidden;src.hidden=ex.hidden;b.textContent=ex.hidden?(mr?'उत्तर पहा':'Reveal explanation'):(mr?'उत्तर लपवा':'Hide explanation')};card.append(heading,b,ex,src);root.append(card)}
}
document.getElementById('en').onclick=()=>{lang='en';renderOffline()};document.getElementById('mr').onclick=()=>{lang='mr';renderOffline()};document.getElementById('clear').onclick=()=>{localStorage.removeItem(key);renderOffline()};renderOffline();
