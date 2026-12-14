'use strict';
// Source-bound owner review panel. All writes go through the admin API.
const RB={offset:0,status:'pending',year:'',selected:null,loading:false,priority:false};
function bankListPath(){return '/admin/review-bank?limit=20&offset='+RB.offset+'&status='+encodeURIComponent(RB.status)+'&year='+encodeURIComponent(RB.year)+'&priority='+Boolean(RB.priority)}
function questionDiagram(q){
  const d=q?.diagram;
  if(!d||typeof d.data_uri!=='string'||!/^data:image\/png;base64,[A-Za-z0-9+/]+={0,2}$/.test(d.data_uri))return '';
  return `<figure class="question-diagram"><img src="${E(d.data_uri)}" alt="${E(S.lang==='mr'?d.alt_mr:d.alt_en)}" loading="lazy"></figure>`;
}
function reviewBankPanel(bank,readiness){
  const b=bank||{rows:[],total:0},r=readiness||{};
  return `<section class="card" id="reviewBankPanel">
    <div class="row"><div><h2>${L('Source-bound MPSC review bank','मूळ प्रश्नपत्रिका पडताळणी')}</h2><p class="muted">${L('Private import and explicit owner review. Catalog hashes protect the staged transcription.','खाजगी आयात व मालकाकडून स्वतंत्र पडताळणी. हॅश मूळ नोंदीची अखंडता तपासतात.')}</p></div><span class="badge warn">${L('Owner approval required','मालकाची मंजुरी आवश्यक')}</span></div>
    <div class="grid"><div class="metric"><div class="label">${L('Catalog','प्रश्न संच')}</div><strong>${r.catalog_total??0}</strong></div><div class="metric"><div class="label">${L('Staged privately','खाजगी आयात')}</div><strong>${r.staged??0}</strong></div><div class="metric"><div class="label">${L('Published by owner','मंजूर प्रश्न')}</div><strong>${r.published_source_bound??0}</strong></div></div>
    <p class="muted">${r.catalog_direct_viewer??0} ${L('publisher-viewer matches','आयोगाच्या उत्तरतालिकेशी जुळलेले')} · ${r.catalog_mirror_only??0} ${L('mirror-only; official key reference required','प्रत उपलब्ध; अधिकृत संदर्भ आवश्यक')}</p>
    <div class="notice">${r.commercial_launch_approved?L('Commercial checkout ready:','व्यावसायिक देयक तयार:'):L('Commercial launch remains blocked:','व्यावसायिक प्रारंभ बाकी:')} ${r.database_postgresql?L('PostgreSQL connected','PostgreSQL जोडलेले'):L('persistent PostgreSQL required','स्थायी PostgreSQL आवश्यक')} · ${r.account_email_configured?L('email configured','ईमेल तयार'):L('email verification setup required','ईमेल पडताळणी सेटअप आवश्यक')} · ${r.live_billing_readiness?.ready?L('live checkout ready','प्रत्यक्ष देयक तयार'):L('live checkout closed','प्रत्यक्ष देयक बंद')} · ${L('owner content and policy sign-off','सामग्री व धोरणाची अंतिम मंजुरी')}</div>
    ${r.catalog_installed?'<span class="badge">'+L('Private catalog installed','खाजगी प्रश्न संच स्थापित')+'</span>':`<div class="field"><label for="reviewCatalogFile">${L('Install the private catalog JSON first','प्रथम खाजगी संच JSON आयात करा')}</label><input type="file" id="reviewCatalogFile" accept=".json"></div><button class="btn" onclick="installReviewCatalog()">${L('Install owner catalog','मालकाचा संच आयात करा')}</button>`}
    <div class="field"><label for="reviewBankFiles">${L('Private review-bank JSON files (not public content)','खाजगी पडताळणी JSON फाइल')}</label><input type="file" id="reviewBankFiles" multiple accept=".json"></div><button class="btn" id="reviewBankUpload" onclick="stageReviewBank()">${L('Stage private package','खाजगी संच आयात करा')}</button><p id="reviewBankProgress" class="muted" aria-live="polite"></p>
    <hr><h3>${L('Import individual offline review decisions','ऑफलाइन स्वतंत्र पडताळणी निर्णय आयात करा')}</h3>
    <p class="muted">${L('Use the private review kit. Only fully checked text-only publisher-evidence decisions qualify. Preview first; no draft is published until you confirm.','खाजगी पडताळणी संच वापरा. सर्व बाबी स्वतंत्रपणे तपासलेल्या मजकूर प्रश्नांनाच मंजुरी देता येते. पूर्वावलोकनानंतर पुष्टी आवश्यक.')}</p>
    <div class="field"><label for="offlineReviewFile">${L('Exported owner-decisions JSON','निर्यात केलेली मालक निर्णय JSON')}</label><input id="offlineReviewFile" type="file" accept=".json,application/json" onchange="clearOfflineReview()"></div>
    <button class="btn ghost" id="offlinePreview" onclick="previewOfflineReview()">${L('Preview decisions (no publication)','निर्णयांचे पूर्वावलोकन (प्रकाशन नाही)')}</button>
    <div id="offlineReviewResult" aria-live="polite"></div>
    <hr><p>${r.priority_direct_text_pending??0} ${L('pending text-only records with publisher-viewer key evidence. These still require individual review.','आयोगाच्या उत्तरतालिकेच्या संदर्भासह मजकूर नोंदी; स्वतंत्र पडताळणी आवश्यक.')}</p><form class="flex" onsubmit="filterReviewBank(event)"><select name="year" class="select"><option value="">${L('All years','सर्व वर्षे')}</option>${[2025,2024,2023,2022,2021,2019,2018].map(y=>`<option value="${y}" ${RB.year===String(y)?'selected':''}>${y}</option>`).join('')}</select><select name="status" class="select">${['pending','published','withdrawn','all'].map(v=>`<option value="${v}" ${RB.status===v?'selected':''}>${v}</option>`).join('')}</select><label class="task"><input type="checkbox" name="priority" ${RB.priority?'checked':''}> ${L('Strongest evidence: recent, text-only','प्राधान्य: अलीकडील, मजकूर व आयोगाचा संदर्भ')}</label><button class="btn ghost small">${L('Filter','फिल्टर')}</button></form>
    <div class="row"><span>${b.total} ${L('matching records','जुळणारे प्रश्न')}</span><div class="flex"><button class="btn ghost small" ${RB.offset<=0?'disabled':''} onclick="reviewBankPage(-1)">←</button><button class="btn ghost small" ${RB.offset+b.rows.length>=b.total?'disabled':''} onclick="reviewBankPage(1)">→</button></div></div>
    <div class="stack">${b.rows.length?b.rows.map(x=>`<div class="task"><span><strong>MPSC ${E(x.year)} · Q${x.number}</strong> · ${E(x.subject)}${x.has_diagram?' · '+L('Diagram','आकृती'):''}${x.evidence_hold?' · '+L('Evidence hold','संदर्भ तपासणी बाकी'):''}<br><span class="muted">${x.evidence_status==='official_publisher_viewer_agreed'?L('Publisher viewer matched','आयोगाच्या उत्तरतालिकेशी जुळलेले'):L('Mirror-only evidence','प्रत संदर्भ')}</span></span><span class="badge ${x.status==='published'?'':'warn'}">${E(x.status)}</span><button class="btn small ghost" data-review-key="${E(x.item_key)}" onclick="openReviewBank(this.dataset.reviewKey)">${L('Inspect','तपासा')}</button></div>`).join(''):`<p class="muted">${L('No records for this filter. Stage the private package first.','या फिल्टरसाठी प्रश्न नाहीत. प्रथम खाजगी संच आयात करा.')}</p>`}</div>
    <div id="reviewBankDetail"></div></section>`;
}
function filterReviewBank(e){e.preventDefault();const f=new FormData(e.target);RB.year=String(f.get('year')||'');RB.status=String(f.get('status')||'pending');RB.priority=f.has('priority');RB.offset=0;RB.selected=null;render();}
function reviewBankPage(delta){RB.offset=Math.max(0,RB.offset+delta*20);RB.selected=null;render();}
function bankBatch(x){
  if(!x||typeof x.catalog_version!=='string'||!Array.isArray(x.records)||!x.records.length||x.records.length>25||x.records.some(r=>!r||typeof r!=='object'||Array.isArray(r)))throw Error(L('Invalid review package file.','अवैध पडताळणी संच फाइल.'));
  return x;
}
async function stageReviewBank(){
  if(RB.loading)return;
  const button=document.getElementById('reviewBankUpload'),progress=document.getElementById('reviewBankProgress');
  let processed=0,added=0;
  try{
    const files=Array.from(document.getElementById('reviewBankFiles').files||[]);
    if(!files.length||files.length>30||files.some(f=>f.size>5*1024*1024))throw Error(L('Choose 1–30 private JSON files, each under 5 MB.','५ MB पेक्षा कमी अशा १–३० खाजगी JSON फाइल निवडा.'));
    RB.loading=true;button.disabled=true;const batches=[];
    for(const f of files)batches.push(bankBatch(JSON.parse(await f.text())));
    for(const b of batches){const r=await api('/admin/review-bank/stage','POST',b);processed+=b.records.length;added+=r.inserted;if(progress)progress.textContent=L('Privately staged ','खाजगी आयात ')+added+' / '+processed;}
    alert(L('Private staging complete. Nothing published. New records: ','खाजगी आयात पूर्ण. कोणताही प्रश्न प्रकाशित नाही. नवीन नोंदी: ')+added);RB.offset=0;render();
  }catch(e){alert(e.message+(processed?' · '+L('Already processed: ','प्रक्रिया झालेल्या नोंदी: ')+processed:''));}
  finally{RB.loading=false;if(button)button.disabled=false;}
}
async function openReviewBank(key){
  try{
    const item=await api('/admin/review-bank/'+encodeURIComponent(key));if(S.page!=='admin')return;
    RB.selected=item;const q=item.question,e=item.evidence;const box=document.getElementById('reviewBankDetail');if(!box)return;
    const direct=item.evidence_status==='official_publisher_viewer_agreed';
    box.innerHTML=`<hr><h3>MPSC ${E(item.year)} · Set A · Q${item.number}</h3>
      <p><strong>${L('Original source','मूळ स्रोत')}</strong> ${E(e.paper)} · p.${e.page}<br>${E(e.key)} · p.${e.key_page}<br><a href="${E(e.evidence_url)}" target="_blank" rel="noopener noreferrer">${L('Answer-key evidence','उत्तरतालिकेचा संदर्भ')}</a></p>
      <p class="muted">${direct?L('Publisher viewer matched; PDF binary authenticity and owner checks remain separate.','आयोगाच्या उत्तरतालिकेशी जुळलेले; मूळ PDF व मालकाची पडताळणी वेगळी.'):L('Supplied and mirror keys match; locate and independently check the official MPSC key before approval.','प्रत जुळते; मंजुरीपूर्वी आयोगाची अधिकृत उत्तरतालिका स्वतंत्रपणे तपासा.')}</p>
      <h4>${E(q.en)}</h4><h4>${E(q.mr)}</h4>${questionDiagram(q)}
      <ol>${e.options_en.map((v,i)=>`<li class="${i===item.correct?'review-correct':''}">${E(v)} / ${E(e.options_mr[i])}${i===item.correct?' · '+L('Recorded key','नोंदवलेले उत्तर'):''}</li>`).join('')}</ol>
      <p class="muted">${L('The answer key does not provide detailed reasoning.','उत्तरतालिकेत सविस्तर स्पष्टीकरण नाही.')}</p>
      ${item.evidence_hold?'<p class="notice">'+L('Publication blocked: correct the source evidence before approval. ','प्रकाशन बंद: मंजुरीपूर्वी मूळ संदर्भ दुरुस्त करा. ')+E(item.evidence_hold)+'</p>':item.status==='published'?'<p class="badge">'+L('Published after owner review','मालकाच्या पडताळणीनंतर प्रकाशित')+'</p>':`<form class="stack" onsubmit="approveReviewBank(event)">
      <label class="task"><input type="checkbox" name="paper" required> ${L('I inspected the original paper and booklet.','मी मूळ प्रश्नपत्रिका व संच तपासला.')}</label>
      <label class="task"><input type="checkbox" name="text" required> ${L('I checked both languages and all four options.','मी दोन्ही भाषा व चारही पर्याय तपासले.')}</label>
      <label class="task"><input type="checkbox" name="key" required> ${L('I verified the final official answer key and correct option.','मी अधिकृत अंतिम उत्तरतालिका व योग्य पर्याय तपासला.')}</label>
      <label class="task"><input type="checkbox" name="rights" required> ${L('I confirm SpardhaAI may use this material commercially.','SpardhaAI या सामग्रीचा व्यावसायिक वापर करू शकते याची मी खात्री करतो.')}</label>
      ${item.has_diagram?`<label class="task"><input type="checkbox" name="diagram" required> ${L('I checked the diagram against the original.','मी आकृती मूळ प्रश्नपत्रिकेशी तपासली.')}</label>`:''}
      <div class="field"><label>${L('Official MPSC key document reference','आयोगाच्या अधिकृत उत्तरतालिकेचा संदर्भ')} ${direct?'('+L('optional','ऐच्छिक')+')':'('+L('required','आवश्यक')+')'}</label><input type="url" class="input" name="reference" placeholder="https://mpsc.gov.in/..." ${direct?'':'required'}></div>
      <button class="btn" type="submit">${L('Approve and publish this question','हा प्रश्न मंजूर करून प्रकाशित करा')}</button></form>`}`;
    box.scrollIntoView({behavior:'smooth',block:'start'});
  }catch(e){alert(e.message);}
}
async function approveReviewBank(e){
  e.preventDefault();const item=RB.selected;if(!item)return;
  if(!confirm(L('Publish this exact question for students after your review?','आपल्या पडताळणीनंतर हा प्रश्न विद्यार्थ्यांसाठी प्रकाशित करायचा?')))return;
  const f=new FormData(e.target);const button=e.target.querySelector('button[type=submit]');if(button)button.disabled=true;
  try{
    await api('/admin/review-bank/'+encodeURIComponent(item.item_key)+'/approve','POST',{digest:item.digest,checked_paper:f.has('paper'),checked_options_and_text:f.has('text'),checked_final_key:f.has('key'),checked_content_rights:f.has('rights'),checked_diagram:f.has('diagram'),official_key_reference:String(f.get('reference')||'')});
    RB.selected=null;render();
  }catch(err){alert(err.message);}finally{if(button)button.disabled=false;}
}

