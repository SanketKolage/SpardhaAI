/* SpardhaAI content intelligence. All dynamic source text is escaped. */
const IQ={offset:0,reviewed:false};
function iqCounts(data){
  const entries=Object.entries(data||{}).sort((a,b)=>b[1]-a[1]);
  return entries.length?entries.map(([k,v])=>`<div class="task"><span>${E(k)}</span><strong>${Number(v)}</strong></div>`).join(''):`<p class="muted">${L('No evidence-bound records for this filter.','या निवडीसाठी स्रोताधारित नोंदी नाहीत.')}</p>`;
}
async function showStudentPatterns(exam='All MPSC'){
  try{
    let d=await api('/intelligence/patterns?exam='+encodeURIComponent(exam));
    const root=document.getElementById('studentPatterns');if(!root)return;
    root.innerHTML=`<h2>${L('Observed PYQ patterns','आधीच्या प्रश्नपत्रिकांचा कल')}</h2><p class="muted">${L('Reviewed source-bound records only. This is not a prediction of future exams.','फक्त पडताळलेल्या स्रोताधारित नोंदी. भविष्यातील परीक्षेचा अंदाज नाही.')}</p><strong>${d.verified_evidence_records} ${L('evidence-linked records','स्रोताशी जोडलेल्या नोंदी')}</strong><div class="grid two"><div><h3>${L('By subject','विषयनिहाय')}</h3>${iqCounts(d.subjects)}</div><div><h3>${L('By year','वर्षनिहाय')}</h3>${iqCounts(d.years)}</div></div>`;
  }catch(e){const el=document.getElementById('studentPatterns');if(el)el.textContent=e.message}
}
function intelligencePanel(d){
  let r=d.patterns.reviewed,p=d.patterns.pending;
  const names={percentage:'टक्केवारी',average:'सरासरी',ratio:'गुणोत्तर',discount:'सूट',interest:'व्याज',speed:'वेग',work:'काम व वेळ',series:'संख्या मालिका',profit:'नफा',fractions:'अपूर्णांक'};
  return `<section class="card" id="intelligencePanel"><h2>${L('Content intelligence','अभ्यास सामग्री विश्लेषण')}</h2>
  <p class="muted">${L('No paid APIs. Original generated practice remains private until explicitly reviewed, and is never treated as an official PYQ.','सशुल्क API नाहीत. तयार केलेले मूळ सराव प्रश्न स्पष्ट पडताळणीपर्यंत खाजगी राहतात; ते अधिकृत प्रश्न नाहीत.')}</p>
  <div class="grid"><div class="metric"><div class="label">${L('Reviewed source-linked','पडताळलेले स्रोताधारित')}</div><div class="stat">${r.count}</div></div><div class="metric"><div class="label">${L('Private evidence-linked','खाजगी स्रोताधारित')}</div><div class="stat">${p.count}</div></div><div class="metric"><div class="label">${L('Generated drafts / approved','तयार मसुदे / मंजूर')}</div><div class="stat">${d.generated_drafts} / ${d.generated_approved}</div></div></div>
  <div class="grid two"><div><h3>${L('Reviewed evidence by subject','पडताळलेले विषयनिहाय')}</h3>${iqCounts(r.subjects)}</div><div><h3>${L('Private evidence: detected aptitude patterns','खाजगी नोंदी: ओळखलेले गणिती प्रकार')}</h3>${iqCounts(p.topics)}<p class="mini">${L('Pending records guide draft selection only; no student-facing claims.','प्रलंबित नोंदी केवळ मसुदा निवडीसाठी.')}</p></div></div>
  <h3>${L('Original bilingual aptitude bank','मूळ द्विभाषिक गणित व बुद्धिमत्ता प्रश्नसंच')}</h3>
  <p class="muted">${L('Choose the 200-question fundamentals bank or 240 new Group C pattern-based questions across 12 templates. A separate numeric solver checks every answer and quantities in both languages. Not official PYQs. Review is required before publication.','१० प्रकारांतील २०० मूलभूत प्रश्न किंवा गट क च्या १२ प्रकारांतील २४० नवीन मूळ प्रश्न निवडा. स्वतंत्र गणिती पडताळणी दोन्ही भाषांतील अंक व उत्तरे तपासते. अधिकृत PYQ नाहीत; प्रकाशनापूर्वी पडताळणी आवश्यक.')}</p>
  <label>${L('Select bank','प्रश्नसंच निवडा')}<select id="catalogChoice" class="select" onchange="catalogBatch=null;catalogPreview()"><option value="spardha-original-aptitude-v1">${L('Fundamentals (200)','मूलभूत (२००)')}</option><option value="spardha-original-pyq-patterns-v2">${L('Group C PYQ patterns (240)','गट क प्रश्नपत्रिका प्रकार (२४०)')}</option><option value="mentrix-group-c-mains-v3">${L('Group C mains practice (200)','गट क मुख्य परीक्षा सराव (२००)')}</option></select></label><div class="flex"><button class="btn small" onclick="catalogStage(this)">${L('Stage selected private bank','निवडलेला प्रश्नसंच खाजगी तयार करा')}</button><button class="btn ghost small" onclick="catalogPreview(this)">${L('Preview next exact batch','पुढील प्रश्नांचा संच तपासा')}</button></div><div id="catalogReview" class="stack"></div>
  <h3>${L('Generate bilingual practice drafts','द्विभाषिक सराव मसुदे तयार करा')}</h3><form onsubmit="iqGenerate(event)" class="stack"><div class="grid two"><label>${L('Target exam','लक्ष्य परीक्षा')}<select name="exam" class="select">${['All MPSC','Rajyaseva','Group B','Group C','Group B/C','Talathi','Police Bharti','ZP','Forest Guard'].map(x=>`<option>${x}</option>`).join('')}</select></label><label>${L('Template','प्रश्न प्रकार')}<select name="topic" class="select"><option value="auto">${L('Auto — observed PYQ patterns','स्वयंचलित — प्रश्नपत्रिकेचा कल')}</option>${d.templates.map(t=>`<option value="${E(t)}">${E(S.lang==='mr'?names[t]||t:t)}</option>`).join('')}</select></label><label>${L('Difficulty','काठिण्य')}<select name="difficulty" class="select"><option value="mixed">${L('Mixed','मिश्र')}</option><option value="basic">${L('Basic','मूलभूत')}</option><option value="advanced">${L('Advanced','प्रगत')}</option></select></label><label>${L('Draft count (1–50)','मसुदे (१–५०)')}<input class="input" type="number" name="count" min="1" max="50" value="10" required></label></div><button class="btn" type="submit">${L('Generate private drafts','खाजगी मसुदे तयार करा')}</button></form>
  <button class="btn ghost small" onclick="iqGeo(this)">${L('Generate Maharashtra geography drafts from official bilingual sources','अधिकृत द्विभाषिक स्रोतांवरून महाराष्ट्र भूगोल मसुदे')}</button><p class="mini">${d.automatic_enabled?L('Automatic batch: up to 10 per day while the service is awake, stops at 100 pending.','स्वयंचलित: सेवा जागी असताना दररोज कमाल १०; १०० प्रलंबित झाल्यावर थांबते.'):L('Automatic daily batch disabled; manual generation available.','दररोज स्वयंचलित मसुदे बंद; हाताने तयार करता येतात.')}</p>
  <div class="row"><h3>${L('Generated question review','तयार प्रश्न पडताळणी')}</h3><select class="select" onchange="IQ.reviewed=this.value==='approved';IQ.offset=0;iqLoadDrafts()"><option value="pending" ${!IQ.reviewed?'selected':''}>${L('Pending','प्रलंबित')}</option><option value="approved" ${IQ.reviewed?'selected':''}>${L('Approved','मंजूर')}</option></select></div><div id="iqDrafts" class="stack"></div>
  <h3>${L('Official live source availability','अधिकृत थेट स्रोत उपलब्धता')}</h3><p class="mini">${L('Fetched on demand and cached for up to 12 hours; unavailable sources fail safely.','विनंतीवर आणलेले व १२ तासांपर्यंत कॅश; अनुपलब्ध स्रोत सुरक्षितपणे वगळले जातात.')}</p>
  ${d.live_sources.map(s=>`<div class="task"><div><a href="${E(s.url)}" target="_blank" rel="noopener noreferrer">${E(s.title)}</a><div class="mini">${s.error?L('Unavailable','अनुपलब्ध'):s.success?L('Last successful fetch','शेवटचे यशस्वी संकलन'):L('Not fetched since startup','सेवा सुरू झाल्यापासून आणलेले नाही')}${s.success?' · '+E(s.success):''}</div></div><button class="btn ghost small" onclick="iqFetch('${E(s.key)}',this)">${L('Check source','स्रोत तपासा')}</button></div>`).join('')}</section>`;
}
async function iqGenerate(e){
  e.preventDefault();const button=e.target.querySelector('button');button.disabled=true;
  try{const d=Object.fromEntries(new FormData(e.target));d.count=Number(d.count);
    let r=await api('/admin/intelligence/generate','POST',d);
    alert(L('Private drafts created: ','खाजगी मसुदे तयार: ')+r.created);IQ.reviewed=false;IQ.offset=0;render();
  }catch(err){alert(err.message)}finally{button.disabled=false}
}
async function iqLoadDrafts(){
  try{
    let d=await api('/admin/intelligence/drafts?offset='+IQ.offset+'&reviewed='+IQ.reviewed);
    const el=document.getElementById('iqDrafts');if(!el)return;
    el.innerHTML=`<div class="row"><button class="btn ghost small" ${IQ.offset===0?'disabled':''} onclick="IQ.offset=Math.max(0,IQ.offset-20);iqLoadDrafts()">←</button><span>${d.total?IQ.offset+1:0}–${Math.min(IQ.offset+20,d.total)} / ${d.total}</span><button class="btn ghost small" ${IQ.offset+20>=d.total?'disabled':''} onclick="IQ.offset+=20;iqLoadDrafts()">→</button></div>`+
      d.questions.map(q=>`<details id="iq-${q.id}"><summary>${E(q.en)} · ${E(q.subject)}</summary><p>${E(q.mr)}</p><ol>${q.options.map((o,i)=>`<li>${E(o)} ${i===q.correct?'✓':''}</li>`).join('')}</ol><p>${E(q.explanation_en)}</p><p>${E(q.explanation_mr)}</p><p class="mini">${E(q.source)}</p>${q.reviewed?`<button class="btn ghost small" onclick="unpublishQuestion(${q.id})">${L('Unpublish','अप्रकाशित करा')}</button>`:`<form class="stack" onsubmit="iqApprove(event,${q.id})"><label><input type="checkbox" name="bilingual" required> ${L('I checked both languages and choices','दोन्ही भाषा व पर्याय तपासले')}</label><label><input type="checkbox" name="solution" required> ${L('I checked the answer and explanation','उत्तर व स्पष्टीकरण तपासले')}</label><label><input type="checkbox" name="origin" required> ${L('This is generated practice, not an official PYQ','हा तयार सराव प्रश्न आहे, अधिकृत PYQ नाही')}</label><button class="btn small">${L('Approve practice question','सराव प्रश्न मंजूर करा')}</button></form>`}</details>`).join('');
  }catch(e){const el=document.getElementById('iqDrafts');if(el)el.textContent=e.message}
}
async function iqApprove(e,id){e.preventDefault();let f=new FormData(e.target),button=e.target.querySelector('button');button.disabled=true;
  try{await api('/admin/intelligence/drafts/'+id+'/approve','POST',{checked_bilingual:f.has('bilingual'),checked_solution:f.has('solution'),confirmed_not_official:f.has('origin')});render()}
  catch(err){alert(err.message);button.disabled=false}
}
async function iqFetch(key,button){button.disabled=true;try{let s=await api('/admin/intelligence/refresh/'+key,'POST');alert(s.success&&!s.error ? L('Source available: ','स्रोत उपलब्ध: ')+s.success : L('Source unavailable, safely skipped.','स्रोत अनुपलब्ध; सुरक्षितपणे वगळला.'));render()}catch(e){alert(e.message);button.disabled=false}}

