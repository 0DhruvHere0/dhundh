const HORIZONS=[12,24,36];
const STALE_AFTER_MS=6*60*60*1000;

const state={
  snapshot:null,
  selectedLocation:null,
  selectedHorizon:24,
  activeView:"overview",
  search:"",
  mapVisible:localStorage.getItem("dhundh-map-visible")!=="false",
  layers:{fog:true,weather:true,radar:false},
  map:null,
  markerLayer:null,
};

function element(tag,className,text){
  const node=document.createElement(tag);
  if (className) node.className=className;
  if (text!==undefined) node.textContent=text;
  return node;
}
function clear(node){
  while (node.firstChild) node.removeChild(node.firstChild);
}
function isObject(value){
  return value!==null && typeof value==="object" && !Array.isArray(value);
}
function locations(){
  return Array.isArray(state.snapshot?.locations)?state.snapshot.locations:[];
}
function selected(){
  return locations().find(item=>item.name===state.selectedLocation)||locations()[0]||null;
}
function asNumber(value){
  return typeof value==="number" && Number.isFinite(value)?value:null;
}
function formatIST(value,options={dateStyle:"medium",timeStyle:"short"}){
  if (!value) return "—";
  const date=new Date(String(value).replace("Z","+00:00"));
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-IN",{...options,timeZone:"Asia/Kolkata"});
}
function formatAge(value){
  if (!value) return "time unavailable";
  const date=new Date(String(value).replace("Z","+00:00"));
  if (Number.isNaN(date.getTime())) return "time unavailable";
  const minutes=Math.max(0,Math.round((Date.now()-date.getTime())/60000));
  if (minutes<60) return `${minutes}m ago`;
  return `${Math.round(minutes/60)}h ago`;
}
function snapshotIsStale(){
  const value=state.snapshot?.generated_at;
  if (!value) return true;
  const date=new Date(String(value).replace("Z","+00:00"));
  return Number.isNaN(date.getTime())||Date.now()-date.getTime()>STALE_AFTER_MS;
}
function forecastIsStale(record){
  const issued=Date.parse(record?.issue_time||"");
  return !Number.isFinite(issued)||Date.now()-issued>STALE_AFTER_MS||issued>Date.now();
}
function probabilityFor(location,horizon){
  const key=`${horizon}h`;
  const fog=isObject(location?.fog_probabilities)?location.fog_probabilities:{};
  const live=Array.isArray(location?.live)?location.live:[];
  const records=live.filter(record=>Number(record?.horizon)===horizon&&asNumber(record?.probability)!==null);
  if (records.length){
    records.sort((a,b)=>String(b.issue_time||"").localeCompare(String(a.issue_time||"")));
    return {value:asNumber(records[0].probability),source:"live",record:records[0],stale:forecastIsStale(records[0])};
  }
  if (fog.available===true&&asNumber(fog[key])!==null){
    return {value:asNumber(fog[key]),source:"snapshot",record:null};
  }
  return {value:null,source:null,record:null};
}
function probabilityColor(value){
  if (value===null) return "#65717a";
  if (value>=.8) return "#d87363";
  if (value>=.6) return "#e4b867";
  if (value>=.4) return "#d6c071";
  return "#72b89a";
}
function riskLabel(value){
  if (value===null) return "No forecast";
  if (value>=.8) return "High risk";
  if (value>=.6) return "Elevated risk";
  if (value>=.4) return "Watch";
  return "Low risk";
}
function renderSnapshotStatus(){
  const host=document.getElementById("snapshot-status");
  clear(host);
  if (!state.snapshot){
    host.className="snapshot-status error";
    host.append(element("span",null,"Snapshot unavailable"));
    return;
  }
  const stale=snapshotIsStale();
  host.className=`snapshot-status${stale?" stale":""}`;
  const dot=element("span","status-dot");
  dot.style.background=stale?"var(--yellow)":"var(--green)";
  host.append(dot,element("span",null,`${stale?"Stale snapshot":"Snapshot current"} · generated ${formatIST(state.snapshot.generated_at)} (${formatAge(state.snapshot.generated_at)})`));
}
function renderLocationList(){
  const host=document.getElementById("location-list");
  clear(host);
  for (const location of locations()){
    const button=element("button","location-button");
    button.type="button";
    if (location.name===state.selectedLocation) button.classList.add("active");
    button.append(element("span","location-code",location.name||"Unknown"),element("span","location-kind","ASOS"));
    button.addEventListener("click",()=>{state.selectedLocation=location.name;renderAll();});
    host.append(button);
  }
  if (!locations().length) host.append(element("div","empty-state","No configured locations."));
}
function renderHorizons(){
  const host=document.getElementById("horizon-list");
  clear(host);
  for (const horizon of HORIZONS){
    const button=element("button","horizon-button",`${horizon}h`);
    button.type="button";
    if (horizon===state.selectedHorizon) button.classList.add("active");
    button.addEventListener("click",()=>{state.selectedHorizon=horizon;renderAll();});
    host.append(button);
  }
}
function renderLayers(){
  const host=document.getElementById("layer-list");
  clear(host);
  const definitions=[["fog","ML fog probability",false],["weather","Current weather",true],["radar","Precipitation radar",true]];
  for (const [key,label,disabled] of definitions){
    const wrapper=element("label",`layer-control${disabled?" disabled":""}`);
    const input=document.createElement("input");
    input.type="checkbox";
    input.checked=state.layers[key];
    input.disabled=disabled;
    input.addEventListener("change",()=>{state.layers[key]=input.checked;renderMap();});
    const text=element("span");
    text.append(element("span",null,label));
    if (disabled) text.append(element("small",null,"Not provided by snapshot"));
    wrapper.append(input,text);
    host.append(wrapper);
  }
}
function ensureMap(){
  if (state.map||typeof L==="undefined") return;
  state.map=L.map("forecast-map",{zoomControl:false,attributionControl:true});
  L.control.zoom({position:"bottomright"}).addTo(state.map);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18,attribution:"© OpenStreetMap contributors"}).addTo(state.map);
  state.markerLayer=L.layerGroup().addTo(state.map);
}
function popupFor(location,probability){
  const wrapper=element("div");
  wrapper.append(element("strong",null,location.name||"Location"));
  wrapper.append(element("div",null,`${riskLabel(probability.value)} · ${probability.value===null?"No data":`${Math.round(probability.value*100)}%`}`));
  wrapper.append(element("div",null,"ML fog probability only; historical data is separate."));
  return wrapper;
}
function renderMap(){
  ensureMap();
  if (!state.map||!state.markerLayer) return;
  state.markerLayer.clearLayers();
  const points=[];
  for (const location of locations()){
    if (state.search&&!(String(location.name||"").toLowerCase().includes(state.search.toLowerCase()))) continue;
    const latitude=asNumber(location.latitude);
    const longitude=asNumber(location.longitude);
    if (latitude===null||longitude===null) continue;
    const result=state.layers.fog?probabilityFor(location,state.selectedHorizon):{value:null};
    const marker=L.circleMarker([latitude,longitude],{
      radius:location.name===state.selectedLocation?10:7,
      color:probabilityColor(result.value),
      fillColor:probabilityColor(result.value),
      fillOpacity:location.name===state.selectedLocation ? .82 : .58,
      weight:location.name===state.selectedLocation?2:1,
    });
    marker.bindTooltip(`${location.name||"Station"} · ${riskLabel(result.value)}`,{direction:"top"});
    marker.bindPopup(popupFor(location,result));
    marker.on("click",()=>{state.selectedLocation=location.name;renderAll();});
    marker.addTo(state.markerLayer);
    points.push([latitude,longitude]);
  }
  if (points.length===1) state.map.setView(points[0],9);
  if (points.length>1) state.map.fitBounds(points,{padding:[30,30]});
  window.setTimeout(()=>state.map.invalidateSize(),50);
}
function renderMapVisibility(){
  const panel=document.querySelector(".map-panel");
  const button=document.getElementById("map-toggle");
  if (!panel||!button) return;
  panel.classList.toggle("is-hidden",!state.mapVisible);
  button.textContent=state.mapVisible?"Hide map":"Show map";
  button.setAttribute("aria-expanded",String(state.mapVisible));
  if (state.mapVisible&&state.map) window.setTimeout(()=>state.map.invalidateSize(),50);
}
function toggleMapVisibility(){
  state.mapVisible=!state.mapVisible;
  localStorage.setItem("dhundh-map-visible",String(state.mapVisible));
  renderMapVisibility();
}
function renderSummary(){
  const host=document.getElementById("summary-strip");
  if (!host) return;
  clear(host);
  const location=selected();
  const result=probabilityFor(location,state.selectedHorizon);
  const weather=isObject(location?.current_weather)?location.current_weather:{};
  const model=isObject(location?.models)?location.models:{};
  const cards=[
    ["FOG PROBABILITY",result.value===null?"No data":`${Math.round(result.value*100)}%`,`${state.selectedHorizon}h horizon · ${result.stale?"stale forecast":result.value===null?"awaiting model":result.source==="live"?"live record":"snapshot record"}`,result.value===null?"":"orange"],
    ["CURRENT WEATHER",weather.available===true?"Available":"Unavailable",weather.available===true?formatIST(weather.observed_at):"No live observation",weather.available===true?"green":""],
    ["MODEL STATUS",model.available===true?"Operational":"Not loaded",model.available===true?`Version ${model.version||"unversioned"}`:"Artifacts unavailable",model.available===true?"green":""],
    ["DATA FRESHNESS",snapshotIsStale()?"Stale":"Current",formatAge(state.snapshot?.generated_at),snapshotIsStale()?"":"green"],
  ];
  cards.forEach(([label,value,meta,kind])=>{const card=element("div","summary-card");card.append(element("div","summary-label",label),element("div",`summary-value ${kind}`,value),element("div","summary-meta",meta));host.append(card);});
}
function renderMapPills(){
  const host=document.getElementById("map-layer-pills");
  if (!host) return;
  clear(host);
  [["fog","ML fog probability",false],["weather","Current weather",true],["radar","Precipitation radar",true]].forEach(([key,label,disabled])=>{const button=element("button",`layer-pill${state.layers[key]&&!disabled?" active":""}`,label);button.type="button";button.disabled=disabled;button.title=disabled?"This layer is not present in the current snapshot":"Toggle map layer";button.addEventListener("click",()=>{if(button.disabled)return;state.layers[key]=!state.layers[key];renderMapPills();renderLayers();renderMap();});host.append(button);});
}
function renderForecastView(){
  const host=document.getElementById("forecast-board");
  if (!host) return;
  clear(host);
  const location=selected();
  HORIZONS.forEach(horizon=>{const result=probabilityFor(location,horizon);const row=element("div","forecast-row");const label=element("div");label.append(element("div","forecast-row-label",`${horizon} hours`),element("div","forecast-row-meta",result.value===null?"No live prediction record":result.record?.calibrated===true?"Calibrated probability":"Model probability"));const bar=element("div","forecast-bar");const fill=element("span");fill.style.width=result.value===null?"0%":`${Math.round(result.value*100)}%`;if(result.value!==null)fill.style.background=probabilityColor(result.value);bar.append(fill);row.append(label,bar,element("div","forecast-value",result.value===null?"No data":`${Math.round(result.value*100)}%`));host.append(row);});
}
function renderHistoricalView(){
  const location=selected();
  const history=isObject(location?.historical)?location.historical:null;
  const chart=document.getElementById("historical-chart");
  const table=document.getElementById("audit-table");
  if (!chart||!table) return;
  clear(chart);clear(table);
  chart.append(element("div","chart-title","Winter audit composition"),element("div","chart-subtitle",`${location?.name||"Station"} · hourly METAR classification`));
  if (!history){chart.append(element("div","empty-state","No historical audit summary is available."));table.append(element("div","empty-state","No audit rows are available."));return;}
  const total=Math.max(1,Number(history.total_hours)||1);const column=element("div","bar-chart");[["clear",history.clear_hours||0],["fog",history.fog_hours||0],["unknown",history.unknown_hours||0]].forEach(([kind,value])=>{const item=element("div","chart-column");const bar=element("div",`chart-bar ${kind}`);bar.style.height=`${Math.max(2,Math.round(Number(value)/total*100))}%`;bar.title=`${kind}: ${value}`;item.append(bar);column.append(item);});chart.append(column);const labels=element("div","chart-labels");["Clear","Fog","Unknown"].forEach(label=>labels.append(element("div","chart-label",label)));chart.append(labels);const legend=element("div","chart-legend","");legend.innerHTML="<span><i class=clear></i>Clear</span><span><i class=fog></i>Fog</span><span><i class=unknown></i>Unknown</span>";chart.append(legend);
  table.append(element("div","chart-title","Audit summary"));const grid=document.createElement("table");grid.className="audit-table";[["Expected hours",history.total_hours],["Observed hours",history.covered_hours],["Coverage",history.coverage_pct===null?"—":`${history.coverage_pct}%`],["Fog days",Array.isArray(history.fog_days)?history.fog_days.length:"—"],["Fog events",history.fog_event_count],["Zero-visibility reports",history.zero_visibility_observations]].forEach(([label,value])=>{const row=document.createElement("tr");row.append(element("th",null,label),element("td",null,String(value??"—")));grid.append(row);});table.append(grid);
}
function renderPerformanceView(){
  const host=document.getElementById("performance-metrics");
  if (!host) return;
  clear(host);const verification=isObject(selected()?.verification)?selected().verification:null;
  [["Evaluated predictions","n","Verification is not populated"],["Precision","precision","Live verification is not populated"],["Recall","recall","Live verification is not populated"],["False-alarm rate","false_alarm_rate","Requires verified negatives"],["Event precision","event_precision","Requires verified events"],["Event recall","event_recall","Requires verified events"]].forEach(([label,key,meta])=>{const value=verification&&verification[key]!==null&&verification[key]!==undefined?String(verification[key]):"No data";const card=element("article","metric-card");card.append(element("h3",null,label),element("div","big",value),element("p",null,verification?"Reported from the stored verification contract.":meta));host.append(card);});
}
function renderSourceStatus(){
  const host=document.getElementById("source-status");
  if (!host) return;
  clear(host);host.append(element("div","eyebrow","DATA SOURCES"),element("h3",null,"Transparent by design"),element("p",null,"Historical labels come from IEM METAR/ASOS. Live forecasts will use Open-Meteo GFS after model artifacts and forecast inputs are available."));const note=element("div","integrity-note");note.append(element("strong",null,"Current state"),document.createTextNode(" The snapshot has historical audit data but no live prediction records."));host.append(note);
}
function activateView(view){
  state.activeView=view;
  document.querySelectorAll(".view").forEach(item=>item.classList.toggle("active-view",item.id===`view-${view}`));
  document.querySelectorAll(".nav-item").forEach(item=>item.classList.toggle("active",item.dataset.view===view));
  if(view==="forecast") renderForecastView();
  if(view==="historical") renderHistoricalView();
  if(view==="performance") renderPerformanceView();
}
function renderSelectedLocation(){
  const location=selected();
  const host=document.getElementById("selected-location");
  clear(host);
  if (!location){host.append(element("div","empty-state","No location is configured in this snapshot."));return;}
  const result=probabilityFor(location,state.selectedHorizon);
  const heading=element("div","card-heading");
  const title=element("div");
  title.append(element("div","card-title",location.name||"Unknown location"));
  title.append(element("div","card-subtitle",`${asNumber(location.latitude)?.toFixed(4)??"—"}°N · ${asNumber(location.longitude)?.toFixed(4)??"—"}°E · airport proxy`));
  heading.append(title,element("span",`badge${result.value===null?" warning":" available"}`,result.value===null?"MODEL UNAVAILABLE":"FORECAST AVAILABLE"));
  const layout=element("div","probability-layout");
  const value=element("div",`probability-value${result.value===null?" none":""}`,result.value===null?"No data":`${Math.round(result.value*100)}%`);
  const label=element("div","probability-label",`${state.selectedHorizon}h fog probability · ${result.value===null?"No live prediction record":riskLabel(result.value)}`);
  const valueBlock=element("div");
  valueBlock.append(value,label);
  const meter=element("div");
  meter.append(element("div","risk-meter"));
  if (result.value!==null){
    const fill=element("div","risk-meter-fill");
    fill.style.width=`${Math.round(result.value*100)}%`;
    fill.style.background=probabilityColor(result.value);
    meter.firstChild.append(fill);
  }
  layout.append(valueBlock,meter);
  host.append(heading,layout);
  if (result.value===null){
    const note=element("div","integrity-note");
    note.append(element("strong",null,"Live forecast not available"),document.createTextNode(" Model artifacts or live prediction records are absent. Historical fog totals below are not substituted for a forecast."));
    host.append(note);
  }
}
function valueWithUnit(value,unit=""){
  const number=asNumber(value);
  return number===null?"—":`${number.toFixed(1)}${unit}`;
}
function renderWeather(){
  const location=selected();
  const host=document.getElementById("current-weather");
  clear(host);
  const heading=element("div","card-heading");
  heading.append(element("div","card-title","Current conditions"));
  const weather=isObject(location?.current_weather)?location.current_weather:{};
  heading.append(element("span",`badge${weather.available===true?" available":" warning"}`,weather.available===true?"OBSERVATION AVAILABLE":"DATA UNAVAILABLE"));
  host.append(heading);
  if (weather.available!==true){
    const empty=element("div","empty-state");
    empty.append(element("strong",null,"No current weather in snapshot"),document.createTextNode(` The static contract contains no live observation for ${location?.name||"this location"}.`));
    host.append(empty);
    return;
  }
  const grid=element("div","weather-grid");
  [["Temperature",valueWithUnit(weather.temperature,"°C")],["Dew point",valueWithUnit(weather.dew_point,"°C")],["Wind",valueWithUnit(weather.wind_speed," m/s")],["Low cloud",valueWithUnit(weather.cloud_cover,"%")]].forEach(([label,value])=>{
    const item=element("div","metric");
    item.append(element("div","weather-value",value),element("div","weather-label",label));
    grid.append(item);
  });
  host.append(grid,element("div","card-subtitle",`${weather.stale===true?"Stale · ":"Observed "}${formatIST(weather.observed_at)}`));
}
function renderTimeline(){
  const location=selected();
  const host=document.getElementById("timeline");
  clear(host);
  const head=element("div","timeline-head");
  head.append(element("div","timeline-title","Forecast timeline"),element("div","timeline-note",`${state.selectedHorizon}h horizon · UTC source / IST display`));
  host.append(head);
  const live=Array.isArray(location?.live)?location.live:[];
  const records=live.filter(record=>Number(record?.horizon)===state.selectedHorizon);
  const times=Array.isArray(location?.forecast_hours)?location.forecast_hours:[];
  const entries=records.length?records.map(record=>({time:record.target_time,probability:asNumber(record.probability),issue:record.issue_time})):times.map(time=>({time,probability:null,issue:null}));
  entries.sort((a,b)=>String(a.time||"").localeCompare(String(b.time||"")));
  if (!entries.length){
    const empty=element("div","empty-state");
    empty.append(element("strong",null,"No hourly forecast records"),document.createTextNode(" The snapshot currently contains no future forecast timeline. This is distinct from the historical audit."));
    host.append(empty);
    return;
  }
  const scroll=element("div","timeline-scroll");
  for (const entry of entries.slice(0,24)){
    const item=element("div","timeline-item");
    item.append(element("div","timeline-time",formatIST(entry.time,{weekday:"short",hour:"2-digit",minute:"2-digit"})));
    item.append(element("div","timeline-prob",entry.probability===null?"No data":`${Math.round(entry.probability*100)}%`));
    item.append(element("div","timeline-target",entry.issue?`Issued ${formatIST(entry.issue)}`:"No prediction record"));
    scroll.append(item);
  }
  host.append(scroll);
}
function renderAlerts(){
  const location=selected();
  const host=document.getElementById("alerts");
  clear(host);
  const title=element("div","rail-title");
  title.append(element("span",null,"Alerts & activity"),element("small",null,"LIVE"));
  host.append(title);
  const live=Array.isArray(location?.live)?location.live:[];
  const alerts=live.filter(record=>!forecastIsStale(record)&&asNumber(record?.probability)!==null&&asNumber(record.probability)>=.6);
  if (alerts.length){
    alerts.slice(0,3).forEach(record=>{
      const card=element("div","rail-card");
      card.append(element("div","rail-card-title",`${record.horizon}h fog risk · ${Math.round(record.probability*100)}%`));
      card.append(element("div","rail-card-meta",`Target ${formatIST(record.target_time)} · ${record.model_available===true?"model active":"model unavailable"}`));
      host.append(card);
    });
  }else{
    const card=element("div","rail-card");
    card.append(element("div","rail-card-title","No live alerts"),element("div","rail-card-meta","No live prediction records with an available probability are present."));
    host.append(card);
  }
  const note=element("div","integrity-note");
  note.append(element("strong",null,"Historical ≠ live"),document.createTextNode(" Audit activity is shown separately and never promoted to a forecast alert."));
  host.append(note);
}
function renderModelStatus(){
  const location=selected();
  const host=document.getElementById("model-status");
  clear(host);
  const title=element("div","rail-title");
  title.append(element("span",null,"Model status"),element("small",null,"M4 / M6"));
  host.append(title);
  const model=isObject(location?.models)?location.models:{};
  const available=model.available===true;
  const card=element("div","rail-card");
  card.append(element("div","rail-card-title",available?"Artifact available":"Artifact unavailable"));
  card.append(element("div","rail-card-meta",available?`Version ${model.version||"unversioned"}.`:"No trained model artifact was found; probabilities remain unavailable."));
  host.append(card);
}
function renderHistorical(){
  const location=selected();
  const host=document.getElementById("historical-summary");
  clear(host);
  const title=element("div","rail-title");
  title.append(element("span",null,"Historical audit"),element("small",null,"METAR"));
  host.append(title);
  const history=isObject(location?.historical)?location.historical:null;
  if (!history){host.append(element("div","empty-state","No historical audit summary is available."));return;}
  const table=document.createElement("table");
  table.className="history-table";
  [["Coverage",valueWithUnit(history.coverage_pct,"%")],["Fog hours",history.fog_hours??"—"],["Fog events",history.fog_event_count??"—"],["Unknown hours",history.unknown_hours??"—"],["Observed hours",history.covered_hours??"—"]].forEach(([label,value])=>{
    const row=document.createElement("tr");
    row.append(element("th",null,label),element("td",null,String(value)));
    table.append(row);
  });
  host.append(table);
}
function renderVerification(){
  const location=selected();
  const host=document.getElementById("verification-summary");
  clear(host);
  const title=element("div","rail-title");
  title.append(element("span",null,"Verification"),element("small",null,"M9"));
  host.append(title);
  const verification=isObject(location?.verification)?location.verification:null;
  if (!verification){host.append(element("div","empty-state","Live verification is not populated yet. Metrics will appear after predictions are compared with later METAR observations."));return;}
  const card=element("div","rail-card");
  card.append(element("div","rail-card-title",`${verification.n??0} evaluated predictions`));
  card.append(element("div","rail-card-meta",`Precision ${verification.precision===null||verification.precision===undefined?"—":`${Math.round(verification.precision*100)}%`} · Recall ${verification.recall===null||verification.recall===undefined?"—":`${Math.round(verification.recall*100)}%`}`));
  host.append(card);
}
function renderAll(){
  renderSummary();
  renderSnapshotStatus();
  renderLocationList();
  renderHorizons();
  renderLayers();
  renderMap();
  renderMapPills();
  renderMapVisibility();
  renderSelectedLocation();
  renderWeather();
  renderTimeline();
  renderAlerts();
  renderModelStatus();
  renderHistorical();
  renderVerification();
  renderForecastView();
  renderHistoricalView();
  renderPerformanceView();
  renderSourceStatus();
  document.getElementById("page-location").textContent=selected()?.name||"—";
  document.getElementById("rail-date").textContent=new Intl.DateTimeFormat("en-IN",{day:"2-digit",month:"short",year:"numeric",timeZone:"Asia/Kolkata"}).format(new Date());
}
async function loadSnapshot(){
  const response=await fetch("snapshot.json",{cache:"no-store"});
  if (!response.ok) throw new Error(`snapshot.json returned HTTP ${response.status}`);
  const payload=await response.json();
  if (!isObject(payload)||!Array.isArray(payload.locations)) throw new Error("snapshot.json does not match the dashboard contract");
  return payload;
}
async function init(){
  try{
    state.snapshot=await loadSnapshot();
    state.selectedLocation=locations()[0]?.name||null;
    const mapToggle=document.getElementById("map-toggle");
    if (mapToggle){
      mapToggle.addEventListener("pointerdown",event=>{
        event.preventDefault();
        toggleMapVisibility();
      });
      mapToggle.addEventListener("keydown",event=>{
        if (event.key!=="Enter"&&event.key!==" ") return;
        event.preventDefault();
        toggleMapVisibility();
      });
    }
    document.querySelectorAll(".nav-item").forEach(button=>button.addEventListener("click",()=>activateView(button.dataset.view)));
    document.getElementById("refresh-button")?.addEventListener("click",async event=>{const button=event.currentTarget;button.disabled=true;button.textContent="Refreshing…";try{state.snapshot=await loadSnapshot();renderAll();}catch(error){const status=document.getElementById("snapshot-status");status.className="snapshot-status error";status.textContent=`Refresh failed: ${error.message}`;}finally{button.disabled=false;button.textContent="Refresh snapshot";}});
    document.getElementById("map-search")?.addEventListener("input",event=>{state.search=event.target.value.trim();renderMap();});
    document.getElementById("sidebar-toggle")?.addEventListener("click",()=>document.querySelector(".sidebar")?.classList.toggle("collapsed"));
    renderAll();
  }catch(error){
    const host=document.getElementById("fatal-error");
    host.hidden=false;
    host.textContent=`Dhundh could not load the dashboard snapshot. ${error.message}`;
    renderSnapshotStatus();
  }
}
init();
