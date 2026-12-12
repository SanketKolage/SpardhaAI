'use strict';
document.getElementById('start').onclick=async()=>{
 const f=document.getElementById('bundle').files[0],status=document.getElementById('status'),button=document.getElementById('start');
 if(!f)return;button.disabled=true;
 try{
  const d=JSON.parse(await f.text());
  if(typeof d.token!=='string'||!Array.isArray(d.pages)||!Array.isArray(d.candidates))throw Error('Invalid setup bundle');
  const total=d.pages.length+d.candidates.length;let done=0,pcount=0,ccount=0;
  for(const key of ['pages','candidates'])for(let i=0;i<d[key].length;i+=50){
    const batch=d[key].slice(i,i+50);
    let res=await fetch('/api/import-setup',{method:'POST',headers:{'Content-Type':'application/json','X-Ingest-Token':d.token},body:JSON.stringify({[key]:batch})});
    if(!res.ok)throw Error('Import stopped at '+done+' records (HTTP '+res.status+'). Already saved batches are safe to retry.');
    const r=await res.json();pcount+=r.pages_inserted;ccount+=r.candidates_inserted;done+=batch.length;
    status.textContent='Processed '+done+' / '+total+' · new pages '+pcount+' · new candidates '+ccount;
  }
  status.textContent='Import complete. Processed '+done+' records · new pages '+pcount+' · new candidates '+ccount+'. All remain private drafts.';
 }catch(e){status.textContent=e.message;}finally{button.disabled=false;}
};