async function installReviewCatalog(){
  const file=document.getElementById('reviewCatalogFile')?.files?.[0];if(!file)return alert(L('Select the private catalog JSON','खाजगी संच JSON निवडा'));
  if(!confirm(L('Install this private, immutable catalog? Use only the owner review package.','हा खाजगी संच स्थापित करायचा? फक्त मालकाचा संच वापरा.')))return;
  try{if(file.size>200000)throw Error('Catalog too large');const v=JSON.parse(await file.text());await api('/admin/review-bank/catalog','POST',v);render();}
  catch(e){alert(e.message);}
}

let offlineReview=null,offlineBusy=false;
const ownerChecks=['checked_paper','checked_options_and_text','checked_final_key','checked_content_rights'];
function offlineDecisionBatches(v){
  if(!v||v.catalog_version!=='mpsc-set-a-batch32'||!Array.isArray(v.records)||!v.records.length||v.records.length>100)throw Error(L('Expected 1–100 individually reviewed decisions.','१–१०० स्वतंत्र निर्णय आवश्यक.'));
  const keys=new Set();
  for(const r of v.records){
    if(!r||typeof r!=='object'||!/^20[0-9]{2}:A:(?:[1-9]|[1-9][0-9]|100)$/.test(r.item_key)||!(/^[a-f0-9]{64}$/.test(r.digest))||ownerChecks.some(k=>r[k]!==true)||keys.has(r.item_key))throw Error(L('Missing individual review, duplicate key or invalid digest.','स्वतंत्र पडताळणी अपूर्ण, दुबार प्रश्न किंवा हॅश अवैध.'));
    keys.add(r.item_key);
  }
  const batches=[];for(let i=0;i<v.records.length;i+=25)batches.push({catalog_version:v.catalog_version,records:v.records.slice(i,i+25)});
  return batches;
}
function clearOfflineReview(){offlineReview=null;const el=document.getElementById('offlineReviewResult');if(el)el.textContent='';}
async function previewOfflineReview(){
  if(offlineBusy)return;
  clearOfflineReview();const el=document.getElementById('offlineReviewResult'),btn=document.getElementById('offlinePreview');const input=document.getElementById('offlineReviewFile');
  try{
    const file=input?.files?.[0];if(!file||file.size>200000)throw Error(L('Select an owner-decision JSON file under 200 KB.','२०० KB पेक्षा कमी निर्णय JSON निवडा.'));
    offlineBusy=true;btn.disabled=true;
    const batches=offlineDecisionBatches(JSON.parse(await file.text()));let eligible=0,already=0,keys=[];
    for(const b of batches){const r=await api('/admin/review-bank/approve-batch','POST',{...b,confirm_publication:false});eligible+=r.eligible;already+=r.already_published;keys.push(...r.records.map(x=>x.item_key));}
    if(document.getElementById('offlineReviewFile')!==input||input.files?.[0]!==file)return;
    offlineReview={batches,eligible,already};
    el.innerHTML='<p><strong>'+eligible+' '+L('eligible for publication','प्रकाशनासाठी पात्र')+' · '+already+' '+L('already published','पूर्वी प्रकाशित')+'</strong></p><p>'+E(keys.join(', '))+'</p><p>'+L('All decisions matched the pinned catalog. If you personally checked each listed question and its rights, confirm publication.','सर्व निर्णय मूळ नोंदींशी जुळले. प्रत्येक प्रश्न व वापराचे हक्क स्वतः तपासले असल्यास प्रकाशनाची पुष्टी करा.')+'</p>'+(eligible?'<button class="btn" onclick="publishOfflineReview()">'+L('Confirm publication of these exact decisions','याच निर्णयांचे प्रकाशन निश्चित करा')+'</button>':'');
  }catch(e){el.textContent=e.message;}
  finally{offlineBusy=false;if(btn)btn.disabled=false;}
}
async function publishOfflineReview(){
  if(offlineBusy||!offlineReview)return;
  const pending=offlineReview;if(!confirm(L('Publish these individually reviewed questions for students? This will not mark any other draft reviewed.','स्वतंत्रपणे तपासलेले हेच प्रश्न विद्यार्थ्यांसाठी प्रकाशित करायचे? इतर मसुदे मंजूर होणार नाहीत.')))return;
  const el=document.getElementById('offlineReviewResult');offlineBusy=true;offlineReview=null;let count=0,completed=0;
  try{
    for(const b of pending.batches){const r=await api('/admin/review-bank/approve-batch','POST',{...b,confirm_publication:true});count+=r.published;completed+=b.records.length;el.textContent=L('Published ','प्रकाशित ')+count+' · '+completed+'/'+pending.batches.reduce((n,b)=>n+b.records.length,0);}
    alert(L('Publication complete. New questions: ','प्रकाशन पूर्ण. नवीन प्रश्न: ')+count);render();
  }catch(e){el.textContent=e.message+' · '+L('Newly published before interruption: ','व्यत्ययापूर्वी प्रकाशित: ')+count+' · '+L('Preview the same file again to resume safely.','पुन्हा याच संचाचे पूर्वावलोकन करा.');}
  finally{offlineBusy=false;}
}
