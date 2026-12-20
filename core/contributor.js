"use strict";
(()=>{
  const $=id=>document.getElementById(id),form=$("contributor-form"),status=$("contributor-status");
  let admin=false,draft=null,busy=false,generation=0,resources=[],selected=new Map(),loading=false;
  const msg=value=>status.textContent=value;
  async function request(path,payload){
    const response=await fetch(path,payload===undefined?{cache:"no-store"}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
    const data=await response.json();
    if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Request failed");
    return data;
  }
  function invalidate(){
    draft=null;generation++;$("contributor-export").disabled=true;$("contributor-result").hidden=true;
  }
  function fields(){
    const values=new FormData(form),value=k=>String(values.get(k)??"").trim();
    const num=k=>value(k)===""?null:Number(value(k));
    const metadata=Object.fromEntries(["id","version","name","description","publisher","license"].map(k=>[k,value(k)]));
    if($("contributor-type").value==="collection"){
      return {type:"collection",metadata,choices:Array.from(selected.values()).map(x=>({type:x.type,id:x.id,version:x.version,required:x.required}))};
    }
    const kind=value("kind");
    let acquisition,category;
    if(kind==="kiwix-zim"){
      acquisition={kind,mode:"exact",module:"kiwix",key:value("key"),size_bytes:num("size"),sha256:value("sha256"),upstream_date:value("date")};
      category=value("category");
    }else if(kind==="protomaps-extract"){
      acquisition={kind,mode:"preset",module:"maps",build:value("build"),bbox:["west","south","east","north"].map(num),zoom:num("zoom")};
      category="maps";
    }else{
      acquisition={kind,mode:"preset",module:"routing",region:value("routing_region")};
      category="routing";
    }
    return {...metadata,schema_version:1,type:"content",source_url:value("source_url"),attribution:value("attribution"),region:value("region"),
      languages:value("languages").split(",").map(x=>x.trim()),category,acquisition,
      compatibility:{content_api:1,core_min:value("core_min"),core_max_exclusive:value("core_max")}};
  }
  const key=e=>e.type+":"+e.id+"@"+e.version;
  function renderResources(){
    const list=$("contributor-resources"),q=$("contributor-search").value.trim().toLowerCase();
    list.replaceChildren();
    $("contributor-selection-count").textContent=selected.size+" of 16 selected";
    const matches=resources.filter(e=>!q||[e.name,e.id,e.version,e.type].some(x=>x.toLowerCase().includes(q)));
    // Limit initial rendering, keep every selected resource visible.
    const shown=[...resources.filter(e=>selected.has(key(e))),...matches.filter(e=>!selected.has(key(e))).slice(0,24)];
    if(!shown.length){const p=document.createElement("p");p.textContent=loading?"Loading saved listings…":resources.length?"No matches. Try a different name or clear the search.":"No saved resources. Refresh the Marketplace catalog.";list.append(p);}
    for(const e of shown){
      const k=key(e),row=document.createElement("article"),label=document.createElement("label"),input=document.createElement("input");
      input.type="checkbox";input.checked=selected.has(k);
      input.disabled=!input.checked&&selected.size>=16;
      label.append(input,document.createTextNode(" "+e.name+" · "+e.version));
      input.addEventListener("change",()=>{
        if(input.checked){
          if(selected.size>=16)return;
          selected.set(k,{...e,required:true});
        }else selected.delete(k);
        invalidate();renderResources();
        Array.from(list.querySelectorAll("input[type=checkbox]")).find(x=>x.dataset.key===k)?.focus();
      });
      input.dataset.key=k;row.append(label);
      if(selected.has(k)){
        const optional=document.createElement("label"),toggle=document.createElement("input");
        toggle.type="checkbox";toggle.checked=!selected.get(k).required;
        toggle.addEventListener("change",()=>{selected.get(k).required=!toggle.checked;invalidate();});
        optional.append(toggle,document.createTextNode(" Optional resource"));row.append(optional);
      }
      list.append(row);
    }
    if(matches.filter(e=>!selected.has(key(e))).length>24){
      const p=document.createElement("p");p.textContent="Search to narrow the remaining results.";list.append(p);
    }
  }
  async function loadResources(){
    if(loading||!admin)return;loading=true;renderResources();
    try{
      const [themes,content]=await Promise.all([request("/api/admin/marketplace"),request("/api/admin/marketplace/content")]);
      resources=[...(themes.cached?.index.catalog.packages??[]),...(content.cached?.index.catalog.packages??[])]
        .map(e=>({id:e.manifest.id,version:e.manifest.version,type:e.manifest.type,name:e.manifest.name}));
      const available=new Set(resources.map(key));
      for(const k of selected.keys())if(!available.has(k)){selected.delete(k);invalidate();}
    }catch(e){msg("Saved resource listings unavailable: "+e.message);}
    finally{loading=false;renderResources();}
  }
  function visibility(){
    const collection=$("contributor-type").value==="collection";
    $("contributor-content").hidden=collection;
    $("contributor-collection").hidden=!collection;
    for(const el of $("contributor-content").querySelectorAll("input,select,textarea"))el.disabled=collection;
    const kind=form.elements.kind.value;
    $("contributor-zim").hidden=kind!=="kiwix-zim";
    $("contributor-map").hidden=kind!=="protomaps-extract";
    $("contributor-routing").hidden=kind!=="geofabrik-routing";
    for(const id of ["contributor-zim","contributor-map","contributor-routing"]){
      const group=$(id);for(const el of group.querySelectorAll("input,select"))el.disabled=collection||group.hidden;
    }
    if(collection)loadResources();
  }
  form.addEventListener("input",e=>{if(e.target.id!=="contributor-search")invalidate();});
  $("contributor-type").addEventListener("change",visibility);
  form.elements.kind.addEventListener("change",visibility);
  $("contributor-search").addEventListener("input",renderResources);
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(!admin||busy)return;
    invalidate();const token=generation,payload=fields();busy=true;
    const submit=form.querySelector('button[type="submit"]');submit.disabled=true;msg("Validating draft…");
    try{
      const result=await request("/api/admin/marketplace/contributor/validate",payload);
      if(token!==generation||!admin)return;
      draft=result;$("contributor-path").textContent=result.path;$("contributor-digest").textContent="SHA-256: "+result.sha256;
      $("contributor-json").textContent=result.canonical_json;$("contributor-result").hidden=false;$("contributor-export").disabled=false;
      msg("Valid metadata. Source, licensing and publication still require maintainer review.");
    }catch(e){if(token===generation)msg(e.message);}
    finally{busy=false;submit.disabled=false;}
  });
  $("contributor-export").addEventListener("click",()=>{
    if(!admin||!draft)return;
    const url=URL.createObjectURL(new Blob([draft.canonical_json],{type:"application/json"})),a=document.createElement("a");
    a.href=url;a.download="manifest.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    msg("Manifest exported. No files were installed or published.");
  });
  request("/api/status").then(s=>{
    admin=!!s.admin&&!s.recovery_core_only&&!s.recovery_offline&&!s.recovery_maintenance;
    $("contributor-admin").hidden=!admin;
    msg(admin?"Create a draft using the supported content types or existing listings.":"Sign in as administrator outside recovery maintenance to create packages.");
    if(admin)visibility();
  }).catch(e=>msg(e.message));
})();
