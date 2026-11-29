/* Appearance preferences remain local; validated installed palettes are served by the core. */
"use strict";
(function(root){
  const choices=[{"id":"overwatch","name":"Overwatch"},{"id":"outpost","name":"Outpost"},{"id":"essential","name":"Essential"},{"id":"fortress","name":"Fortress"}];
  const defaults=Object.freeze({theme:"overwatch",mode:"dark",density:"comfortable",motion:false});
  const storageKey="aftergrid-appearance-v1";
  function normalize(value,available=choices,defaultId=defaults.theme){
    const x=value&&typeof value==="object"&&!Array.isArray(value)?value:{};
    return {theme:available.some(t=>t.id===x.theme)?x.theme:available.some(t=>t.id===defaultId)?defaultId:defaults.theme,
      mode:["light","dark","system"].includes(x.mode)?x.mode:defaults.mode,
      density:x.density==="compact"?"compact":defaults.density,motion:x.motion===true};
  }
  function decode(raw,available=choices,defaultId=defaults.theme){try{return normalize(JSON.parse(raw),available,defaultId);}catch{return normalize(null,available,defaultId);}}
  function appearance(p,systemDark){return p.mode==="system"?(systemDark?"dark":"light"):p.mode;}
  function apply(element,p,systemDark,available=choices){
    const clean=normalize(p,available);
    element.dataset.agTheme=clean.theme;
    element.dataset.agMode=appearance(clean,systemDark);
    element.dataset.agDensity=clean.density;
    element.dataset.agMotion=clean.motion?"reduced":"normal";
  }
  const api={choices,defaults,storageKey,normalize,decode,appearance,apply};
  if(typeof module!=="undefined"&&module.exports){module.exports=api;return;}
  const doc=root.document, media=root.matchMedia("(prefers-color-scheme: dark)");
  let prefs=normalize(null),controls=null,available=choices.slice(),defaultId=defaults.theme,stored=null;
  try{stored=root.localStorage.getItem(storageKey);prefs=decode(stored);}catch{}
  function sync(){apply(doc.documentElement,prefs,media.matches,available);if(controls){controls.theme.value=prefs.theme;controls.mode.value=prefs.mode;controls.density.value=prefs.density;controls.motion.checked=prefs.motion;}}
  function save(){stored=JSON.stringify(prefs);sync();try{root.localStorage.setItem(storageKey,stored);}catch{}}
  let catalogGeneration=0;
  async function refreshInstalled(event){
    const generation=++catalogGeneration;
    try{
      const res=await fetch("/api/themes",{cache:"no-store"});
      if(!res.ok)return;
      const data=await res.json();
      if(generation!==catalogGeneration||!Array.isArray(data.packages))return;
      const custom=data.packages.slice(0,16).map(p=>p?.theme).filter(t=>t&&typeof t.id==="string"&&/^(local|community)\.[a-z0-9]+(?:[.-][a-z0-9]+)*$/.test(t.id)&&t.id.length<=64&&typeof t.name==="string"&&t.name.length<=48).map(({id,name})=>({id,name}));
      available=choices.concat(custom);
      defaultId=available.some(t=>t.id===data.default)?data.default:defaults.theme;
      prefs=decode(stored,available,defaultId);
      if(controls){controls.theme.replaceChildren();for(const t of available){const o=doc.createElement("option");o.value=t.id;o.textContent=t.name;controls.theme.append(o);}}
      const sheet=doc.querySelector('link[data-ag-custom-sheet],link[href="/custom-themes.css"]');
      if(sheet&&event){const replacement=sheet.cloneNode();replacement.dataset.agCustomSheet="";replacement.href="/custom-themes.css?revision="+generation;replacement.addEventListener("load",()=>{sheet.remove();if(generation===catalogGeneration)sync();},{once:true});replacement.addEventListener("error",()=>replacement.remove(),{once:true});sheet.after(replacement);}
      sync();
    }catch{/* keep the working built-in appearance if the catalog is unavailable */}
  }
  root.addEventListener("aftergrid-themes-changed",refreshInstalled);
  function mount(){
    const header=doc.querySelector("body > header");if(!header||doc.getElementById("ag-appearance"))return;
    const box=doc.createElement("details");box.className="ag-appearance";box.id="ag-appearance";
    const summary=doc.createElement("summary");summary.setAttribute("aria-label","Appearance");summary.title="Appearance";
    const icon=doc.createElementNS("http://www.w3.org/2000/svg","svg"),shape=doc.createElementNS("http://www.w3.org/2000/svg","path");
    for(const [k,v] of Object.entries({viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":"1.7","stroke-linecap":"round","aria-hidden":"true"}))icon.setAttribute(k,v);
    shape.setAttribute("d","M12 3a9 9 0 1 0 9 9A9 9 0 0 0 12 3z M12 3v18 M12 7a5 5 0 0 1 0 10");icon.append(shape);
    const label=doc.createElement("span");label.textContent="Appearance";summary.append(icon,label);box.append(summary);
    const fields=doc.createElement("div");fields.className="ag-appearance-fields";box.append(fields);
    function select(label,key,items){
      const wrap=doc.createElement("label");wrap.textContent=label;
      const input=doc.createElement("select");input.id="ag-"+key;
      for(const [value,name] of items){const o=doc.createElement("option");o.value=value;o.textContent=name;input.append(o);}
      input.addEventListener("change",()=>{prefs=normalize({...prefs,[key]:input.value},available);save();});wrap.append(input);fields.append(wrap);return input;
    }
    controls={theme:select("Theme","theme",available.map(t=>[t.id,t.name])),mode:select("Color mode","mode",[["dark","Dark"],["light","Light"],["system","Follow system"]]),density:select("Density","density",[["comfortable","Comfortable"],["compact","Compact"]])};
    const motionLabel=doc.createElement("label");motionLabel.className="ag-motion";
    const motion=doc.createElement("input");motion.type="checkbox";motion.id="ag-motion";controls.motion=motion;motionLabel.append(motion,doc.createTextNode("Reduce motion"));fields.append(motionLabel);
    motion.addEventListener("change",()=>{prefs=normalize({...prefs,motion:motion.checked},available,defaultId);save();});
    const reset=doc.createElement("button");reset.type="button";reset.id="ag-appearance-reset";reset.textContent="Reset appearance";reset.addEventListener("click",()=>{prefs=normalize(null);save();});fields.append(reset);
    const hint=doc.createElement("p");hint.textContent="Applies to this browser only. Native applications keep their own appearance.";fields.append(hint);const manage=doc.createElement("a");manage.href="/themes";manage.textContent="Installed themes and management";fields.append(manage);
    box.addEventListener("keydown",e=>{if(e.key==="Escape"&&box.open){e.preventDefault();e.stopPropagation();box.open=false;summary.focus();}});
    doc.addEventListener("pointerdown",e=>{if(box.open&&!box.contains(e.target))box.open=false;});
    header.append(box);sync();
  }
  sync();
  media.addEventListener("change",()=>{if(prefs.mode==="system")sync();});
  root.addEventListener("storage",e=>{if(e.key===storageKey||e.key===null){stored=e.newValue;prefs=decode(stored,available,defaultId);sync();}});
  if(doc.readyState==="loading")doc.addEventListener("DOMContentLoaded",mount,{once:true});else mount();
  refreshInstalled();
})(typeof globalThis!=="undefined"?globalThis:this);

// Shared by portal pages that can submit confirmed operations.
async function confirmPortalAction(message,label="Continue",trigger=document.activeElement){
  let dialog=document.getElementById("ag-action-confirmation");
  if(!dialog){
    dialog=document.createElement("dialog");
    dialog.id="ag-action-confirmation";
    dialog.setAttribute("aria-labelledby","ag-action-title");
    dialog.setAttribute("aria-describedby","ag-action-message");
    const form=document.createElement("form"),title=document.createElement("h2");
    const description=document.createElement("p"),controls=document.createElement("div");
    const cancel=document.createElement("button"),accept=document.createElement("button");
    form.method="dialog";
    title.id="ag-action-title";
    description.id="ag-action-message";
    controls.className="controls";
    cancel.value="cancel";
    cancel.autofocus=true;
    cancel.textContent="Cancel";
    accept.value="confirm";
    controls.append(cancel,accept);
    form.append(title,description,controls);
    dialog.append(form);
    document.body.append(dialog);
  }
  if(dialog.open)return false;
  dialog.querySelector("h2").textContent=label==="Continue"?"Confirm action":label;
  dialog.querySelector("p").textContent=message;
  dialog.querySelector('[value="confirm"]').textContent=label;
  dialog.returnValue="cancel";
  const closed=new Promise(resolve=>dialog.addEventListener("close",resolve,{once:true}));
  dialog.showModal();
  await closed;
  if(trigger?.isConnected)trigger.focus({preventScroll:true});
  return dialog.returnValue==="confirm";
}
