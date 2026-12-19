"use strict";
(async()=>{
  const message=document.getElementById("map-status");
  const form=document.getElementById("route-form"), routeMessage=document.getElementById("route-message");
  let map=null, mapReady=false, pick=null, lastRoute=null, requestNumber=0, routeMode=null, mapPlans={waypoints:[],routes:[]}, canEdit=false;
  // Keep the real map mounted and retain route input, overlays and plan state.
  const toolTabs=document.getElementById("ag-map-tabs"),toolPanel=document.getElementById("route-panel");
  const mobileMap=matchMedia("(max-width: 850px)");
    function selectMapTools(id){
    if(!["map","route","places","plans","all"].includes(id))return;
    toolPanel.hidden=id==="map";
    for(const panel of toolPanel.querySelectorAll("[data-ag-map-section]")){
      panel.toggleAttribute("data-ag-map-hidden",id!=="all"&&panel.dataset.agMapSection!==id);
      if(panel.tagName==="DETAILS"&&id!=="all"&&panel.dataset.agMapSection===id&&!panel.hidden)panel.open=true;
    }
    for(const button of toolTabs.querySelectorAll("button"))button.setAttribute("aria-pressed",String(button.dataset.agMapTab===id));
    requestAnimationFrame(()=>map?.resize());
  }
  let selectedByUser=false;
  for(const button of toolTabs.querySelectorAll("button"))button.addEventListener("click",()=>{
    selectedByUser=true;selectMapTools(button.dataset.agMapTab);
  });
  selectMapTools(mobileMap.matches?"map":"all");
  mobileMap.addEventListener("change",()=>{
    if(!selectedByUser)selectMapTools(mobileMap.matches?"map":"all");
    else requestAnimationFrame(()=>map?.resize());
  });
  try{
    const picker=document.getElementById("map-archive-select");
    const params=new URLSearchParams(location.search);
    let selected=params.get("archive")||"region.pmtiles";
    let verified=[],archives=[],inventory=false;
    const MAX_CONTINUOUS=12;
    try{
      const response=await fetch("/api/maps/archives");
      if(response.ok){
        const data=await response.json();
        archives=data.archives;
        inventory=true;
        verified=archives.filter(a=>a.coverage?.state==="verified");
        // A single explicit archive remains supported (including imports).
        // A multi-source map uses only verified local archive identities.
        if(!params.has("archive")){
          if(verified.length>=2&&verified.length<=MAX_CONTINUOUS)selected="all";
          else if(archives.length&&!archives.some(a=>a.name===selected))selected=archives[0].name;
          else if(!archives.length)selected="all";
        }
        if(verified.length<=MAX_CONTINUOUS)picker.add(new Option("World / downloaded regions","all"));
        for(const item of archives)picker.add(new Option(item.name.replace(/\.pmtiles$/,"").replace(/^region-?/,"")||"Default region",item.name));
        picker.value=selected;
        document.getElementById("map-archive-picker").hidden=picker.options.length<2;
        picker.addEventListener("change",()=>{
          const url=new URL(location.href);url.searchParams.set("archive",picker.value);url.hash="";location.href=url.toString();
        });
      }
    }catch(e){/* Legacy archive remains usable if inventory is unavailable. */}
    const protocol=new pmtiles.Protocol();
    maplibregl.addProtocol("pmtiles",protocol.tile);
    const style={version:8,sources:{},layers:[]};
    let center=[0,15],zoom=2,maxZoom=22,loaded=0,skipped=0,firstLayer=null;
    const all=selected==="all";
    if(all&&(!inventory||verified.length>MAX_CONTINUOUS))throw Error("World view supports up to 12 verified archives in this version. Select an individual map.");
    const candidates=all?verified.map(a=>a.name):[selected];
    const vectorLayers=[];
    const rasterLayers=[];
    for(const [index,name] of candidates.entries()){
      try{
        const archive=location.origin+"/maps/archive.pmtiles?archive="+encodeURIComponent(name);
        const source=new pmtiles.PMTiles(archive);
        const header=await source.getHeader();
        const vector=header.tileType===1;
        const raster=[2,3,4,5].includes(header.tileType);
        if(!vector&&!raster)throw Error("Unsupported PMTiles encoding");
        let layers=[];
        const key="region-"+index;
        if(vector){
          const metadata=await source.getMetadata();
          const names=new Set((metadata.vector_layers||[]).map(l=>l.id));
          if(!["roads","places","water"].every(l=>names.has(l)))throw Error("Not a compatible Protomaps basemap");
          style.glyphs=location.origin+"/map-assets/fonts/{fontstack}/{range}.pbf";
          style.sprite=location.origin+"/map-assets/sprites/v4/light";
          layers=basemaps.layers(key,basemaps.namedFlavor("light"),{lang:"en"});
        }else{layers=[{id:"raster",type:"raster",source:key}];}
        protocol.add(source);
        style.sources[key]={type:vector?"vector":"raster",url:"pmtiles://"+archive,
          bounds:[header.minLon,header.minLat,header.maxLon,header.maxLat],
          attribution:"© OpenStreetMap contributors; preserve original archive attribution"};
        if(all){
          // Shared style ordering across archives prevents a later archive's
          // land fill covering an earlier archive's roads. Raster is below
          // vectors. Overlapping labels may still duplicate.
          const scoped=layers.filter(l=>l.type!=="background").map(l=>({...l,id:key+"-"+l.id}));
          if(vector)vectorLayers.push(scoped);else rasterLayers.push(...scoped);
        }else{
          style.layers=layers;
          center=[header.centerLon,header.centerLat];
          zoom=Math.min(header.maxZoom,Math.max(header.minZoom,header.centerZoom));
          maxZoom=Math.min(22,header.maxZoom+3);
        }
        loaded++;
      }catch(e){if(!all)throw e;skipped++;}
    }
    if(all){
      style.sources["world-land"]={type:"geojson",data:location.origin+"/map-assets/land.geojson"};
      style.layers=[{id:"world-water",type:"background",paint:{"background-color":"#bdd7e5"}},
        {id:"world-land",type:"fill",source:"world-land",paint:{"fill-color":"#dce3cc"}},
        ...rasterLayers];
      const max=vectorLayers.reduce((m,l)=>Math.max(m,l.length),0);
      for(let i=0;i<max;i++)for(const layers of vectorLayers)if(layers[i])style.layers.push(layers[i]);
      firstLayer=style.layers[2]?.id;
      // Keep map zoom independent of each source. MapLibre overzooms
      // individual sources at their own native maximum zoom.
    }
    const coverage=params.has("archive")&&!location.hash
      ? verified.find(item=>item.name===selected)?.coverage
      : null;
    map=new maplibregl.Map({container:"map",style,center,zoom,maxZoom,hash:true});
    if(coverage){
      const [west,south,east,north]=coverage.bbox;
      map.fitBounds([[west,south],[east,north]],{padding:32,maxZoom:coverage.max_zoom,duration:0});
    }
    map.addControl(new maplibregl.NavigationControl(),"top-right");
    map.addControl(new maplibregl.ScaleControl());
    map.on("load",()=>{
      if(all){
        const size=16,data=new Uint8Array(size*size*4);
        for(let y=0;y<size;y++)for(let x=0;x<size;x++)if((x+y)%8<2){const i=(y*size+x)*4;data.set([170,104,45,150],i);}
        map.addImage("unavailable-hatch",{width:size,height:size,data});
        map.addLayer({id:"unavailable-land",type:"fill",source:"world-land",paint:{"fill-pattern":"unavailable-hatch"}},firstLayer);
      }
      mapReady=true;
      message.textContent=all?(loaded+" verified local map archives"+(skipped?" · "+skipped+" incompatible/unavailable":"")+(loaded?" · Orange hatching: no displayed local detail":" · Download maps to add detail")):"Local map loaded";
      document.body.dataset.mapReady="true";
      document.body.dataset.mapArchiveCount=String(loaded);
      if(lastRoute)drawRoute(lastRoute);drawWaypoints();
    });
    map.on("error",event=>{message.textContent="Map resource error: "+(event.error?.message||"inspect local archive");});
    map.on("click",event=>{
      const point=event.lngLat.lng.toFixed(6)+","+event.lngLat.lat.toFixed(6);
      document.getElementById("coordinates").textContent="Lon, lat: "+point;
      if(!pick)return;
      const target=pick==="waypoint"?document.getElementById("waypoint-form").elements.coords:form.elements[pick];
      target.value=point;
      pick=null;
      routeMessage.textContent="Location selected";
    });
  }catch(e){message.textContent="Map unavailable: "+e.message+" Download or import a regional PMTiles archive first.";}
  function drawRoute(route){
    if(!map||!mapReady)return;
    const data={type:"Feature",geometry:{type:"LineString",coordinates:route.coordinates},properties:{}};
    if(map.getSource("route"))map.getSource("route").setData(data);
    else{map.addSource("route",{type:"geojson",data});map.addLayer({id:"route",type:"line",source:"route",paint:{"line-color":"#2963dd","line-width":5}});}
    const bounds=new maplibregl.LngLatBounds();for(const p of route.coordinates)bounds.extend(p);map.fitBounds(bounds,{padding:40,maxZoom:15});document.body.dataset.routeReady="true";
  }
  function readPoint(value){const parts=value.split(",").map(s=>s.trim());if(parts.length!==2||parts.some(s=>!s||!Number.isFinite(Number(s))))throw Error("Use longitude, latitude");return parts.map(Number);}
  for(const field of ["start","end"])document.getElementById("route-"+field).addEventListener("click",()=>{if(!map){routeMessage.textContent="Map unavailable; enter coordinates manually.";return;}pick=field;routeMessage.textContent=field==="start"?"Select a starting point on the map.":"Select a destination on the map.";});
  document.getElementById("route-clear").addEventListener("click",()=>{requestNumber++;lastRoute=null;routeMode=null;pick=null;form.reset();delete document.body.dataset.routeReady;document.getElementById("route-choices").replaceChildren();if(map?.getLayer("route")){map.removeLayer("route");map.removeSource("route");}document.getElementById("route-details").hidden=true;routeMessage.textContent="Route cleared";});
  form.addEventListener("submit",async event=>{
    event.preventDefault();const sequence=++requestNumber;
    const mode=form.elements.mode.value;
    routeMessage.textContent="Calculating on local routing engine…";
    try{
      const response=await fetch("/api/maps/route",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({start:readPoint(form.elements.start.value),end:readPoint(form.elements.end.value),mode,alternatives:Number(form.elements.alternatives.value)})});
      const result=await response.json();if(sequence!==requestNumber)return;
      if(!response.ok)throw Error(typeof result.detail==="string"?result.detail:"Route request failed");
      const choices=document.getElementById("route-choices");choices.replaceChildren();
      const routes=[result,...(result.alternatives||[])];
      function selectRoute(index){
        const chosen=routes[index];lastRoute=chosen;routeMode=mode;drawRoute(chosen);
        routeMessage.textContent=(index?"Alternative "+index:"Primary route")+": "+chosen.distance_km.toFixed(2)+" km · "+Math.round(chosen.duration_seconds/60)+" min estimated. Verify current road conditions.";
        const list=document.getElementById("route-directions");list.replaceChildren();
        for(const step of chosen.instructions){const li=document.createElement("li");li.textContent=step;list.append(li);}
        document.getElementById("route-details").hidden=false;
        for(const [i,b] of [...choices.children].entries())b.setAttribute("aria-pressed",String(i===index));
      }
      routes.forEach((r,i)=>button(choices,(i?"Alternative "+i:"Primary")+" · "+r.distance_km.toFixed(2)+" km",()=>selectRoute(i)));
      selectRoute(0);
      if(routes.length===1&&Number(form.elements.alternatives.value)>0)routeMessage.textContent+=" No alternative route found.";
    }catch(e){if(sequence===requestNumber)routeMessage.textContent=e.message;}
  });
  const planMessage=document.getElementById("plan-message");
  async function planApi(path,body){
    const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    const data=await r.json();if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:"Plan request failed");return data;
  }
  function drawWaypoints(){
    if(!map||!mapReady)return;
    const data={type:"FeatureCollection",features:mapPlans.waypoints.map(w=>({type:"Feature",geometry:{type:"Point",coordinates:[w.lon,w.lat]},properties:{name:w.name,kind:w.kind}}))};
    if(map.getSource("waypoints"))map.getSource("waypoints").setData(data);
    else{map.addSource("waypoints",{type:"geojson",data});map.addLayer({id:"waypoints",type:"circle",source:"waypoints",paint:{"circle-radius":7,"circle-color":"#b74a30","circle-stroke-color":"#fff","circle-stroke-width":2}});
      map.on("click","waypoints",e=>{if(pick)return;const item=e.features?.[0];if(item)new maplibregl.Popup().setLngLat(item.geometry.coordinates).setText(item.properties.name+" · "+item.properties.kind).addTo(map);});
    }
  }
  function button(row,label,handler){const b=document.createElement("button");b.type="button";b.textContent=label;b.addEventListener("click",async()=>{try{await handler();}catch(e){planMessage.textContent=e.message;}});row.append(b);}
  function text(row,value){const n=document.createElement("span");n.textContent=value;row.append(n);}
  async function deletePlan(kind,id){if(await confirmPortalAction("Remove this shared "+kind+"?")){await planApi("/api/admin/maps/plans/delete",{kind,id});await afterPlanChange("Deleted.");}}
  async function afterPlanChange(message){
    try{await refreshPlans();}catch{message+=" Refresh shared plans to see changes.";}
    planMessage.textContent=message;
  }
  async function refreshPlans(){
    const status=await planApi("/api/status");canEdit=!!status.admin;
    document.getElementById("map-manage-downloads").hidden=!canEdit;
    document.getElementById("place-admin").hidden=!canEdit;
    if(canEdit)refreshPlaceIndex().catch(e=>{document.getElementById("place-index-status").textContent=e.message;});
    document.getElementById("plan-admin").hidden=!canEdit;
    mapPlans=await planApi("/api/maps/plans");drawWaypoints();
    const wl=document.getElementById("waypoints-list");wl.replaceChildren();
    for(const w of mapPlans.waypoints){
      const row=document.createElement("div");text(row,w.name+" · "+w.kind+" · "+w.lon+", "+w.lat);
      for(const field of ["start","end"])button(row,"Use as "+field,()=>{form.elements[field].value=w.lon+","+w.lat;});
      if(canEdit)button(row,"Delete",()=>deletePlan("waypoint",w.id));wl.append(row);
    }
    const rl=document.getElementById("routes-list");rl.replaceChildren();
    for(const r of mapPlans.routes){
      const row=document.createElement("div");text(row,r.name+" · "+r.mode);
      button(row,"View",async()=>{requestNumber++;document.getElementById("route-choices").replaceChildren();lastRoute=await planApi("/api/maps/plans/routes/"+r.id);routeMode=r.mode;drawRoute(lastRoute);document.getElementById("route-details").hidden=true;routeMessage.textContent="Saved route snapshot: "+r.name+" — no current routing or closure checks.";});
      for(const fmt of ["gpx","kml"]){const link=document.createElement("a");link.href="/api/maps/export/"+fmt+"?route_id="+r.id;link.textContent=fmt.toUpperCase();row.append(link);}
      if(canEdit)button(row,"Delete",()=>deletePlan("route",r.id));rl.append(row);
    }
    if(!wl.children.length)wl.textContent="No shared waypoints.";
    if(!rl.children.length)rl.textContent="No saved routes.";
  }
  document.getElementById("plans-refresh").addEventListener("click",()=>refreshPlans().then(()=>{planMessage.textContent="";}).catch(e=>{planMessage.textContent=e.message;}));
  document.getElementById("waypoint-pick").addEventListener("click",()=>{if(!map){planMessage.textContent="Enter coordinates manually.";return;}pick="waypoint";routeMessage.textContent="Select a waypoint on the map.";});
  document.getElementById("waypoint-form").addEventListener("submit",async event=>{
    event.preventDefault();const f=event.currentTarget;
    const save=f.querySelector("button:not([type])");
    if(save.disabled)return;
    save.disabled=true;
    try{await planApi("/api/admin/maps/waypoints",{name:f.elements.name.value,kind:f.elements.kind.value,coords:readPoint(f.elements.coords.value)});f.reset();await afterPlanChange("Waypoint saved.");}catch(e){planMessage.textContent=e.message;}
    finally{save.disabled=false;}
  });
  document.getElementById("save-route").addEventListener("submit",async event=>{
    event.preventDefault();const f=event.currentTarget;
    const save=f.querySelector("button:not([type])");
    if(save.disabled)return;
    save.disabled=true;
    try{if(!lastRoute||!routeMode)throw Error("Calculate or display a route first");await planApi("/api/admin/maps/routes",{name:f.elements.name.value,mode:routeMode,coordinates:lastRoute.coordinates});f.reset();await afterPlanChange("Route snapshot saved.");}catch(e){planMessage.textContent=e.message;}
    finally{save.disabled=false;}
  });
  document.getElementById("import-plan").addEventListener("submit",async event=>{
    event.preventDefault();const f=event.currentTarget, file=f.elements.file.files[0];
    const save=f.querySelector("button:not([type])");
    if(save.disabled)return;
    save.disabled=true;
    try{
      if(!file||file.size>1000000)throw Error("Choose a GPX or KML file no larger than 1 MB");
      const fmt=file.name.split(".").pop().toLowerCase();if(!["gpx","kml"].includes(fmt))throw Error("Choose GPX or KML");
      if(!await confirmPortalAction("Import the supported points and tracks into the shared LAN directory? All LAN users will be able to see them."))return;
      const response=await fetch("/api/admin/maps/import/"+fmt,{method:"POST",headers:{"Content-Type":"application/xml"},body:file});
      const data=await response.json();if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Import failed");
      f.reset();await afterPlanChange("Imported "+data.waypoints+" waypoints and "+data.routes+" route snapshots.");
    }catch(e){planMessage.textContent=e.message;}
    finally{save.disabled=false;}
  });
  async function refreshPlaceIndex(){
    const r=await planApi("/api/admin/maps/places");
    document.getElementById("place-index-status").textContent=r.state+" — "+(r.detail||"")+(r.ready?" · "+r.count+" indexed points":" · selected source not indexed");
    document.getElementById("place-build").disabled=!r.source_available||r.state==="building";
  }
  document.getElementById("place-status-refresh").addEventListener("click",()=>refreshPlaceIndex().catch(e=>{document.getElementById("place-index-status").textContent=e.message;}));
  document.getElementById("place-build").addEventListener("click",async()=>{
    if(!await confirmPortalAction("Build an offline search index? This uses CPU, RAM and disk. The selected PBF is not changed."))return;
    try{await planApi("/api/admin/maps/places/build",{});await refreshPlaceIndex();}catch(e){document.getElementById("place-index-status").textContent=e.message;}
  });
  document.getElementById("place-search").addEventListener("submit",async event=>{
    event.preventDefault();const root=document.getElementById("place-results"),msg=document.getElementById("place-message");root.replaceChildren();msg.textContent="Searching…";
    try{
      const r=await planApi("/api/maps/places?q="+encodeURIComponent(event.currentTarget.elements.q.value));
      msg.textContent=r.results.length===30?"Showing the first 30 results":r.results.length===1?"1 result":r.results.length?r.results.length+" results":"No matches in the local map.";
      for(const p of r.results){
        const row=document.createElement("div");text(row,p.title+" · "+p.kind+(p.detail?" · "+p.detail:""));
        for(const field of ["start","end"])button(row,"Use as "+field,()=>{form.elements[field].value=p.lon+","+p.lat;});
        button(row,"Show on map",()=>{if(map)map.flyTo({center:[p.lon,p.lat],zoom:15});else msg.textContent=p.lon+", "+p.lat;});root.append(row);
      }
    }catch(e){msg.textContent=e.message;}
  });
  refreshPlans().catch(e=>{planMessage.textContent=e.message;});
})();
