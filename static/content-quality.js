/* Evidence import stays private. Resume by selecting the same manifest again;
   the server checks exact identities and treats previously applied rows as no-ops. */
function contentQualityPanel(){
 return `<section class="card" id="contentQualityPanel"><h2>${L('PYQ source quality and review queue','प्रश्नपत्रिका स्रोत गुणवत्ता व पडताळणी')}</h2>
 <p class="muted">${L('Document and final-key matches do not establish OCR accuracy or owner approval. Evidence attachment and preparation never publish questions.','दस्तऐवज व अंतिम उत्तरतालिका जुळली तरी OCR शुद्धता किंवा मालकाची मंजुरी सिद्ध होत नाही. येथे प्रश्न प्रकाशित होत नाहीत.')}</p>
 <button class="btn small" id="cqRefresh" onclick="loadContentQuality()">${L('View evidence counts','पुरावा संख्या पहा')}</button><div id="cqStats" aria-live="polite"></div>
 <h3>${L('Attach source evidence','स्रोत पुरावा जोडा')}</h3><input type="file" id="cqEvidence" accept=".json,application/json"><button class="btn small" id="cqEvidenceButton" onclick="importContentQuality('evidence')">${L('Attach evidence privately','खाजगी पुरावा जोडा')}</button>
 <h3>${L('Prepare source-checked drafts','स्रोत तपासलेले मसुदे तयार करा')}</h3><input type="file" id="cqPrepared" accept=".json,application/json"><button class="btn small" id="cqPreparedButton" onclick="importContentQuality('prepared')">${L('Prepare private questions','खाजगी प्रश्न तयार करा')}</button>
 <p id="cqProgress" role="status" aria-live="polite"></p></section>`;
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
 if(cqBusy)return;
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
