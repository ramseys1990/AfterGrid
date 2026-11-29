"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  const section=$("ag-marketplace"), refresh=$("marketplace-refresh"), result=$("marketplace-list");
  let admin=false, active=false, restricted=true, generation=0, state=null, installed=null, busy=false, coreVersion=null, confirming=false, previews=new Map();
  const message=text=>$("marketplace-status").textContent=text;
  async function request(path, method="GET", payload){
    const r=await fetch(path,{method,cache:"no-store",...(payload===undefined?{}:{headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)})});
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
  function compatible(m){
    const current=coreVersion?.replace(/-dev$/,"");
    return compare(current,m.compatibility.core_min)>=0&&compare(current,m.compatibility.core_min)!==null&&compare(current,m.compatibility.core_max_exclusive)===-1;
  }
  const previewKey=m=>m.id+"@"+m.version+":"+m.artifact.sha256;
  function previewPanel(theme){
    const panel=document.createElement("div");panel.className="ag-market-preview";
    const ns="http://www.w3.org/2000/svg";
    for(const mode of ["light","dark"]){
      const palette=theme[mode];
      if(!palette||!["bg","panel","text","muted","accent","onAccent","border"].every(k=>typeof palette[k]==="string"&&/^#[0-9a-f]{6}$/i.test(palette[k])))continue;
      const fig=document.createElement("figure"),svg=document.createElementNS(ns,"svg");
      svg.setAttribute("viewBox","0 0 220 104");svg.setAttribute("role","img");
      svg.setAttribute("aria-label",mode+" theme palette sample");
      function element(tag,attributes,value){
        const e=document.createElementNS(ns,tag);
        for(const [k,v] of Object.entries(attributes))e.setAttribute(k,String(v));
        if(value!==undefined)e.textContent=value;
        svg.append(e);
      }
      element("rect",{x:1,y:1,width:218,height:102,rx:7,fill:palette.bg,stroke:palette.border});
      element("rect",{x:9,y:9,width:202,height:86,rx:5,fill:palette.panel,stroke:palette.border});
      element("text",{x:17,y:28,"font-size":13,"font-weight":700,fill:palette.text},"AfterGrid");
      element("text",{x:17,y:44,"font-size":10,fill:palette.muted},"Your local resources");
      element("rect",{x:17,y:53,width:88,height:22,rx:4,fill:palette.accent});
      element("text",{x:61,y:67,"text-anchor":"middle","font-size":10,"font-weight":700,fill:palette.onAccent},"Open library");
      ["bg","panel","accent","muted","text"].forEach((k,i)=>element("rect",{x:17+i*19,y:80,width:15,height:9,rx:2,fill:palette[k],stroke:palette.border}));
      fig.append(svg,node("figcaption",mode==="light"?"Light":"Dark"));panel.append(fig);
    }
    return panel;
  }
  async function preview(entry){
    if(!admin||!active||restricted||busy||confirming||state?.refresh_allowed===false)return;
    const m=entry.manifest,token=generation;busy=true;render();message("Verifying theme preview…");
    try{
      const data=await request("/api/admin/marketplace/themes/preview","POST",{id:m.id,version:m.version,sha256:m.artifact.sha256});
      if(token!==generation||!admin||!active)return;
      if(data.theme?.id!==m.id||data.version!==m.version)throw Error("Theme preview identity changed");
      previews.set(previewKey(m),data.theme);
      message("Verified preview. No theme installed or settings changed.");
    }catch(e){if(token===generation&&admin&&active)message("Preview unavailable: "+e.message);}
    finally{if(token===generation&&admin&&active){busy=false;render();}}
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
        node("p",compatible(m)?"Compatible with this core version.":"Requires a compatible core version."));
      const stateLabel=label(e)[0],actions=document.createElement("div");actions.className="ag-market-actions";
      const saved=previews.get(previewKey(m));if(saved)card.append(previewPanel(saved));
      if(["available","update"].includes(stateLabel)&&compatible(m)&&typeof m.artifact.sha256==="string"&&/^[a-f0-9]{64}$/.test(m.artifact.sha256)){
        const button=node("button",stateLabel==="update"?"Update theme":"Install theme");button.type="button";button.disabled=restricted||busy||confirming||state?.refresh_allowed===false;
        button.addEventListener("click",()=>install(e,button));
        const see=node("button",saved?"Refresh preview":"Preview theme");see.type="button";see.className="ag-market-secondary";see.disabled=button.disabled;see.addEventListener("click",()=>preview(e));actions.append(see,button);
        detail.append(node("p","Requires internet. The current listing and theme will be checked again before installation."));
      }
      if(actions.children.length)card.append(actions);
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
  async function install(entry,button){
    if(!admin||!active||restricted||busy||confirming||state?.refresh_allowed===false)return;
    const selected=entry.manifest, token=generation;
    const action=label(entry)[0]==="update"?"Update theme":"Install theme";
    confirming=true;
    let approved=false;
    try{approved=await confirmPortalAction(action+" "+selected.name+" "+selected.version+"? AfterGrid will verify the current listing and download before changing your themes.",action,button);}
    finally{confirming=false;}
    if(!approved||!admin||!active||restricted||busy||token!==generation)return;
    busy=true;render();message("Verifying and downloading theme…");
    try{
      const response=await request("/api/admin/marketplace/themes/install","POST",{id:selected.id,version:selected.version,sha256:selected.artifact.sha256});
      if(token!==generation||!admin||!active)return;
      await load();
      if(admin&&active&&generation===token+1)message((response.updated?"Theme updated.":"Theme installed.")+" Choose it in Appearance or manage installed themes.");
      window.dispatchEvent(new Event("aftergrid-themes-changed"));
    }catch(e){
      if(token===generation&&admin&&active){busy=false;message("Theme not installed: "+e.message);render();}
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
  refresh.addEventListener("click",()=>{if(admin&&active&&!restricted&&!busy&&!confirming)load(true);});
  for(const id of ["marketplace-search","marketplace-category","marketplace-filter"]){
    $(id).addEventListener(id==="marketplace-search"?"input":"change",render);
  }
  window.addEventListener("aftergrid-marketplace-view",e=>{
    const wasActive=active;
    admin=e.detail.admin;active=e.detail.active;restricted=e.detail.restricted;coreVersion=e.detail.version??null;
    section.hidden=!admin;
    if(!admin||!active){
      generation++;busy=false;state=null;installed=null;previews.clear();result.replaceChildren();
      $("marketplace-count").textContent="";message("Catalog not loaded.");refresh.disabled=true;
      return;
    }
    if(!wasActive)load();
    else {refresh.disabled=restricted||busy||state?.refresh_allowed===false;for(const button of result.querySelectorAll("button"))button.disabled=restricted||busy||confirming||state?.refresh_allowed===false;}
  });
})();
