/* Evidence import stays private. Resume by selecting the same manifest again;
   the server checks exact identities and treats previously applied rows as no-ops. */
function contentQualityPanel(){
 return `<section class="card" id="contentQualityPanel"><h2>${L('PYQ source quality and review queue','प्रश्नपत्रिका स्रोत गुणवत्ता व पडताळणी')}</h2>
 <p class="muted">${L('Document and final-key matches do not establish OCR accuracy or owner approval. Evidence attachment and preparation never publish questions.','दस्तऐवज व अंतिम उत्तरतालिका जुळली तरी OCR शुद्धता किंवा मालकाची मंजुरी सिद्ध होत नाही. येथे प्रश्न प्रकाशित होत नाहीत.')}</p>
 <button class="btn small" id="cqRefresh" onclick="loadContentQuality()">${L('View evidence counts','पुरावा संख्या पहा')}</button><div id="cqStats" aria-live="polite"></div>
 <h3>${L('Stage a complete review bundle','संपूर्ण तपासणी संच तयार करा')}</h3>
 <p class="muted">${L('One upload attaches matching evidence, prepares up to 100 private questions and opens their exact review preview. Nothing is published until you approve separately.','एकाच फाइलमधून जुळणारा पुरावा, 100 पर्यंत खाजगी प्रश्न व अचूक पूर्वावलोकन तयार होते. स्वतंत्र मंजुरीशिवाय प्रकाशन होत नाही.')}</p>
 <input type="file" id="cqBundleFile" accept=".json,application/json" onchange="clearPreparedPreview()"><button class="btn small" id="cqBundleButton" onclick="stageReviewBundle()">${L('Stage and preview (private)','खाजगी संच व पूर्वावलोकन')}</button>
 <h3>${L('Attach source evidence','स्रोत पुरावा जोडा')}</h3><input type="file" id="cqEvidence" accept=".json,application/json"><button class="btn small" id="cqEvidenceButton" onclick="importContentQuality('evidence')">${L('Attach evidence privately','खाजगी पुरावा जोडा')}</button>
 <h3>${L('Prepare source-checked drafts','स्रोत तपासलेले मसुदे तयार करा')}</h3><input type="file" id="cqPrepared" accept=".json,application/json"><button class="btn small" id="cqPreparedButton" onclick="importContentQuality('prepared')">${L('Prepare private questions','खाजगी प्रश्न तयार करा')}</button>
 <p id="cqProgress" role="status" aria-live="polite"></p>
 <h3>${L('Owner approval of prepared PYQs','तयार प्रश्नांना मालकाची मंजुरी')}</h3>
 <p class="muted">${L('Select the exact source-checked manifest. Review the matched paper, key, questions and explanations; publication requires a separate explicit decision.','अचूक स्रोत-तपासणी केलेली फाइल निवडा. पेपर, उत्तरतालिका, प्रश्न आणि स्पष्टीकरण तपासा. स्वतंत्र स्पष्ट मंजुरीनंतरच प्रकाशन होईल.')}</p>
 <input type="file" id="cqPublishFile" accept=".json,application/json" onchange="clearPreparedPreview()">
 <button class="btn small" id="cqPreviewButton" onclick="previewPreparedPublication()">${L('Preview exact batch (no publication)','अचूक संच पहा (प्रकाशन नाही)')}</button>
 <div id="cqPublishPreview"></div><p id="cqPublishStatus" role="status" aria-live="polite"></p></section>`;
}
async function loadContentQuality(){
 const host=document.getElementById('cqStats');if(!host)return;
 host.textContent=L('Loading…','लोड होत आहे…');
 try{const s=await api('/admin/content-quality');const labels={publisher_pair_byte_match_ocr_pending:L('Official paper + final key matched; OCR review required','अधिकृत पेपर व अंतिम उत्तरतालिका जुळली; OCR तपासणी बाकी'),publisher_key_match_paper_unconfirmed:L('Official key matched; paper unconfirmed','अधिकृत उत्तरतालिका जुळली; पेपर अपुष्ट'),supplied_key_row_correspondence_ocr_pending:L('Supplied final key / publisher viewer row; OCR review required','पुरविलेल्या उत्तरतालिकेतील जुळणारी नोंद; OCR तपासणी बाकी'),printed_compilation_only:L('Printed answer suggestion; no official verification','छापील उत्तराचा अंदाज; अधिकृत पडताळणी नाही'),mirror_key_suggestion:L('Mirror key suggestion only','प्रतिलिपी उत्तराचा अंदाज'),no_final_key:L('No final key confirmed','अंतिम उत्तरतालिका अपुष्ट'),missing_structured_evidence:L('Missing structured source evidence','स्रोत पुरावा नाही')};
 host.innerHTML=Object.entries(s.evidence_status).map(([k,n])=>`<p>${E(labels[k]||k)}: <strong>${n}</strong></p>`).join('')+
 `<p>${L('Candidate state','मसुदा स्थिती')}: ${E(Object.entries(s.candidate_status).map(([k,n])=>k+': '+n).join(' · '))}</p><p>${L('Converted with evidence','पुराव्यासह तयार मसुदे')}: ${Object.values(s.converted_evidence).reduce((a,b)=>a+b,0)}</p><p>${L('Duplicate or ambiguous OCR flags (not removed)','दुबार किंवा संदिग्ध OCR नोंदी (वगळलेल्या नाहीत)')}: ${(s.evidence_flags?.duplicate_text_review||0)} / ${(s.evidence_flags?.ambiguous_source_locator||0)}</p>`;
 }catch(e){host.textContent=e.message;}
}
let cqBusy=false;
async function importContentQuality(mode){
 if(cqBusy||cqPublicationBusy)return;
 const evidence=mode==='evidence',file=document.getElementById(evidence?'cqEvidence':'cqPrepared')?.files[0],progress=document.getElementById('cqProgress');
 if(!file){progress.textContent=L('Choose a JSON manifest first.','प्रथम JSON फाइल निवडा.');return;}
 let done=0,changed=0,unchanged=0,skipped=0;const size=evidence?50:25;
 cqBusy=true;const buttons=[document.getElementById('cqEvidenceButton'),document.getElementById('cqPreparedButton')];buttons.forEach(b=>b.disabled=true);
 try{
 if(file.size>32*1024*1024)throw Error('Manifest too large (32 MiB limit).');
 const parsed=JSON.parse(await file.text());if(!Array.isArray(parsed.records)||!parsed.records.length)throw Error('Expected a nonempty records array');
 for(let i=0;i<parsed.records.length;i+=size){
 progress.textContent=`${done}/${parsed.records.length} · ${changed} changed · ${unchanged} already applied · ${skipped} existing published unchanged · 0 published`;
 const r=await api('/admin/content-quality/'+(evidence?'attach-evidence':'prepare'),'POST',{records:parsed.records.slice(i,i+size),...(evidence&&parsed.skip_published===true?{skip_published:true}:{})});
 done+=Math.min(size,parsed.records.length-i);changed+=evidence?r.attached:r.prepared;unchanged+=evidence?r.unchanged:r.already;skipped+=r.skipped_published||0;
 }
 progress.textContent=`Complete: ${done}/${parsed.records.length} · ${changed} changed · ${unchanged} already applied · ${skipped} existing published unchanged · 0 published`;
 await loadContentQuality();
 }catch(e){progress.textContent=`Stopped after ${done} records (${changed} changed): ${e.message}. Retry the same manifest after resolving the error.`;}
 finally{cqBusy=false;buttons.forEach(b=>b.disabled=false);}
}

