"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  const section=$("ag-marketplace"), refresh=$("marketplace-refresh"), result=$("marketplace-list");
  let admin=false, active=false, restricted=true, generation=0, state=null, contentState=null, collectionState=null, nativeDownloads=null, nativeFiles=null, installed=null, applications=[], busy=false, coreVersion=null, confirming=false, previews=new Map();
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
    const m=entry.manifest;
    if(m.type==="collection")return ["available","Review resources"];
    if(m.type==="application"){
      const status=m.status;
      return status==="not installed"?["available","Not installed"]:["running","stopped","starting or unhealthy","degraded"].includes(status)?["installed",status]:["unknown","Application status unavailable"];
    }
    if(m.type==="content"){
      const a=m.acquisition;
      if(a.mode==="preset")return ["available","Size estimate required"];
      if(nativeDownloads===null||nativeFiles===null)return ["unknown","Local library status unavailable"];
      const row=nativeDownloads.find(d=>d.key===a.key);
      const name=a.key.split("/").pop(), file=nativeFiles.files?.find(f=>f.name===name);
      if(row&&["queued","downloading","verifying","indexing"].includes(row.state))return ["unknown","Download "+row.state];
      if(row?.state==="removed")return ["unknown","Removed locally; restore in Library"];
      if(file)return [file.indexed?"installed":"unknown",file.indexed?"Matching filename indexed · verify identity if needed":"Matching local archive; index in Library"];
      if(row?.state==="failed")return ["available","Download failed; retry or resume"];
      return ["available","Not downloaded"];
    }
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
  const category=m=>m.type==="theme"?"theme":m.type==="application"?"application":m.type==="collection"?"collection":m.category;
  const categoryName=m=>({theme:"Theme",application:"Application",knowledge:"Knowledge",education:"Education",maps:"Maps",routing:"Routing"}[category(m)]||"Content");
  function applicationCard(entry,card){
    const m=entry.manifest;
    card.append(node("small",m.id==="tailscale"?"Application · Communications":"Application · Reviewed for this core"),node("h3",m.name),node("p",m.description),node("small",label(entry)[1]));
    const actions=document.createElement("div");actions.className="ag-market-actions";
    const view=node("button",m.id==="tailscale"?(m.status==="not installed"?"Set up Tailscale":"Manage Tailscale"):"View application");view.type="button";view.className="ag-market-secondary";view.dataset.marketLocal="true";
    view.addEventListener("click",async()=>{
      if(!admin||!active)return;
      const token=generation;
      view.disabled=true;
      try{await renderModules();if(token===generation&&admin&&active){
        if(!document.getElementById("app-"+m.id))throw Error("Application is no longer available");
        openApplication(m.id);
      }}catch(e){if(token===generation&&admin&&active){message("Application unavailable: "+e.message);view.disabled=false;}}
    });
    actions.append(view);card.append(actions);
    const detail=document.createElement("details");
    detail.append(node("summary","Application details"));
    if(m.id==="tailscale"){
      detail.append(node("p","Source: "+m.source),node("p","Optional private remote access. Installation and sign-in require internet. Local access does not depend on Tailscale."));
    }else{
      detail.append(node("p","Version: "+m.version+" · License: "+m.license),node("p","Source: "+m.source),node("p","Installation and LAN access are managed in Applications. New installation needs internet; no automatic installation."));
    }
    card.append(detail);
  }
  function contentCard(e,card){
    const m=e.manifest,a=m.acquisition,exact=a.mode==="exact";
    card.append(node("small",categoryName(m)+" · "+(exact?"Exact archive":"Regional preset")),node("h3",m.name),node("p",m.description),
      node("small",exact?bytes(a.size_bytes)+" · "+label(e)[1]:m.region+" · "+label(e)[1]));
    const detail=document.createElement("details");
    detail.append(node("summary","Package details"),node("p","Publisher: "+m.publisher+" · "+m.version),
      node("p","License: "+m.license),node("p","Attribution: "+m.attribution),
      node("p","Region: "+m.region+" · Languages: "+m.languages.join(", ")),
      node("p",compatible(m)?"Compatible with this core version.":"Requires a compatible core version."));
    if(exact)detail.append(node("p","Archive date: "+a.upstream_date+" · Requires running Kiwix and "+bytes(a.size_bytes)+" plus storage reserve."));
    else detail.append(node("p",a.kind==="protomaps-extract"?"Requested map extract; native estimate and archive verification required.":"Latest regional OSM dataset; separate graph preparation and activation required."));
    const actions=document.createElement("div");actions.className="ag-market-actions";
    if(compatible(m)&&label(e)[0]==="available"&&contentState?.refresh_allowed!==false){
      const button=node("button",exact?"Download content":"Estimate download");
      button.type="button";button.disabled=restricted||busy||confirming;
      button.addEventListener("click",()=>acquire(e,button));actions.append(button);
    }
    const manage=node("button",exact?"Library":a.kind==="protomaps-extract"?"Map downloads":"Routing");
    manage.type="button";manage.className="ag-market-secondary";manage.dataset.marketLocal="true";
    manage.addEventListener("click",()=>selectResource(exact?"library":a.kind==="protomaps-extract"?"maps":"routing"));
    actions.append(manage);card.append(actions,detail);
  }
  async function acquire(entry,button){
    if(!admin||!active||restricted||busy||confirming||contentState?.refresh_allowed===false)return;
    const m=entry.manifest,a=m.acquisition,exact=a.mode==="exact",token=generation;
    const action=exact?"Download content":"Estimate download";
    confirming=true;
    let approved=false;
    try{approved=await confirmPortalAction((exact?"Download "+m.name+" ("+bytes(a.size_bytes)+")? The current listing and official checksum will be verified.":"Estimate "+m.name+"? Review the actual native size before confirming a download."),action,button);}
    finally{confirming=false;}
    if(!approved||!admin||!active||restricted||busy||token!==generation)return;
    busy=true;render();message("Checking current content listing…");
    try{
      const response=await request("/api/admin/marketplace/content/"+(exact?"acquire":"estimate"),"POST",{id:m.id,version:m.version,sha256:entry.manifest_sha256,confirmed:true});
      if(token!==generation||!admin||!active)return;
      if(exact){selectResource("downloads");renderDownloads().catch(()=>{});}
      else if(response.destination==="maps"){selectResource("maps");refreshMaps().catch(()=>{});}
      else if(response.destination==="routing"){selectResource("routing");refreshRoutingData().catch(()=>{});}
      else throw Error("Unknown native destination");
    }catch(e){if(token===generation&&admin&&active){busy=false;message("Content not started: "+e.message);render();}}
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
  function collectionCard(entry,card){
    const m=entry.manifest;
    card.append(node("small","Collection · Curated catalog"),node("h3",m.name),node("p",m.description));
    const form=document.createElement("div"),optional=[];
    for(const item of m.items){
      const source=item.type==="theme"?state:contentState;
      const listed=source?.cached?.index.catalog.packages.find(e=>e.manifest.id===item.id&&e.manifest.version===item.version&&e.manifest_sha256===item.manifest_sha256);
      const name=listed?.manifest.name??item.id;
      if(item.required)form.append(node("p",name+" · Required"));
      else{
        const label=document.createElement("label"),input=document.createElement("input");
        input.type="checkbox";input.value=item.id;
        label.append(input,document.createTextNode(" "+name+" · Optional"));
        form.append(label);optional.push(input);
      }
    }
    const actions=document.createElement("div");actions.className="ag-market-actions";
    const review=node("button","Review collection");review.type="button";review.dataset.marketLocal="true";
    review.disabled=!compatible(m)||busy;
    const panel=document.createElement("div");panel.setAttribute("role","status");
    review.addEventListener("click",async()=>{
      if(!admin||!active||busy||review.disabled)return;
      const token=generation,selected=optional.filter(x=>x.checked).map(x=>x.value);
      const query=new URLSearchParams({id:m.id,version:m.version,sha256:entry.manifest_sha256,optional:selected.join(",")});
      review.disabled=true;optional.forEach(input=>input.disabled=true);
      panel.textContent="Reviewing saved resources…";
      try{
        const plan=await request("/api/admin/marketplace/collections/review?"+query);
        if(token!==generation||!admin||!active||!panel.isConnected)return;
        const list=document.createElement("ul");
        for(const item of plan.items)list.append(node("li",item.name+(item.state?" · "+item.state:"")));
        panel.replaceChildren(list,node("p","Shared applications: "+(plan.modules.join(", ")||"None")+(plan.prerequisite?" · "+plan.prerequisite:"")),
          node("p",plan.transfer_bytes===null?"Some download sizes need a native estimate.":"Total listed downloads: "+bytes(plan.transfer_bytes)));
        if(plan.storage)panel.append(node("p","New content transfer: "+bytes(plan.storage.new_transfer_bytes)),
          node("p",plan.storage.required_free_bytes===null?"Required storage unknown.":"Required free space: "+bytes(plan.storage.required_free_bytes)));
        if(plan.reason)panel.append(node("p",plan.reason));
        panel.append(node("small","Current catalog and local resources are checked again before installation. Additional application image storage is not included."));
        if(!restricted&&collectionState?.refresh_allowed!==false&&["install prerequisite","start prerequisite","install resources"].includes(plan.action)){
          const label=plan.action==="install prerequisite"?"Install Kiwix":plan.action==="start prerequisite"?"Start Kiwix":"Install collection";
          const submit=node("button",label);submit.type="button";
          submit.addEventListener("click",async()=>{
            if(!admin||!active||restricted||busy||confirming||token!==generation||!submit.isConnected)return;
            confirming=true;review.disabled=true;optional.forEach(input=>input.disabled=true);
            let approved=false;
            try{approved=await confirmPortalAction(plan.action==="install resources"?"Install missing resources? Existing files will be kept.":"Queue Kiwix setup? Review this collection again when Kiwix is ready.",label,submit);}
            finally{confirming=false;}
            if(!approved||token!==generation||!admin||!active||restricted||!submit.isConnected){
              if(submit.isConnected){review.disabled=false;optional.forEach(input=>input.disabled=false);}
              return;
            }
            submit.disabled=true;busy=true;refresh.disabled=true;
            try{
              const response=await request("/api/admin/marketplace/collections/install","POST",{id:m.id,version:m.version,sha256:entry.manifest_sha256,optional:selected,fingerprint:plan.fingerprint,confirmed:true});
              if(token===generation&&admin&&active&&panel.isConnected){
                panel.replaceChildren(node("p",response.message));
                const open=node("button",response.phase==="prerequisite"?"Applications":"Downloads");
                open.type="button";open.className="ag-market-secondary";open.dataset.marketLocal="true";
                open.addEventListener("click",()=>{if(response.phase==="prerequisite"){renderModules();openApplication("kiwix");}else{selectResource("downloads");renderDownloads().catch(()=>{});}});
                panel.append(open);
                window.dispatchEvent(new Event("aftergrid-theme-changed"));
              }
            }catch(e){if(token===generation&&admin&&active&&panel.isConnected)panel.textContent="Collection not completed: "+e.message;}
            finally{if(token===generation&&admin&&active){busy=false;refresh.disabled=restricted;review.disabled=false;optional.forEach(input=>input.disabled=false);}}
          });
          panel.append(submit);
        }
      }catch(e){if(token===generation&&admin&&active&&panel.isConnected)panel.textContent="Review unavailable: "+e.message;}
      finally{if(token===generation&&admin&&active&&review.isConnected){review.disabled=false;optional.forEach(input=>input.disabled=false);}}
    });
    for(const input of optional)input.addEventListener("change",()=>{panel.replaceChildren();});
    actions.append(review);card.append(form,actions,panel);
  }
  function render(){
    result.replaceChildren();
    const cached=state?.cached,contentCached=contentState?.cached,collectionCached=collectionState?.cached;
    refresh.disabled=!admin||restricted||busy||(state?.refresh_allowed===false&&contentState?.refresh_allowed===false);
    if(!cached&&!contentCached&&!collectionCached&&!applications.length){
      $("marketplace-count").textContent="";
      result.append(node("p",state?.status==="invalid"?"Cached catalog is invalid. See administrator recovery guidance.":"No saved catalog. Refresh when internet is available."));
      return;
    }
    const q=$("marketplace-search").value.trim().toLowerCase(), cat=$("marketplace-category").value, filter=$("marketplace-filter").value;
    const entries=[...(cached?.index.catalog.packages??[]),...(contentCached?.index.catalog.packages??[]),...(collectionCached?.index.catalog.packages??[]),...applications], visible=entries.filter(e=>{
      const m=e.manifest;
      return (!q||[m.name,m.publisher,m.description,m.id].some(x=>x.toLowerCase().includes(q)))&&(!cat||category(m)===cat)&&(!filter||label(e)[0]===filter);
    });
    $("marketplace-count").textContent=visible.length+" of "+entries.length+" listings";
    for(const e of visible){
      const m=e.manifest,card=document.createElement("article");
      if(m.type==="collection"){collectionCard(e,card);result.append(card);continue;}
      if(m.type==="application"){applicationCard(e,card);result.append(card);continue;}
      if(m.type==="content"){contentCard(e,card);result.append(card);continue;}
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
        detail.append(node("p","Installation requires internet."));
      }
      if(actions.children.length)card.append(actions);
      card.append(detail);
      result.append(card);
    }
    if(!visible.length){
      result.append(node("p",entries.length?"No matching listings.":"No listings available."));
      if(entries.length){
        const clear=node("button","Clear filters");
        clear.type="button";
        clear.addEventListener("click",()=>{
          $("marketplace-search").value="";
          $("marketplace-category").value="";
          $("marketplace-filter").value="";
          render();
          $("marketplace-search").focus();
        });
        result.append(clear);
      }
    }
    const revoked=[...(cached?.index.advisory.revoked??[]),...(contentCached?.index.advisory.revoked??[]),...(collectionCached?.index.advisory.revoked??[])];
    if(revoked.length){
      const advisory=document.createElement("details");
      advisory.append(node("summary","Catalog security notices ("+revoked.length+")"));
      for(const row of revoked)advisory.append(node("p",row.id+" "+row.version+" — "+row.reason));
      result.append(advisory);
    }
  }
  async function install(entry,button){
    if(!admin||!active||restricted||busy||confirming||state?.refresh_allowed===false)return;
    const selected=entry.manifest, token=generation;
    const action=label(entry)[0]==="update"?"Update theme":"Install theme";
    confirming=true;
    let approved=false;
    try{approved=await confirmPortalAction(action+" "+selected.name+" "+selected.version+"? AfterGrid will check the listing and download before installation.",action,button);}
    finally{confirming=false;}
    if(!approved||!admin||!active||restricted||busy||token!==generation)return;
    busy=true;render();message("Verifying and downloading theme…");
    try{
      const response=await request("/api/admin/marketplace/themes/install","POST",{id:selected.id,version:selected.version,sha256:selected.artifact.sha256});
      if(token!==generation||!admin||!active)return;
      await load();
      if(admin&&active&&generation===token+1)message((response.updated?"Theme updated.":"Theme installed.")+" Select it in Appearance.");
      window.dispatchEvent(new Event("aftergrid-themes-changed"));
    }catch(e){
      if(token===generation&&admin&&active){busy=false;message("Theme not installed: "+e.message);render();}
    }
  }
  async function load(online=false){
    const token=++generation;busy=true;refresh.disabled=true;
    if(online)message("Refreshing catalog…");
    try{
      // One coherent refresh when collections are published. Fall back to
      // existing independent theme/content refresh if collection is unavailable.
      const collectionResult=await request("/api/admin/marketplace/collections"+(online?"/refresh":""),online?"POST":"GET").then(value=>({value})).catch(()=>({failed:true}));
      if(token!==generation||!admin||!active)return;
      const fallback=online&&collectionResult.failed;
      const suffix=fallback?"/refresh":"",method=fallback?"POST":"GET";
      const [themeResult,contentResult,themes,rows,files,modules]=await Promise.all([
        request("/api/admin/marketplace"+suffix,method).then(value=>({value})).catch(()=>({failed:true})),
        request("/api/admin/marketplace/content"+suffix,method).then(value=>({value})).catch(()=>({failed:true})),
        request("/api/themes").catch(()=>null),
        request("/api/admin/content/downloads").catch(()=>null),
        request("/api/admin/content/local").catch(()=>null),
        request("/api/modules").catch(()=>null)
      ]);
      if(token!==generation||!admin||!active)return;
      if(themeResult.value)state=themeResult.value;
      if(contentResult.value)contentState=contentResult.value;
      if(collectionResult.value)collectionState=collectionResult.value;
      if(online&&collectionResult.failed&&!collectionState)collectionState=await request("/api/admin/marketplace/collections").catch(()=>null);
      // Recover saved data after failed online refresh without issuing another WAN request.
      if(online&&themeResult.failed&&!state)state=await request("/api/admin/marketplace").catch(()=>null);
      if(online&&contentResult.failed&&!contentState)contentState=await request("/api/admin/marketplace/content").catch(()=>null);
      if(token!==generation||!admin||!active)return;
      installed=themes?.packages??null;nativeDownloads=rows;nativeFiles=files;
      applications=(Array.isArray(modules)?modules:[]).filter(m=>m.installable===true&&/^community-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(m.id)&&m.community_review&&["version","license","source"].every(k=>typeof m.community_review[k]==="string")).map(m=>({manifest:{id:m.id,type:"application",name:m.name,description:m.description,publisher:"Reviewed community",status:m.status,...m.community_review}}));
      // First-party networking uses the fixed native module, not downloaded Compose definitions.
      const tailscale=(Array.isArray(modules)?modules:[]).find(m=>m.id==="tailscale"&&m.installable===true&&m.admin_only===true);
      if(tailscale)applications.push({manifest:{id:"tailscale",type:"application",name:tailscale.name,description:tailscale.description,publisher:"Tailscale",status:tailscale.status,source:"https://tailscale.com/"}});
      if(themeResult.failed||contentResult.failed||(online&&collectionResult.failed)){
        message((online?"Refresh failed for one or more catalogs.":"One or more saved catalogs unavailable.")+" Saved listings retained if available.");
      }else if(state?.cached||contentState?.cached||collectionState?.cached){
        message(online?"Refresh succeeded.":"Saved catalog. Online availability hasn’t been checked.");
      }else message(applications.length?"Reviewed applications available locally.":"No catalog saved yet.");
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
      generation++;busy=false;state=null;contentState=null;collectionState=null;nativeDownloads=null;nativeFiles=null;installed=null;applications=[];previews.clear();result.replaceChildren();
      $("marketplace-count").textContent="";message("Catalog not loaded.");refresh.disabled=true;
      return;
    }
    if(!wasActive)load();
    else {refresh.disabled=restricted||busy||(state?.refresh_allowed===false&&contentState?.refresh_allowed===false);for(const button of result.querySelectorAll("button:not([data-market-local])"))button.disabled=restricted||busy||confirming;}
  });
})();
