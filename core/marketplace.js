"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  const section=$("ag-marketplace"), refresh=$("marketplace-refresh"), result=$("marketplace-list");
  let admin=false, active=false, restricted=true, generation=0, state=null, installed=null, busy=false;
  const message=text=>$("marketplace-status").textContent=text;
  async function request(path, method="GET"){
    const r=await fetch(path,{method,cache:"no-store"});
    const body=await r.json();
    if(!r.ok)throw Error(typeof body.detail==="string"?body.detail:"Marketplace request failed");
    return body;
  }
  function node(tag,value){
    const n=document.createElement(tag);n.textContent=value;return n;
  }
  function version(v){
    if(typeof v!=="string"||!/^\d+\.\d+\.\d+$/.test(v))return null;
    return v.split(".").map(Number);
  }
  function compare(a,b){
    a=version(a);b=version(b);
    if(!a||!b)return null;
    for(let i=0;i<3;i++)if(a[i]!==b[i])return Math.sign(a[i]-b[i]);
    return 0;
  }
  function label(entry){
    if(installed===null)return ["unknown","Installed status unavailable"];
    const p=installed.find(p=>p.theme.id===entry.manifest.id);
    if(!p)return ["available","Not installed"];
    const cmp=compare(p.version,entry.manifest.version);
    if(cmp===-1)return ["update","Newer version listed · installed "+p.version];
    return ["installed","Matching theme ID installed · "+p.version];
  }
  function render(){
    result.replaceChildren();
    const cached=state?.cached;
    refresh.disabled=!admin||restricted||busy||state?.refresh_allowed===false;
    if(!cached){
      $("marketplace-count").textContent="";
      result.append(node("p",state?.status==="invalid"?"Cached catalog is invalid. See administrator recovery guidance.":"No saved catalog. Refresh when internet is available."));
      return;
    }
    const q=$("marketplace-search").value.trim().toLowerCase(), cat=$("marketplace-category").value, filter=$("marketplace-filter").value;
    const entries=cached.index.catalog.packages, visible=entries.filter(e=>{
      const m=e.manifest;
      return (!q||[m.name,m.publisher,m.description,m.id].some(x=>x.toLowerCase().includes(q)))&&(!cat||m.type===cat)&&(!filter||label(e)[0]===filter);
    });
    $("marketplace-count").textContent=visible.length+" of "+entries.length+" listings";
    for(const e of visible){
      const m=e.manifest,card=document.createElement("article");
      card.append(node("small","Theme · Curated catalog"),node("h3",m.name),node("p",m.description),
                  node("small",label(e)[1]));
      const detail=document.createElement("details");
      detail.append(node("summary","Package details"),node("p","Publisher: "+m.publisher),
        node("p","Version: "+m.version+" · License: "+m.license),
        node("p","Download: "+m.artifact.size_bytes.toLocaleString()+" bytes"),
        node("p","Requires core "+m.compatibility.core_min+" to before "+m.compatibility.core_max_exclusive+" · Theme API "+m.compatibility.theme_api),
        node("p","Theme installation from Marketplace is not enabled yet."));
      card.append(detail);
      result.append(card);
    }
    if(!visible.length)result.append(node("p",entries.length?"No matching listings.":"No packages have been published yet."));
    if(cached.index.advisory.revoked.length){
      const advisory=document.createElement("details");
      advisory.append(node("summary","Catalog security notices ("+cached.index.advisory.revoked.length+")"));
      for(const row of cached.index.advisory.revoked)advisory.append(node("p",row.id+" "+row.version+" — "+row.reason));
      result.append(advisory);
    }
  }
  async function load(online=false){
    const token=++generation;busy=true;refresh.disabled=true;
    if(online)message("Refreshing catalog…");
    try{
      const [data,themes]=await Promise.all([request("/api/admin/marketplace"+(online?"/refresh":""),online?"POST":"GET"),
        request("/api/themes").catch(()=>null)]);
      if(token!==generation||!admin||!active)return;
      state=data;installed=themes?.packages??null;
      if(state.cached){
        message("Last successful refresh: "+state.cached.refreshed_at+" · Revision "+state.cached.index.catalog.revision+
          (online?" · Refresh succeeded.":" · Saved catalog; current online availability unknown."));
      }else message(state.status==="invalid"?"Saved catalog could not be validated.":"No catalog saved yet.");
    }catch(e){
      if(token!==generation||!admin||!active)return;
      message(online?"Refresh failed. Saved catalog retained if available.":"Catalog unavailable.");
      if(online&&!state){
        try{const data=await request("/api/admin/marketplace");if(token===generation&&admin&&active)state=data;}catch{}
      }
    }finally{
      if(token===generation&&admin&&active){busy=false;render();}
    }
  }
  refresh.addEventListener("click",()=>{if(admin&&active&&!restricted&&!busy)load(true);});
  for(const id of ["marketplace-search","marketplace-category","marketplace-filter"]){
    $(id).addEventListener(id==="marketplace-search"?"input":"change",render);
  }
  window.addEventListener("aftergrid-marketplace-view",e=>{
    const wasActive=active;
    admin=e.detail.admin;active=e.detail.active;restricted=e.detail.restricted;
    section.hidden=!admin;
    if(!admin||!active){
      generation++;busy=false;state=null;installed=null;result.replaceChildren();
      $("marketplace-count").textContent="";message("Catalog not loaded.");refresh.disabled=true;
      return;
    }
    if(!wasActive)load();
    else refresh.disabled=restricted||busy||state?.refresh_allowed===false;
  });
})();
