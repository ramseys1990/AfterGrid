/* Built-in appearance only. Preferences are non-sensitive, local to this origin.
   No API calls, authentication changes or custom package admission in this slice. */
"use strict";
(function(root){
  const choices=[{"id":"overwatch","name":"Overwatch"},{"id":"outpost","name":"Outpost"},{"id":"essential","name":"Essential"},{"id":"fortress","name":"Fortress"}];
  const defaults=Object.freeze({theme:"overwatch",mode:"dark",density:"comfortable",motion:false});
  const storageKey="aftergrid-appearance-v1";
  function normalize(value){
    const x=value&&typeof value==="object"&&!Array.isArray(value)?value:{};
    return {theme:choices.some(t=>t.id===x.theme)?x.theme:defaults.theme,
      mode:["light","dark","system"].includes(x.mode)?x.mode:defaults.mode,
      density:x.density==="compact"?"compact":defaults.density,motion:x.motion===true};
  }
  function decode(raw){try{return normalize(JSON.parse(raw));}catch{return normalize(null);}}
  function appearance(p,systemDark){return p.mode==="system"?(systemDark?"dark":"light"):p.mode;}
  function apply(element,p,systemDark){
    const clean=normalize(p);
    element.dataset.agTheme=clean.theme;
    element.dataset.agMode=appearance(clean,systemDark);
    element.dataset.agDensity=clean.density;
    element.dataset.agMotion=clean.motion?"reduced":"normal";
  }
  const api={choices,defaults,storageKey,normalize,decode,appearance,apply};
  if(typeof module!=="undefined"&&module.exports){module.exports=api;return;}
  const doc=root.document, media=root.matchMedia("(prefers-color-scheme: dark)");
  let prefs=normalize(null),controls=null;
  try{prefs=decode(root.localStorage.getItem(storageKey));}catch{}
  function sync(){apply(doc.documentElement,prefs,media.matches);if(controls){controls.theme.value=prefs.theme;controls.mode.value=prefs.mode;controls.density.value=prefs.density;controls.motion.checked=prefs.motion;}}
  function save(){sync();try{root.localStorage.setItem(storageKey,JSON.stringify(prefs));}catch{}}
  function mount(){
    const header=doc.querySelector("body > header");if(!header||doc.getElementById("ag-appearance"))return;
    const box=doc.createElement("details");box.className="ag-appearance";box.id="ag-appearance";
    const summary=doc.createElement("summary");summary.textContent="Appearance";box.append(summary);
    const fields=doc.createElement("div");fields.className="ag-appearance-fields";box.append(fields);
    function select(label,key,items){
      const wrap=doc.createElement("label");wrap.textContent=label;
      const input=doc.createElement("select");input.id="ag-"+key;
      for(const [value,name] of items){const o=doc.createElement("option");o.value=value;o.textContent=name;input.append(o);}
      input.addEventListener("change",()=>{prefs=normalize({...prefs,[key]:input.value});save();});wrap.append(input);fields.append(wrap);return input;
    }
    controls={theme:select("Theme","theme",choices.map(t=>[t.id,t.name])),mode:select("Color mode","mode",[["dark","Dark"],["light","Light"],["system","Follow system"]]),density:select("Density","density",[["comfortable","Comfortable"],["compact","Compact"]])};
    const motionLabel=doc.createElement("label");motionLabel.className="ag-motion";
    const motion=doc.createElement("input");motion.type="checkbox";motion.id="ag-motion";controls.motion=motion;motionLabel.append(motion,doc.createTextNode("Reduce motion"));fields.append(motionLabel);
    motion.addEventListener("change",()=>{prefs=normalize({...prefs,motion:motion.checked});save();});
    const reset=doc.createElement("button");reset.type="button";reset.id="ag-appearance-reset";reset.textContent="Reset appearance";reset.addEventListener("click",()=>{prefs=normalize(null);save();});fields.append(reset);
    const hint=doc.createElement("p");hint.textContent="Applies to this browser only. Native applications keep their own appearance.";fields.append(hint);
    box.addEventListener("keydown",e=>{if(e.key==="Escape"&&box.open){e.preventDefault();e.stopPropagation();box.open=false;summary.focus();}});
    doc.addEventListener("pointerdown",e=>{if(box.open&&!box.contains(e.target))box.open=false;});
    header.append(box);sync();
  }
  sync();
  media.addEventListener("change",()=>{if(prefs.mode==="system")sync();});
  root.addEventListener("storage",e=>{if(e.key===storageKey||e.key===null){prefs=decode(e.newValue);sync();}});
  if(doc.readyState==="loading")doc.addEventListener("DOMContentLoaded",mount,{once:true});else mount();
})(typeof globalThis!=="undefined"?globalThis:this);