let cqPublication=null,cqPublicationBusy=false;
function clearPreparedPreview(){
 cqPublication=null;const host=document.getElementById('cqPublishPreview');if(host)host.replaceChildren();
}
async function previewPreparedPublication(){
 if(cqPublicationBusy||cqBusy)return;
 clearPreparedPreview();
 const file=document.getElementById('cqPublishFile')?.files[0],status=document.getElementById('cqPublishStatus');
 if(!file){status.textContent=L('Select the exact prepared JSON first.','प्रथम तयार JSON निवडा.');return;}
 const button=document.getElementById('cqPreviewButton');cqPublicationBusy=true;button.disabled=true;
 try{
  if(file.size>3*1024*1024)throw Error('Publication manifest must be at most 3 MiB.');
  const parsed=JSON.parse(await file.text());
  if(!Array.isArray(parsed.records)||parsed.records.length<1||parsed.records.length>100)throw Error('Expected 1–100 prepared records.');
  status.textContent=L('Checking stored question and source matches…','जतन केलेले प्रश्न व स्रोत तपासत आहे…');
  const r=await api('/admin/content-quality/publication-preview','POST',{records:parsed.records});
  if(document.getElementById('cqPublishFile')?.files[0]!==file)return;
  renderPreparedPreview(parsed.records,r);
  status.textContent=L('Preview ready. Nothing has been published.','पूर्वावलोकन तयार. काहीही प्रकाशित नाही.');
 }catch(e){status.textContent=e.message;}
 finally{cqPublicationBusy=false;button.disabled=false;}
}
async function confirmPreparedPublication(){
 if(cqPublicationBusy||cqBusy||!cqPublication)return;
 const status=document.getElementById('cqPublishStatus'),batch=cqPublication;
 if(!document.getElementById('cqAcceptChecks')?.checked||!document.getElementById('cqAcceptRights')?.checked){status.textContent=L('Both explicit review and rights confirmations are required.','तपासणी व अधिकारांची स्पष्ट पुष्टी आवश्यक आहे.');return;}
 if(!confirm(L('Publish '+batch.count+' exact source-checked questions to students?','स्रोत तपासलेले '+batch.count+' अचूक प्रश्न विद्यार्थ्यांसाठी प्रकाशित करायचे?')))return;
 const button=document.getElementById('cqPublishButton');button.disabled=true;cqPublicationBusy=true;
 try{
  const result=await api('/admin/content-quality/publish-prepared','POST',{records:batch.records,preview_digest:batch.digest,accepts_documented_checks:true,confirms_redistribution_rights:true,approves_publication:true});
  clearPreparedPreview();status.textContent=L('Published: ','प्रकाशित: ')+result.published;
  await loadContentQuality();
 }catch(e){status.textContent=e.message;clearPreparedPreview();}
 finally{cqPublicationBusy=false;button.disabled=false;}
}

