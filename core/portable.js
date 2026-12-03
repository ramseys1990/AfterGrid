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
   $("portable-selection").textContent=selected.size+" selected · "+fmt((state?.available??[]).filter(x=>selected.has(key(x))).reduce((sum,x)=>sum+x.size_bytes,0));
 }
 function draw(){
   const box=$("portable-available");box.replaceChildren();
   const available=state?.available??[];
   const keys=new Set(available.map(key));selected=new Set([...selected].filter(x=>keys.has(x)));
   for(const item of available){
     const label=document.createElement("label"),input=document.createElement("input");label.className="ag-check-row";
     input.type="checkbox";input.checked=selected.has(key(item));
     input.addEventListener("change",()=>{if(input.checked){if(selected.size>=16){input.checked=false;return;}selected.add(key(item));}else selected.delete(key(item));controls();});
     label.append(input,document.createTextNode(" "+item.name+" · "+fmt(item.size_bytes)));box.append(label);
   }
   if(!available.length)box.textContent="No installed transferable themes or exact indexed catalog archives.";
   controls();
 }
 async function refresh(){state=await request("/api/admin/portable");draw();}
 function invalidate(){plan=null;$("portable-plan").hidden=true;controls();}
 async function perform(fn){
   if(!admin||busy)return;busy=true;controls();
   try{await fn();}catch(e){msg(e.message);}
   finally{busy=false;try{await refresh();}catch(e){msg(e.message);}controls();}
 }
 $("portable-rights").addEventListener("change",controls);
 $("portable-file").addEventListener("change",controls);
 $("portable-export-form").addEventListener("submit",e=>{e.preventDefault();if($("portable-prepare").disabled)return;perform(async()=>{
   const choices=state.available.filter(x=>selected.has(key(x))).map(({type,id,version})=>({type,id,version}));
   msg("Preparing and checking selected bytes…");
   await request("/api/admin/portable/export",{choices,confirmed:true});
   msg("ZIP prepared. Download it, then clear the temporary server copy.");
 });});
 $("portable-upload-form").addEventListener("submit",e=>{e.preventDefault();if($("portable-upload").disabled)return;perform(async()=>{
   invalidate();msg("Uploading local package…");
   await request("/api/admin/portable/upload",$("portable-file").files[0],true);
   $("portable-file").value="";msg("Upload complete. Verify and review before importing.");
 });});
 $("portable-review").addEventListener("click",()=>perform(async()=>{
   invalidate();msg("Checking all package bytes and local storage…");
   plan=await request("/api/admin/portable/review");
   const items=$("portable-items");items.replaceChildren();
   for(const item of plan.items){const p=document.createElement("p");p.textContent=item.name+" · "+item.state;items.append(p);}
   $("portable-space").textContent="New content: "+fmt(plan.new_bytes)+". "+(!plan.reader_ready?"Start Kiwix first. ":!plan.fits?"Insufficient free Library space. ":"Ready for confirmation. ")+"Omitted: "+plan.omissions.join("; ")+".";
   $("portable-plan").hidden=false;msg("Package bytes verified. Confirm only if you trust its source.");
 }));
 $("portable-confirm").addEventListener("click",()=>{if($("portable-confirm").disabled)return;perform(async()=>{
   const reviewed=plan;
   if(!await confirmPortalAction("Import the verified data from this trusted package? Existing resources will be kept."))return;
   invalidate();msg("Importing through the local Library and Appearance controls…");
   await request("/api/admin/portable/import",{fingerprint:reviewed.fingerprint,confirmed:true});
   msg("Import complete. Open Library or Appearance; clear the temporary uploaded ZIP.");
 });});
 for(const kind of ["export","import"])$("portable-clear-"+kind).addEventListener("click",()=>perform(async()=>{
   if(!await confirmPortalAction("Clear only the temporary "+kind+" transfer? Installed resources remain unchanged."))return;
   await request("/api/admin/portable/clear/"+kind,{});if(kind==="import")invalidate();
   msg("Temporary transfer cleared.");
 }));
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
     else if(readerJob?.state==="failed"||readerJob?.state==="interrupted")readerMsg("Reader transfer not completed. Check compatibility, storage and application status before retrying.");
     else if(readerJob?.state==="succeeded"&&readerJob.action==="portable-reader-import")readerMsg("Kiwix is ready. Import the resource ZIP below.");
     else if(readerState.export.size_bytes!=null)readerMsg("Kiwix ZIP prepared. Download it and clear the temporary copy.");
     else readerMsg("Prepare or import the separate reader ZIP.");
     if(readerActive()&&$("portable-reader-section").open)readerTimer=setTimeout(refreshReader,1500);
   }catch(e){readerState=null;$("reader-transfer-controls").hidden=true;readerMsg(e.message);}
   readerControls();
 }
 async function readerPerform(fn){
   if(!admin||readerBusy||readerActive())return;
   readerBusy=true;readerControls();
   try{await fn();}catch(e){readerMsg(e.message);readerBusy=false;readerControls();return;}
   readerBusy=false;await refreshReader();
 }
 $("portable-reader-section").addEventListener("toggle",()=>{
   if(admin&&$("portable-reader-section").open)refreshReader();
   else clearTimeout(readerTimer);
 });
 $("reader-rights").addEventListener("change",readerControls);
 $("reader-file").addEventListener("change",readerControls);
 $("reader-export-form").addEventListener("submit",e=>{e.preventDefault();if($("reader-prepare").disabled)return;
   readerPerform(async()=>{readerMsg("Preparing reviewed reader package…");await request(readerBase+"/jobs",{action:"export",confirmed:true});});
 });
 $("reader-upload-form").addEventListener("submit",e=>{e.preventDefault();if($("reader-upload").disabled)return;
   readerPerform(async()=>{readerMsg("Uploading Kiwix ZIP…");await request(readerBase+"/upload",$("reader-file").files[0],true);$("reader-file").value="";});
 });
 $("reader-install").addEventListener("click",()=>{if($("reader-install").disabled)return;readerPerform(async()=>{
   if(!await confirmPortalAction("Verify this Kiwix package against the installed release and install the reader without internet downloads?"))return;
   readerMsg("Verifying and installing Kiwix…");await request(readerBase+"/jobs",{action:"import",confirmed:true});
 });});
 for(const kind of ["import","export"])$("reader-clear-"+kind).addEventListener("click",()=>readerPerform(async()=>{
   if(!await confirmPortalAction("Clear only the temporary Kiwix transfer? Installed resources will be kept."))return;
   await request(readerBase+"/clear/"+kind,{});
 }));
 request("/api/status").then(async s=>{
   admin=!!s.admin&&!s.recovery_core_only&&!s.recovery_offline&&!s.recovery_maintenance;
   $("portable-admin").hidden=!admin;
   if(!admin){msg("Sign in as administrator outside recovery mode.");return;}
   await refresh();msg("Select installed resources or upload an existing portable ZIP.");
   if($("portable-reader-section").open)await refreshReader();
 }).catch(e=>msg(e.message));
})();
