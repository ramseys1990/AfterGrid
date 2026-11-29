"use strict";
(async()=>{
  const message=document.getElementById("map-status");
  const form=document.getElementById("route-form"), routeMessage=document.getElementById("route-message");
  let map=null, mapReady=false, pick=null, lastRoute=null, requestNumber=0, routeMode=null, mapPlans={waypoints:[],routes:[]}, canEdit=false;
  // Keep the real map mounted and retain route input, overlays and plan state.
  const toolTabs=document.getElementById("ag-map-tabs"),toolPanel=document.getElementById("route-panel");
  let worldGeography;
  function loadWorldGeography(){
    worldGeography??=fetch("/map-assets/land.geojson").then(async response=>{
      if(!response.ok)return null;
      const data=await response.json();
      return data.type==="FeatureCollection"&&Array.isArray(data.features)?data:null;
    }).catch(()=>null);
    return worldGeography;
  }
  const hatchToggle=document.getElementById("coverage-hatching");
  hatchToggle.addEventListener("change",()=>{
    map?.setLayoutProperty("outside-coverage-hatch","visibility",hatchToggle.checked?"visible":"none");
  });
  function addCoverageHatching(west,south,east,north){
    const features=[];
    function addBand(left,bottom,right,top){
      if(bottom>=top)return;
      // Separate hemispheres so the world edges do not share one wrapped polygon.
      for(const [start,end] of [[left,Math.min(right,0)],[Math.max(left,0),right]]){
        if(start>=end)continue;
        features.push({type:"Feature",properties:{},geometry:{type:"Polygon",coordinates:[[
          [start,bottom],[end,bottom],[end,top],[start,top],[start,bottom]
        ]]}});
      }
    }
    const edge=85.05112878;
    const low=Math.max(-edge,Math.min(edge,south)),high=Math.max(-edge,Math.min(edge,north));
    addBand(-180,-edge,west,edge);
    addBand(east,-edge,180,edge);
    addBand(west,-edge,east,low);
    addBand(west,high,east,edge);
    const size=16,pixels=new Uint8Array(size*size*4);
    for(let y=0;y<size;y++)for(let x=0;x<size;x++){
      if((x+y)%size<2)pixels.set([173,96,31,88],(y*size+x)*4);
    }
    map.addImage("coverage-hatch",{width:size,height:size,data:pixels});
    map.addSource("outside-coverage",{type:"geojson",data:{type:"FeatureCollection",features}});
    map.addLayer({
      id:"outside-coverage-hatch",type:"fill",source:"outside-coverage",
      layout:{visibility:hatchToggle.checked?"visible":"none"},
      paint:{"fill-pattern":"coverage-hatch","fill-antialias":false}
    },"downloaded-bounds");
    hatchToggle.closest("label").hidden=false;
  }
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
  for(const button of toolTabs.querySelectorAll("button"))button.addEventListener("click",()=>selectMapTools(button.dataset.agMapTab));
  selectMapTools(mobileMap.matches?"map":"all");
  try{
    const archive=location.origin+"/maps/archive.pmtiles";
    const availability=await fetch(archive,{method:"HEAD"});
    if(availability.status===404)showUnavailableMap(true);
    else{
      if(!availability.ok)throw Error("Map archive unavailable");
      const protocol=new pmtiles.Protocol();
      maplibregl.addProtocol("pmtiles",protocol.tile);
      const source=new pmtiles.PMTiles(archive);
      protocol.add(source);
      const header=await source.getHeader();
      const vector=header.tileType===1;
      const raster=[2,3,4,5].includes(header.tileType);
      if(!vector&&!raster)throw Error("Unsupported encoding; use Protomaps MVT or raster PMTiles.");
      const style={version:8,sources:{region:{type:vector?"vector":"raster",url:"pmtiles://"+archive,attribution:"© OpenStreetMap contributors; preserve original archive attribution"}},layers:[]};
      if(vector){
        const metadata=await source.getMetadata();
        const layers=new Set((metadata.vector_layers||[]).map(l=>l.id));
        if(!["roads","places","water"].every(l=>layers.has(l)))throw Error("Not a compatible Protomaps basemap. Use the native Maps viewer for other schemas.");
        style.glyphs=location.origin+"/map-assets/fonts/{fontstack}/{range}.pbf";
        style.sprite=location.origin+"/map-assets/sprites/v4/light";
        style.layers=basemaps.layers("region",basemaps.namedFlavor("light"),{lang:"en"});
      }else{style.layers=[{id:"region-raster",type:"raster",source:"region"}];}
      const geography=await loadWorldGeography();
      if(geography){
        style.sources.world={type:"geojson",data:geography,attribution:"Natural Earth"};
        const backgrounds=style.layers.filter(layer=>layer.type==="background");
        style.layers=[
          ...(backgrounds.length?backgrounds:[{id:"world-water",type:"background",paint:{"background-color":"#c9dce6"}}]),
          {id:"world-land",type:"fill",source:"world",paint:{"fill-color":"#e7d8b7","fill-outline-color":"#ae9a75"}},
          ...style.layers.filter(layer=>layer.type!=="background")
        ];
      }
      const {minLon:west,minLat:south,maxLon:east,maxLat:north}=header;
      const bounds=[west,south,east,north];
      const hasBounds=bounds.every(Number.isFinite)&&west>=-180&&east<=180&&south>=-90&&north<=90&&west<east&&south<north;
      const worldBounds=hasBounds&&east-west===360;
      const outline=hasBounds&&!worldBounds;
      if(outline){
        style.sources.coverage={type:"geojson",data:{
          type:"Feature",properties:{},geometry:{type:"LineString",coordinates:[[west,south],[east,south],[east,north],[west,north],[west,south]]}
        }};
        style.layers.push({id:"downloaded-bounds",type:"line",source:"coverage",paint:{
          "line-color":"#365745","line-width":2,"line-dasharray":[3,2]
        }});
      }
      map=new maplibregl.Map({container:"map",style,center:[header.centerLon,header.centerLat],zoom:Math.min(header.maxZoom,Math.max(header.minZoom,header.centerZoom)),maxZoom:Math.min(22,header.maxZoom+3),hash:true});
      map.addControl(new maplibregl.NavigationControl(),"top-right");
      map.addControl(new maplibregl.ScaleControl());
      map.on("load",()=>{mapReady=true;message.textContent="Local map ready";
        document.getElementById("map-coverage").hidden=false;
        document.getElementById("coverage-detail").textContent=outline?"Dashed outline: estimated downloaded coverage":worldBounds?"Archive bounds span all longitudes":"Downloaded coverage boundary unavailable";
        document.getElementById("map-world-view").hidden=!geography;
        document.getElementById("coverage-overview").hidden=!geography||!outline;
        if(geography&&outline)addCoverageHatching(west,south,east,north);
        for(const id of ["route-start","route-end","waypoint-pick"])document.getElementById(id).disabled=false;
        document.getElementById("coordinates").hidden=false;document.body.dataset.mapReady="true";if(lastRoute)drawRoute(lastRoute);drawWaypoints();});
      map.on("error",()=>{message.textContent="Part of the map could not load. Check the archive in Resources.";});
      map.on("click",event=>{document.getElementById("coordinates").textContent=event.lngLat.lat.toFixed(6)+", "+event.lngLat.lng.toFixed(6);if(pick){const target=pick==="waypoint"?document.getElementById("waypoint-form").elements.coords:form.elements[pick];target.value=event.lngLat.lng.toFixed(6)+","+event.lngLat.lat.toFixed(6);pick=null;routeMessage.textContent="Location selected";}});
    }
  }catch{
    showUnavailableMap(false);
  }
  document.getElementById("map-world-view").addEventListener("click",()=>{
    map?.fitBounds([[-175,-70],[175,78]],{padding:12,maxZoom:2,duration:0});
  });
  function showUnavailableMap(missing){
    message.textContent="";
    document.getElementById("map").hidden=true;
    if(!missing){
      document.getElementById("map-empty-title").textContent="Could not open the offline map";
      document.getElementById("map-empty-help").textContent="Ask an administrator to check the archive, or try reloading the page.";
    }
    document.getElementById("map-empty").hidden=false;
    void drawWorldOverview();
  }
  async function drawWorldOverview(){
    const canvas=document.getElementById("world-overview"),ctx=canvas.getContext("2d");
    if(!ctx)return;
    try{
      const geography=await loadWorldGeography();
      if(!geography)return;
      const w=canvas.width,h=canvas.height;
      const land=new Path2D();
      for(const {geometry} of geography.features){
        const polygons=geometry?.type==="Polygon"?[geometry.coordinates]:
          geometry?.type==="MultiPolygon"?geometry.coordinates:[];
        for(const polygon of polygons)for(const ring of polygon){
          ring.forEach(([lon,lat],index)=>{
            const x=(lon+180)*w/360,y=(90-lat)*h/180;
            if(index===0)land.moveTo(x,y);
            else land.lineTo(x,y);
          });
          land.closePath();
        }
      }
      const paint=()=>{
        const css=getComputedStyle(canvas);
        ctx.fillStyle=css.getPropertyValue("--ag-bg").trim();
        ctx.fillRect(0,0,w,h);
        ctx.fillStyle=css.getPropertyValue("--ag-hero").trim();
        ctx.fill(land,"evenodd");
        ctx.save();
        ctx.clip(land,"evenodd");
        ctx.strokeStyle=css.getPropertyValue("--ag-overview-hatch").trim();
        ctx.lineWidth=1.5;ctx.beginPath();
        for(let x=-h;x<w;x+=12){ctx.moveTo(x,0);ctx.lineTo(x+h,h);}
        ctx.stroke();ctx.restore();
        ctx.strokeStyle=css.getPropertyValue("--ag-muted").trim();
        ctx.lineWidth=1;ctx.stroke(land);
      };
      paint();
      const theme=new MutationObserver(paint);
      theme.observe(document.documentElement,{attributes:true,attributeFilter:["data-ag-theme","data-ag-mode"]});
      document.getElementById("map-overview").hidden=false;
    }catch{
      // Keep the download instructions available if the bundled overview is missing.
    }
  }
  function drawRoute(route){
    if(!map||!mapReady)return;
    const data={type:"Feature",geometry:{type:"LineString",coordinates:route.coordinates},properties:{}};
    if(map.getSource("route"))map.getSource("route").setData(data);
    else{map.addSource("route",{type:"geojson",data});map.addLayer({id:"route",type:"line",source:"route",paint:{"line-color":"#2963dd","line-width":5}});}
    const bounds=new maplibregl.LngLatBounds();for(const p of route.coordinates)bounds.extend(p);map.fitBounds(bounds,{padding:40,maxZoom:15});document.body.dataset.routeReady="true";
  }
  function readPoint(value){const parts=value.split(",").map(s=>s.trim());if(parts.length!==2||parts.some(s=>!s||!Number.isFinite(Number(s))))throw Error("Use longitude, latitude");return parts.map(Number);}
  for(const field of ["start","end"])document.getElementById("route-"+field).addEventListener("click",()=>{if(!map){routeMessage.textContent="Map unavailable; enter coordinates manually.";return;}pick=field;routeMessage.textContent="Click the map to choose "+field;});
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
      if(routes.length===1&&Number(form.elements.alternatives.value)>0)routeMessage.textContent+=" No alternate returned by Valhalla.";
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
  async function deletePlan(kind,id){if(await confirmPortalAction("Remove this shared "+kind+"?")){await planApi("/api/admin/maps/plans/delete",{kind,id});await refreshPlans();}}
  async function refreshPlans(){
    const status=await planApi("/api/status");canEdit=!!status.admin;
    document.getElementById("map-download-link").hidden=!canEdit;
    if(canEdit&&document.getElementById("map-empty-title").textContent==="No offline map installed"){
      document.getElementById("map-empty-help").textContent="Download or import a regional map to view it offline.";
    }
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
  document.getElementById("plans-refresh").addEventListener("click",()=>refreshPlans().catch(e=>{planMessage.textContent=e.message;}));
  document.getElementById("waypoint-pick").addEventListener("click",()=>{if(!map){planMessage.textContent="Enter coordinates manually.";return;}pick="waypoint";routeMessage.textContent="Click map to choose waypoint";});
  document.getElementById("waypoint-form").addEventListener("submit",async event=>{
    event.preventDefault();const f=event.currentTarget;
    try{await planApi("/api/admin/maps/waypoints",{name:f.elements.name.value,kind:f.elements.kind.value,coords:readPoint(f.elements.coords.value)});f.reset();await refreshPlans();planMessage.textContent="Waypoint saved.";}catch(e){planMessage.textContent=e.message;}
  });
  document.getElementById("save-route").addEventListener("submit",async event=>{
    event.preventDefault();const f=event.currentTarget;
    try{if(!lastRoute||!routeMode)throw Error("Calculate or display a route first");await planApi("/api/admin/maps/routes",{name:f.elements.name.value,mode:routeMode,coordinates:lastRoute.coordinates});f.reset();await refreshPlans();planMessage.textContent="Route snapshot saved.";}catch(e){planMessage.textContent=e.message;}
  });
  document.getElementById("import-plan").addEventListener("submit",async event=>{
    event.preventDefault();const f=event.currentTarget, file=f.elements.file.files[0];
    try{
      if(!file||file.size>1000000)throw Error("Choose a GPX or KML file no larger than 1 MB");
      const fmt=file.name.split(".").pop().toLowerCase();if(!["gpx","kml"].includes(fmt))throw Error("Choose GPX or KML");
      if(!await confirmPortalAction("Import the supported points and tracks into the shared LAN directory? All LAN users will be able to see them."))return;
      const response=await fetch("/api/admin/maps/import/"+fmt,{method:"POST",headers:{"Content-Type":"application/xml"},body:file});
      const data=await response.json();if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Import failed");
      await refreshPlans();f.reset();planMessage.textContent="Imported "+data.waypoints+" waypoints and "+data.routes+" route snapshots.";
    }catch(e){planMessage.textContent=e.message;}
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
    event.preventDefault();const root=document.getElementById("place-results"),msg=document.getElementById("place-message");root.replaceChildren();msg.textContent="Searching local points…";
    try{
      const r=await planApi("/api/maps/places?q="+encodeURIComponent(event.currentTarget.elements.q.value));
      msg.textContent=r.results.length?r.results.length+" matching points (up to 30)":"No matching indexed points";
      for(const p of r.results){
        const row=document.createElement("div");text(row,p.title+" · "+p.kind+(p.detail?" · "+p.detail:""));
        for(const field of ["start","end"])button(row,"Use as "+field,()=>{form.elements[field].value=p.lon+","+p.lat;});
        button(row,"Show on map",()=>{if(map)map.flyTo({center:[p.lon,p.lat],zoom:15});else msg.textContent=p.lon+", "+p.lat;});root.append(row);
      }
    }catch(e){msg.textContent=e.message;}
  });
  refreshPlans().catch(e=>{planMessage.textContent=e.message;});
})();