function renderPreparedPreview(records,r){
  cqPublication={records:records,digest:r.preview_digest,count:r.count};
  document.getElementById('cqPublishPreview').innerHTML=
   `<p><strong>${r.count}</strong> ${L('private questions eligible for owner decision. Nothing published.','खाजगी प्रश्न मंजुरीसाठी पात्र. काहीही प्रकाशित नाही.')}</p>
   ${r.questions.map(x=>`<details><summary>${E(x.year)} · Q${x.number} · ${E(x.question.subject)} · ${E(x.question.en)}</summary>
    <p>${E(x.question.mr)}</p><ol>${x.question.options.map((o,i)=>`<li>${E(o)}${i===x.question.correct?' ✓':''}</li>`).join('')}</ol>
    <p>${E(x.question.explanation_en)}</p><p>${E(x.question.explanation_mr)}</p><p>${E(x.key_reference)} · ${L('Paper page','पेपर पान')} ${x.page}</p>
    <a target="_blank" rel="noopener noreferrer" href="${E(x.paper_url)}">${L('Official paper','अधिकृत प्रश्नपत्रिका')}</a> · <a target="_blank" rel="noopener noreferrer" href="${E(x.key_url)}">${L('Official final key','अधिकृत अंतिम उत्तरतालिका')}</a></details>`).join('')}
    <p><label><input type="checkbox" id="cqAcceptChecks"> ${L('I accept the documented delegated paper, bilingual text, options, explanations and final-key checks for every question in this exact batch.','या अचूक संचातील प्रत्येक प्रश्नासाठी दस्तऐवजीकृत प्रतिनिधीने केलेली प्रश्नपत्रिका, द्विभाषिक मजकूर, पर्याय, स्पष्टीकरण आणि अंतिम उत्तरतालिका तपासणी मी स्वीकारतो.')}</label></p>
    <p><label><input type="checkbox" id="cqAcceptRights"> ${L('I confirm commercial redistribution rights for these questions.','या प्रश्नांच्या व्यावसायिक पुनर्वितरणाचे अधिकार असल्याची मी पुष्टी करतो.')}</label></p>
    <button class="btn" id="cqPublishButton" onclick="confirmPreparedPublication()">${L('Approve and publish this exact batch','या अचूक संचाला मंजुरी देऊन प्रकाशित करा')}</button>`;

}
async function stageReviewBundle(){
 if(cqBusy||cqPublicationBusy)return;
 clearPreparedPreview();
 const input=document.getElementById('cqBundleFile'),file=input?.files[0],status=document.getElementById('cqPublishStatus'),button=document.getElementById('cqBundleButton');
 if(!file){status.textContent=L('Select the combined bundle JSON first.','प्रथम संयुक्त JSON फाइल निवडा.');return;}
 cqPublicationBusy=true;button.disabled=true;input.disabled=true;
 try{
  if(file.size>3*1024*1024)throw Error('Manifest must be at most 3 MiB.');
  const parsed=JSON.parse(await file.text());
  if(!Array.isArray(parsed.records)||parsed.records.length<1||parsed.records.length>100||parsed.records.some(r=>!r.evidence||!r.question))throw Error('Expected 1–100 combined evidence and question records.');
  status.textContent=L('Staging and checking exact matches…','पुरावा व प्रश्न तपासत आहे…');
  const result=await api('/admin/content-quality/stage-bundle','POST',{records:parsed.records});
  const records=parsed.records.map(({evidence,...row})=>row);
  renderPreparedPreview(records,result);
  status.textContent=L('Private review ready. Newly prepared: ','खाजगी तपासणी तयार. नवीन प्रश्न: ')+result.prepared+' · '+L('Already prepared: ','आधी तयार: ')+result.already+' · '+L('Nothing published.','काहीही प्रकाशित नाही.');
  await loadContentQuality();
 }catch(e){status.textContent=L('Bundle not staged: ','संच तयार झाला नाही: ')+e.message;}
 finally{cqPublicationBusy=false;button.disabled=false;input.disabled=false;}
}
