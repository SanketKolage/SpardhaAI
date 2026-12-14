'use strict';
let coachExam='All MPSC',coachRequest=0;
const coachExams=['All MPSC','Rajyaseva','Group B','Group C','Talathi','Police Bharti','ZP','Forest Guard'];
function coachExamChange(exam){coachExam=exam;render();}
function coachSubjectLabel(s){
    const mr={'Polity':'राज्यशास्त्र','History':'इतिहास','Geography':'भूगोल','Mathematics':'गणित','Aptitude':'अभिक्षमता','Science':'विज्ञान','Economy':'अर्थव्यवस्था','Economics':'अर्थशास्त्र','Marathi':'मराठी','English':'इंग्रजी','Current Affairs':'चालू घडामोडी','Reasoning':'बुद्धिमत्ता'};
    return E(S.lang==='mr'?(mr[s]||s):s);
}
async function coach(){
    const seq=++coachRequest,exam=coachExam;
    const data=await api('/coach/overview?exam='+encodeURIComponent(exam));
    if(S.page!=='coach'||seq!==coachRequest)return;
    const focus=data.focus?coachSubjectLabel(data.focus):null;
    frame(`<span class="eyebrow">${L('MY STUDY COACH','माझा अभ्यास मार्गदर्शक')}</span><h1>${L('Know what to study next','पुढे काय अभ्यास करायचा ते ठरवा')}</h1><p class="sub">${L('Your next practice is selected from reviewed questions and actual performance. No guessed exam scores.','पुढील सराव पडताळलेले प्रश्न व तुमच्या प्रत्यक्ष कामगिरीवर आधारित आहे. अंदाजित परीक्षागुण दाखवले जात नाहीत.')}</p>
    <div class="field"><label for="coachExam">${L('Target exam','लक्ष्य परीक्षा')}</label><select id="coachExam" class="select" onchange="coachExamChange(this.value)">${coachExams.map(x=>`<option ${x===exam?'selected':''}>${E(x)}</option>`).join('')}</select></div>
    <div class="grid"><div class="card"><div class="label">${L('Questions due for revision','उजळणीसाठी प्रश्न')}</div><div class="stat">${data.due}</div><p class="mini">${L('Incorrect or scheduled for today','चुकलेले किंवा आजची उजळणी')}</p></div><div class="card"><div class="label">${L('New questions','नवीन प्रश्न')}</div><div class="stat">${data.unseen}</div><p class="mini">${L('Not attempted in recent history','अलीकडील इतिहासात न सोडवलेले')}</p></div><div class="card"><div class="label">${L('Bank coverage','प्रश्नसंचाची व्याप्ती')}</div><div class="stat">${data.attempted} / ${data.available}</div><p class="mini">${L('Distinct reviewed questions attempted','सोडवलेले वेगळे पडताळलेले प्रश्न')}</p></div></div>
    <div class="card" style="margin-top:20px"><h2>${L('Your next study session','तुमचे पुढील अभ्यास सत्र')}</h2><p>${!data.available?L('No reviewed questions for this exam yet. Try All MPSC.','या परीक्षेसाठी अद्याप पडताळलेले प्रश्न नाहीत. सर्व MPSC निवडा.'):data.due+data.unseen===0?L('You are caught up! Return when more reviews are due.','आजची उजळणी पूर्ण! पुढील उजळणीसाठी पुन्हा या.'):focus?L('Prioritize '+focus+' and reattempt due questions.','प्राधान्य: '+focus+' व उजळणीसाठीचे प्रश्न.'):L('Start with a balanced session to establish your baseline.','तुमची सध्याची पातळी समजण्यासाठी संतुलित सराव सुरू करा.')}</p>
    <div class="flex"><button class="btn" ${!data.due&&!data.unseen?'disabled':''} onclick="startCoachSession(this,'mixed')">${L('Start adaptive practice · up to 10','वैयक्तिक सराव · कमाल १० प्रश्न')}</button><button class="btn ghost" ${!data.due?'disabled':''} onclick="startCoachSession(this,'revision')">${L('Review due mistakes','आवश्यक उजळणी करा')}</button></div>
    <p class="muted">${L('Correct answers schedule reviews after 1, 3, 7, 14 and 30 days of demonstrated progress; incorrect answers are due immediately. Repeated same-day correct answers do not advance the interval.','योग्य उत्तरांनंतर १, ३, ७, १४ व ३० दिवसांनी उजळणी; चुकीचे उत्तर लगेच उजळणीसाठी येते. त्याच दिवशी वारंवार योग्य उत्तर दिल्याने अंतर वाढत नाही.')}</p></div>
    <div class="sectionline"><h2>${L('Subject-by-subject progress','विषयनिहाय प्रगती')}</h2></div><div class="card stack">${data.subjects.length?data.subjects.map(r=>`<div><div class="row"><strong>${coachSubjectLabel(r.subject)}</strong><span class="badge ${r.status==='needs_attention'?'warn':''}">${r.status==='needs_attention'?L('Needs attention','अधिक सराव हवाय'):r.status==='low_evidence'?L('More attempts needed','अधिक प्रश्न सोडवा'):r.status==='developing'?L('Developing','प्रगती सुरू'):L('Higher recent accuracy','अलीकडील अधिक अचूकता')}</span></div><div class="row"><span class="muted">${r.attempted} / ${r.available} ${L('attempted','प्रयत्न')} · ${r.due} ${L('due','उजळणी')}</span><strong>${r.accuracy===null?'—':r.accuracy+'%'}</strong></div>${r.accuracy===null?'':`<div class="progress"><i style="width:${r.accuracy}%"></i></div>`}</div>`).join(''):`<p class="muted">${L('No reviewed questions yet.','अद्याप पडताळलेले प्रश्न नाहीत.')}</p>`}</div>
    <div class="notice">${L('Rule-based coaching · Latest result per distinct question, up to 10,000 recent attempts. No external AI calls; accuracy is not a prediction of your MPSC score.','नियमाधारित मार्गदर्शन · प्रत्येक वेगळ्या प्रश्नाचा नवीनतम निकाल, कमाल १०,००० अलीकडील प्रयत्न. बाह्य AI नाही; अचूकता म्हणजे MPSC गुणांचा अंदाज नाही.')}</div>`);
}
async function startCoachSession(button,mode){
    button.disabled=true;const exam=coachExam,seq=coachRequest;
    try{const data=await api('/coach/session?exam='+encodeURIComponent(exam)+'&mode='+mode+'&count=10');
        if(S.page!=='coach'||seq!==coachRequest)return;
        if(!data.questions.length){alert(L('No questions due or available.','उजळणीचे किंवा उपलब्ध प्रश्न नाहीत.'));render();return;}
        S.quiz={mode:'practice',coach:true,nonce:crypto.randomUUID(),deadline:null,questions:data.questions,idx:0,answers:{},feedback:{},finished:false,started:Date.now()};
        go('practice');
    }catch(e){showError(e);}finally{button.disabled=false;}
}