async function iqGeo(button){button.disabled=true;try{let r=await api('/admin/intelligence/generate-geography','POST');alert(L('New private geography drafts: ','नवीन खाजगी भूगोल मसुदे: ')+r.created);render()}catch(e){alert(e.message);button.disabled=false}}

let catalogBatch=null;
function chosenCatalog(){return document.getElementById("catalogChoice")?.value||"spardha-original-aptitude-v1"}
async function catalogStage(button){
  button.disabled=true;try{let r=await api('/admin/practice-catalog/stage?catalog_id='+encodeURIComponent(chosenCatalog()),'POST',{});alert(L('Private drafts added: ','खाजगी मसुदे जोडले: ')+r.created);await catalogPreview()}catch(e){alert(e.message)}finally{button.disabled=false}
}
async function catalogPreview(button){
  if(button)button.disabled=true;catalogBatch=null;
  const el=document.getElementById('catalogReview');if(!el)return;
  try{
    const choice=chosenCatalog();let d=await api('/admin/practice-catalog/preview?catalog_id='+encodeURIComponent(choice));if(choice!==chosenCatalog())return;catalogBatch=d;
    el.innerHTML=`<p><strong>${d.staged}/${d.catalog_total}</strong> ${L('staged · approved: ','संचित · मंजूर: ')}${d.approved} · ${L('modified and held: ','बदललेले व रोखलेले: ')}${d.held_modified}</p>`+
      d.questions.map(q=>`<details><summary>${E(q.en)}</summary><p>${E(q.mr)}</p><ol>${q.options.map((o,i)=>`<li>${E(o)} ${i===q.correct?'✓':''}</li>`).join('')}</ol><p>${E(q.explanation_en)}</p><p>${E(q.explanation_mr)}</p><p class="mini">${E(q.source)}</p></details>`).join('')+
      (d.questions.length?`<form class="stack" onsubmit="catalogApprove(event)"><label><input type="checkbox" name="bilingual" required> ${L('I reviewed both languages and choices for this exact batch','या नेमक्या संचातील दोन्ही भाषा व पर्याय तपासले')}</label><label><input type="checkbox" name="solution" required> ${L('I checked the answers and explanations','उत्तरे व स्पष्टीकरण तपासले')}</label><label><input type="checkbox" name="origin" required> ${L('Original practice, not official PYQs','मूळ सराव, अधिकृत PYQ नाहीत')}</label><button class="btn small">${L('Approve these questions: ','हे प्रश्न मंजूर करा: ')}${d.questions.length}</button></form>`:`<p>${L('No exact pending catalog questions.','प्रलंबित अचूक प्रश्न नाहीत.')}</p>`);
  }catch(e){el.textContent=e.message}finally{if(button)button.disabled=false}
}
async function catalogApprove(event){
  event.preventDefault();if(!catalogBatch)return;
  const d=catalogBatch,f=new FormData(event.target),b=event.target.querySelector('button');b.disabled=true;
  try{const r=await api('/admin/practice-catalog/approve','POST',{catalog_id:d.catalog,ids:d.questions.map(q=>q.id),digest:d.digest,checked_bilingual:f.has('bilingual'),checked_solution:f.has('solution'),confirmed_not_official:f.has('origin')});alert(L('Original practice approved: ','मूळ सराव मंजूर: ')+r.approved);await catalogPreview()}catch(e){alert(e.message);b.disabled=false}
}
