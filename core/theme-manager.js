"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  const builtins=[["overwatch","Overwatch"],["outpost","Outpost"],["essential","Essential"],["fortress","Fortress"]];
  let admin=false, catalog=null;
  const message=value=>$("theme-message").textContent=value;
  async function request(path,body,raw=false){
    const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:raw?body:JSON.stringify(body)});
    const data=await r.json();if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:"Request failed");return data;
  }
  function button(parent,label,fn,warning){
    const b=document.createElement("button");b.type="button";b.textContent=label;
    b.addEventListener("click",async()=>{
      if(warning&&!await confirmPortalAction(warning,label,b))return;
      b.disabled=true;try{await fn();}catch(e){message(e.message);}finally{b.disabled=false;}});parent.append(b);return b;
  }
  function download(pkg){
    const url=URL.createObjectURL(new Blob([JSON.stringify(pkg,null,2)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download=pkg.theme.id+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function refresh(){
    admin=false;$("theme-admin").hidden=true;$("theme-guest").hidden=false;
    const [status,data]=await Promise.all([request("/api/status"),request("/api/themes")]);
    admin=!!status.admin&&!status.recovery_core_only&&!status.recovery_offline&&!status.recovery_maintenance;
    catalog=data;const list=$("theme-list"),select=$("theme-default");list.replaceChildren();select.replaceChildren();
    const items=builtins.map(([id,name])=>({id,name,builtin:true})).concat(data.packages.map(p=>({id:p.theme.id,name:p.theme.name,p})));
    for(const item of items){
      const card=document.createElement("article"),h=document.createElement("h3"),p=document.createElement("p");
      h.textContent=item.name;p.textContent=(item.builtin?"Built-in":"Local package · "+item.p.version+" · "+item.p.author+" · "+item.p.license)+(data.default===item.id?" · Installation default":"");
      card.append(h,p);
      if(item.p){const d=document.createElement("p");d.textContent=item.p.theme.description;card.append(d);}
      const actions=document.createElement("div");actions.className="ag-theme-card-actions";card.append(actions);
      if(item.p)button(actions,"Export JSON",()=>download(item.p));
      else button(actions,"Export starting palette",async()=>{const pkg=await request("/api/themes/template/"+item.id);download(pkg);});
      if(admin&&!item.builtin)button(actions,"Remove theme",async()=>{await request("/api/admin/themes/remove",{theme:item.id});await refresh();message("Theme removed.");},"Remove “"+item.name+"”? Browsers using it will switch themes on refresh. App data will stay in place.").classList.add("ag-theme-remove");
      list.append(card);const option=document.createElement("option");option.value=item.id;option.textContent=item.name;select.append(option);
    }
    select.value=data.default;studioOptions();renderStudio();$("theme-admin").hidden=!admin;$("theme-guest").hidden=!!status.admin;
    window.dispatchEvent(new Event("aftergrid-themes-changed"));
  }
  const tokens=[["bg","Page"],["panel","Cards"],["sidebar","Navigation"],["hero","Highlight"],["text","Text"],["muted","Secondary text"],["accent","Accent / focus"],["onAccent","Button text"],["border","Borders"]];
  const surfaces=["bg","panel","sidebar","hero"];
  let draft=null,original=null,lastGenerated="",studioBusy=false,studioGeneration=0;
  const studioMessage=value=>$("studio-status").textContent=value;
  const clone=value=>JSON.parse(JSON.stringify(value));
  function studioOptions(){
    const select=$("studio-template"),previous=select.value;
    select.replaceChildren(new Option("Choose a palette",""));
    for(const [id,name] of builtins)select.append(new Option(name,id));
    for(const pkg of catalog.packages)select.append(new Option(pkg.theme.name+" (copy)",pkg.theme.id));
    if(Array.from(select.options).some(x=>x.value===previous))select.value=previous;
    if(!admin){draft=null;original=null;studioGeneration++;$("studio-form").hidden=true;}
  }
  function suggestedId(name){
    const slug=name.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"").slice(0,48).replace(/-+$/,"");
    let id="local."+(slug||"custom-theme"),n=2;
    while(catalog?.packages.some(p=>p.theme.id===id))id="local."+(slug||"custom-theme")+"-"+n++;
    return id;
  }
  function readStudio(){
    if(!draft)return;
    draft.theme.name=$("studio-name").value.trim();
    draft.theme.id=$("studio-id").value.trim();
    draft.theme.description=$("studio-description").value.trim();
    draft.theme.radius=Number($("studio-radius").value);
    draft.author=$("studio-author").value.trim();
    draft.license=$("studio-license").value;
    draft.version=$("studio-version").value.trim();
    $("studio-radius-value").textContent=draft.theme.radius+" px";
  }
  function studioColors(){
    const grid=$("studio-colors");grid.replaceChildren();
    const mode=$("studio-mode").value;
    for(const [key,name] of tokens){
      const label=document.createElement("label"),input=document.createElement("input");
      label.textContent=name;input.type="color";input.value=draft.theme[mode][key];input.dataset.token=key;
      input.addEventListener("input",()=>{draft.theme[mode][key]=input.value.toUpperCase();renderStudio();});
      label.append(input);grid.append(label);
    }
  }
  function contrast(a,b){
    const lum=x=>[1,3,5].map(i=>parseInt(x.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
    const aa=lum(a),bb=lum(b);return (Math.max(aa,bb)+.05)/(Math.min(aa,bb)+.05);
  }
  function preview(mode){
    const p=draft.theme[mode],ns="http://www.w3.org/2000/svg",figure=document.createElement("figure");
    const svg=document.createElementNS(ns,"svg");
    svg.setAttribute("viewBox","0 0 320 190");svg.setAttribute("role","img");svg.setAttribute("aria-label",mode+" palette sample with navigation, card and focus outline");
    const add=(tag,attrs,text)=>{const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(text)el.textContent=text;svg.append(el);};
    const rect=(x,y,w,h,fill,stroke=fill,r=draft.theme.radius)=>add("rect",{x,y,width:w,height:h,rx:r,fill,stroke,"stroke-width":1});
    const label=(x,y,text,fill,size=12,weight=400)=>add("text",{x,y,fill,"font-size":size,"font-weight":weight,"font-family":"system-ui, sans-serif"},text);
    rect(1,1,318,188,p.bg,p.border);
    rect(8,8,74,174,p.sidebar,p.border);label(17,29,"AfterGrid",p.text,12,700);
    label(17,58,"Overview",p.accent,10,600);label(17,82,"Library",p.muted,10);label(17,106,"Maps",p.muted,10);
    rect(91,8,221,54,p.hero,p.border);label(102,29,"Your offline library",p.text,14,700);label(102,47,"Ready for everyday use",p.muted,11);
    rect(91,70,221,112,p.panel,p.border);label(102,92,"Knowledge",p.text,13,700);label(102,109,"Reference collection",p.muted,11);
    rect(103,126,91,34,p.panel,p.accent);rect(107,130,83,26,p.accent);label(118,147,"Open library",p.onAccent,10,700);
    label(207,146,"Details",p.accent,11,600);
    const cap=document.createElement("figcaption");cap.textContent=mode==="dark"?"Dark preview":"Light preview";
    figure.append(svg,cap);return figure;
  }
  function renderStudio(){
    if(!draft)return;readStudio();
    const panel=$("studio-preview");panel.replaceChildren(preview("light"),preview("dark"));
    let min=Infinity,focus=Infinity,fail=[];
    for(const mode of ["light","dark"]){
      const p=draft.theme[mode];
      for(const fg of ["text","muted","accent"])for(const bg of surfaces){
        const ratio=contrast(p[fg],p[bg]);min=Math.min(min,ratio);
        if(fg==="accent")focus=Math.min(focus,ratio);
        if(ratio<4.5)fail.push(mode+" "+tokens.find(x=>x[0]===fg)[1]+" on "+tokens.find(x=>x[0]===bg)[1]);
      }
      const ratio=contrast(p.onAccent,p.accent);min=Math.min(min,ratio);
      if(ratio<4.5)fail.push(mode+" Button text on accent");
    }
    $("studio-contrast").textContent=fail.length?"Contrast needs improvement: "+fail.slice(0,3).join("; ")+(fail.length>3?" (+"+(fail.length-3)+" more)":"")+". Minimum "+min.toFixed(2)+":1; required 4.5:1.":"Text contrast "+min.toFixed(2)+":1 or better. Accent focus contrast "+focus.toFixed(2)+":1 or better.";
    const ready=admin&&!studioBusy&&!fail.length&&draft.theme.name&&draft.author&&/^(local|community)\.[a-z0-9]+(?:[.-][a-z0-9]+)*$/.test(draft.theme.id)&&draft.theme.id.length<=64&&/^[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}$/.test(draft.version);
    $("studio-export").disabled=!ready;$("studio-install").disabled=!ready||catalog.packages.some(p=>p.theme.id===draft.theme.id);
  }
  function fillStudio(){
    $("studio-name").value=draft.theme.name;$("studio-description").value=draft.theme.description;
    $("studio-id").value=draft.theme.id;$("studio-version").value=draft.version;$("studio-author").value=draft.author;
    const licenses=$("studio-license");
    if(!Array.from(licenses.options).some(x=>x.value===draft.license))licenses.append(new Option(draft.license,draft.license));
    licenses.value=draft.license;$("studio-radius").value=draft.theme.radius;
    studioColors();renderStudio();
  }
  $("studio-load").addEventListener("click",async()=>{
    const key=$("studio-template").value;if(!admin||!key||studioBusy)return;
    if(draft&&!await confirmPortalAction("Starting over will discard your unsaved changes.","Replace draft"))return;
    const token=++studioGeneration;
    try{
      const installed=catalog.packages.find(p=>p.theme.id===key);
      const base=installed?clone(installed):await request("/api/themes/template/"+key);
      if(token!==studioGeneration||!admin)return;
      original=clone(base);draft=clone(base);
      draft.theme.name=base.theme.name.replace(/ copy$/,"")+" custom";
      draft.theme.name=draft.theme.name.slice(0,48);
      draft.theme.id=lastGenerated=suggestedId(draft.theme.name);
      draft.version="1.0.0";
      $("studio-mode").value="dark";$("studio-form").hidden=false;fillStudio();studioMessage("");
    }catch(e){studioMessage(e.message);}
  });
  $("studio-name").addEventListener("input",()=>{
    if($("studio-id").value===lastGenerated)$("studio-id").value=lastGenerated=suggestedId($("studio-name").value);
    renderStudio();
  });
  for(const id of ["studio-author","studio-license","studio-radius","studio-description","studio-id","studio-version"])$(id).addEventListener("input",renderStudio);
  $("studio-mode").addEventListener("change",()=>{if(draft)studioColors();});
  $("studio-reset").addEventListener("click",async()=>{
    if(!draft||studioBusy||!await confirmPortalAction("Restore the original light and dark colors and corner rounding?","Reset colors"))return;
    for(const mode of ["light","dark"])draft.theme[mode]=clone(original.theme[mode]);
    $("studio-radius").value=original.theme.radius;studioColors();renderStudio();studioMessage("Colors reset; name and other details kept.");
  });
  async function saveStudio(install){
    if(!admin||!draft||studioBusy)return;
    renderStudio();if($(install?"studio-install":"studio-export").disabled)return;
    const packageCopy=clone(draft);
    const token=studioGeneration;
    if(install&&!await confirmPortalAction("The new theme will be available to everyone. Your current theme will stay selected.","Save theme",$("studio-install")))return;
    studioBusy=true;renderStudio();
    try{
      if(!admin||token!==studioGeneration)return;
      await request("/api/admin/themes/validate",packageCopy);
      if(!admin||token!==studioGeneration)return;
      if(install){
        await request("/api/admin/themes/import",packageCopy);
        await refresh();studioMessage("Theme saved. Select it in Appearance.");
      }else{download(packageCopy);studioMessage("Validated theme exported. No installation or publication performed.");}
    }catch(e){studioMessage(e.message);}
    finally{studioBusy=false;renderStudio();}
  }
  $("studio-export").addEventListener("click",()=>saveStudio(false));
  $("studio-form").addEventListener("submit",e=>{e.preventDefault();saveStudio(true);});
  $("theme-refresh").addEventListener("click",()=>refresh().catch(e=>message(e.message)));
  $("theme-file").addEventListener("change",async()=>{
    const file=$("theme-file").files[0];if(!file)return;
    try{if(file.size>16384)throw Error("Theme exceeds 16 KiB");$("theme-package").value=await file.text();message("Review the package before installing.");}catch(e){message(e.message);}finally{$("theme-file").value="";}
  });
  $("theme-import-form").addEventListener("submit",async e=>{
    e.preventDefault();if(!admin)return;const b=e.currentTarget.querySelector("button");b.disabled=true;
    try{await request("/api/admin/themes/import",$("theme-package").value,true);$("theme-package").value="";await refresh();message("Theme installed. Select it from Appearance.");}catch(e){message(e.message);}finally{b.disabled=false;}
  });
  $("theme-default-form").addEventListener("submit",async e=>{
    e.preventDefault();if(!admin)return;const b=e.currentTarget.querySelector("button");b.disabled=true;
    try{await request("/api/admin/themes/default",{theme:$("theme-default").value});await refresh();message("Installation default saved.");}catch(e){message(e.message);}finally{b.disabled=false;}
  });
  refresh().catch(e=>message(e.message));
})();
