"use strict";
(()=>{
 const $=id=>document.getElementById(id);
 let admin=false,busy=false,state=null,plan=null,selected=new Set();
 const msg=s=>$("portable-status").textContent=s;
 const fmt=n=>n==null?"Unknown":n>=1024**3?(n/1024**3).toFixed(2)+" GiB":n>=1024**2?(n/1024**2).toFixed(1)+" MiB":n.toLocaleString()+" bytes";
 const key=x=>x.type+":"+x.id+"@"+x.version;
 async function request(path,body,raw=false){
   const response=await fetch(path,body===undefined?{cache:"no-store"}:{method:"POST",headers:{"Content-Type":raw?"application/zip":"application/json"},body:raw?body:JSON.stringify(body)});
   const result=await response.json();if(!response.ok)throw Error(typeof result.detail==="string"?result.detail:"Transfer failed");return result;
 }
 function controls(){
   const exp=state?.staged?.export,imp=state?.staged?.import;
   const prepared=exp?.size_bytes!=null||exp?.interrupted,uploaded=imp?.size_bytes!=null||imp?.interrupted;
   $("portable-prepare").disabled=!admin||busy||prepared||!selected.size||!$("portable-rights").checked;
   $("portable-upload").disabled=!admin||busy||uploaded||!$("portable-file").files[0];
   $("portable-review").disabled=busy||imp?.size_bytes==null;
   $("portable-clear-import").disabled=busy;
   $("portable-clear-export").disabled=busy;
   $("portable-confirm").disabled=!admin||busy||!plan?.fits||!plan?.reader_ready;
   $("portable-export-staged").hidden=!prepared;
   $("portable-download").hidden=exp?.size_bytes==null;
   $("portable-import-staged").hidden=!uploaded;
   $("portable-export-size").textContent=exp?.interrupted?"Interrupted transfer; clear before retrying.":fmt(exp?.size_bytes);
   $("portable-import-size").textContent=imp?.interrupted?"Interrupted transfer; clear before retrying.":fmt(imp?.size_bytes);
   $("portable-selection").textContent=selected.size+" of 16 selected · "+fmt((state?.available??[]).filter(x=>selected.has(key(x))).reduce((sum,x)=>sum+x.size_bytes,0));
 }
 function draw(){
   const box=$("portable-available");box.replaceChildren();
   const available=state?.available??[];
   const keys=new Set(available.map(key));selected=new Set([...selected].filter(x=>keys.has(x)));
   for(const item of available){
     const label=document.createElement("label"),input=document.createElement("input");label.className="ag-check-row";
     input.type="checkbox";input.checked=selected.has(key(item));
     input.addEventListener("change",()=>{if(input.checked){if(selected.size>=16){input.checked=false;controls();$("portable-selection").textContent+=" · Deselect a resource to add another.";return;}selected.add(key(item));}else selected.delete(key(item));controls();});
     label.append(input,document.createTextNode(" "+item.name+" · "+fmt(item.size_bytes)));box.append(label);
   }
   if(!available.length)box.textContent="No resources to export. Install a custom theme or a supported archive first.";
   controls();
 }
 async function refresh(){state=await request("/api/admin/portable");draw();}
 function invalidate(){plan=null;$("portable-plan").hidden=true;controls();}
 async function perform(fn){
   if(!admin||busy)return;busy=true;controls();
   try{await fn();}catch(e){msg(e.message);}
   finally{await reloadTransfers();}
 }
 async function reloadTransfers(){
   const retry=$("portable-reload");
   retry.disabled=true;
   try{
     await refresh();
     busy=false;
     $("portable-stale").hidden=true;
   }catch{
     $("portable-stale").hidden=false;
   }finally{retry.disabled=false;controls();}
 }
 $("portable-reload").addEventListener("click",reloadTransfers);
 $("portable-rights").addEventListener("change",controls);
 $("portable-file").addEventListener("change",controls);
 $("portable-export-form").addEventListener("submit",e=>{e.preventDefault();if($("portable-prepare").disabled)return;perform(async()=>{
   const choices=state.available.filter(x=>selected.has(key(x))).map(({type,id,version})=>({type,id,version}));
   msg("Preparing ZIP…");
   await request("/api/admin/portable/export",{choices,confirmed:true});
   msg("ZIP prepared. Download it, then clear the temporary server copy.");
 });});
 $("portable-upload-form").addEventListener("submit",e=>{e.preventDefault();if($("portable-upload").disabled)return;perform(async()=>{
   invalidate();msg("Uploading local package…");
   await request("/api/admin/portable/upload",$("portable-file").files[0],true);
   $("portable-file").value="";msg("Upload complete. Verify and review before importing.");
 });});
 $("portable-review").addEventListener("click",()=>perform(async()=>{
   invalidate();msg("Checking files and storage…");
   plan=await request("/api/admin/portable/review");
   const items=$("portable-items");items.replaceChildren();
   for(const item of plan.items){const p=document.createElement("p");p.textContent=item.name+" · "+item.state;items.append(p);}
   $("portable-space").textContent="New content: "+fmt(plan.new_bytes)+". "+(!plan.reader_ready?"Start Kiwix first. ":!plan.fits?"Insufficient free Library space. ":"Ready for confirmation. ")+"Omitted: "+plan.omissions.join("; ")+".";
   $("portable-plan").hidden=false;msg("Files verified. Import only from a trusted source.");
 }));
 $("portable-confirm").addEventListener("click",async()=>{
   const reviewed=plan;
   if($("portable-confirm").disabled||!reviewed)return;
   if(!await confirmPortalAction("Only import files from a trusted source. Existing resources will be kept.","Import resources",$("portable-confirm")))return;
   if(plan!==reviewed||$("portable-confirm").disabled)return;
   await perform(async()=>{
     invalidate();msg("Importing resources…");
     await request("/api/admin/portable/import",{fingerprint:reviewed.fingerprint,confirmed:true});
     msg("Import complete. Clear the uploaded ZIP when finished.");
   });
 });
 for(const kind of ["export","import"])$("portable-clear-"+kind).addEventListener("click",async event=>{
   if(!await confirmPortalAction("Remove the temporary "+kind+" ZIP from this server? Installed resources will stay in place.","Clear ZIP",event.currentTarget))return;
   await perform(async()=>{
     await request("/api/admin/portable/clear/"+kind,{});if(kind==="import")invalidate();
     msg("Temporary ZIP cleared.");
   });
 });
 // Reader packages are separate from data ZIPs; no extra page or account.
 let readerState=null,readerJob=null,readerBusy=false,readerTimer=null;
 const readerBase="/api/admin/portable-reader";
 const readerMsg=s=>$("reader-transfer-status").textContent=s;
 const readerActive=()=>readerJob&&["queued","running"].includes(readerJob.state);
 function readerControls(){
   const exp=readerState?.export,imp=readerState?.import;
   const hasExp=exp?.size_bytes!=null||exp?.interrupted,hasImp=imp?.size_bytes!=null||imp?.interrupted;
   const disabled=readerBusy||readerActive()||!readerState;
   $("reader-prepare").disabled=disabled||hasExp||!$("reader-rights").checked;
   $("reader-upload").disabled=disabled||hasImp||!$("reader-file").files[0];
   $("reader-install").disabled=disabled||imp?.size_bytes==null;
   $("reader-export-staged").hidden=!hasExp;
   $("reader-download").hidden=exp?.size_bytes==null;
   $("reader-import-staged").hidden=!hasImp;
   $("reader-import-size").textContent=imp?.interrupted?"Interrupted upload; clear before retrying.":fmt(imp?.size_bytes);
   $("reader-clear-import").disabled=disabled;
   $("reader-clear-export").disabled=disabled;
 }
 async function refreshReader(){
   clearTimeout(readerTimer);
   try{
     readerState=await request(readerBase);
     const jobs=await request("/api/admin/jobs");
     readerJob=jobs.filter(j=>j.module==="kiwix"&&["portable-reader-export","portable-reader-import"].includes(j.action)).sort((a,b)=>b.id-a.id)[0]||null;
     $("reader-transfer-controls").hidden=false;
     if(readerActive())readerMsg(readerJob.stage||"Reader transfer queued…");
     else if(readerJob?.state==="failed"||readerJob?.state==="interrupted")readerMsg("Kiwix transfer failed. Check compatibility, free space and app status before retrying.");
     else if(readerJob?.state==="succeeded"&&readerJob.action==="portable-reader-import")readerMsg("Kiwix is ready. Import the resource ZIP below.");
     else if(readerState.export.size_bytes!=null)readerMsg("Kiwix ZIP prepared. Download it and clear the temporary copy.");
     else readerMsg("Prepare or import the separate reader ZIP.");
     if(readerActive()&&!document.hidden&&$("portable-reader-section").open)readerTimer=setTimeout(refreshReader,1500);
   }catch(e){readerState=null;$("reader-transfer-controls").hidden=true;readerMsg(e.message);}
   readerControls();
 }
 async function readerPerform(fn){
   if(!admin||readerBusy||readerActive())return;
   readerBusy=true;readerControls();
   try{await fn();}catch(e){readerMsg(e.message);readerBusy=false;readerControls();return;}
   readerBusy=false;await refreshReader();
 }
 function syncReader(){
   clearTimeout(readerTimer);
   if(admin&&!readerBusy&&!document.hidden&&$("portable-reader-section").open)refreshReader();
 }
 $("portable-reader-section").addEventListener("toggle",syncReader);
 document.addEventListener("visibilitychange",syncReader);
 $("reader-rights").addEventListener("change",readerControls);
 $("reader-file").addEventListener("change",readerControls);
 $("reader-export-form").addEventListener("submit",e=>{e.preventDefault();if($("reader-prepare").disabled)return;
   readerPerform(async()=>{readerMsg("Preparing Kiwix ZIP…");await request(readerBase+"/jobs",{action:"export",confirmed:true});});
 });
 $("reader-upload-form").addEventListener("submit",e=>{e.preventDefault();if($("reader-upload").disabled)return;
   readerPerform(async()=>{readerMsg("Uploading Kiwix ZIP…");await request(readerBase+"/upload",$("reader-file").files[0],true);$("reader-file").value="";});
 });
 $("reader-install").addEventListener("click",async()=>{
   if($("reader-install").disabled)return;
   if(!await confirmPortalAction("AfterGrid will check the package against this release and install Kiwix offline.","Install Kiwix",$("reader-install")))return;
   if($("reader-install").disabled)return;
   await readerPerform(async()=>{
     readerMsg("Verifying and installing Kiwix…");await request(readerBase+"/jobs",{action:"import",confirmed:true});
   });
 });
 for(const kind of ["import","export"])$("reader-clear-"+kind).addEventListener("click",async event=>{
   if(!await confirmPortalAction("Remove the temporary Kiwix "+kind+" ZIP? Installed resources will stay in place.","Clear ZIP",event.currentTarget))return;
   await readerPerform(()=>request(readerBase+"/clear/"+kind,{}));
 });
 request("/api/status").then(async s=>{
   admin=!!s.admin&&!s.recovery_core_only&&!s.recovery_offline&&!s.recovery_maintenance;
   $("portable-admin").hidden=!admin;
   if(!admin){msg("Sign in as administrator outside recovery mode.");return;}
   busy=true;controls();msg("");await reloadTransfers();
   syncReader();
 }).catch(e=>msg(e.message));
})();
