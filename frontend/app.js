async function loadSnapshot(){
  const response= await fetch("snapshot.json");
  if (! response.ok){
    throw new Error("snapshot.json not available");
  }
  return response.json();
}


function toIST(key){
  if (! key){
    return "n/a";
  }
  const date= new Date(key.replace("Z", "+00:00"));
  if (isNaN(date.getTime())){
    return key;
  }
  return date.toLocaleString("en-IN", { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short" });
}


function probColor(p){
  if (p=== null || p=== undefined || p=== false){
    return "#555";
  }
  if (p>= 0.8){
    return "#ef5350";
  }
  if (p>= 0.6){
    return "#ff9800";
  }
  if (p>= 0.4){
    return "#ffdd57";
  }
  return "#4caf50";
}


function renderLocationButtons(locations){
  const list= document.getElementById("location-list");
  list.innerHTML= "";
  for (const location of locations){
    const button= document.createElement("button");
    button.textContent= location.name;
    button.classList.add("ghost");
    button.addEventListener("click", () => selectLocation(location.name));
    list.appendChild(button);
  }
}


function renderHorizonButtons(horizons){
  const list= document.getElementById("horizon-list");
  list.innerHTML= "";
  for (const horizon of horizons){
    const button= document.createElement("button");
    button.textContent= `${horizon}h`;
    button.classList.add("ghost");
    button.addEventListener("click", () => selectHorizon(horizon));
    list.appendChild(button);
  }
}


function renderLayerCheckboxes(){
  const list= document.getElementById("layer-list");
  list.innerHTML= "";
  for (const layer of ["ML fog probability", "Current weather", "Precipitation radar"]){
    const label= document.createElement("label");
    const checkbox= document.createElement("input");
    checkbox.type= "checkbox";
    checkbox.checked= true;
    label.appendChild(checkbox);
    label.appendChild(document.createTextNode(layer));
    list.appendChild(label);
  }
}


let snapshot= null;
let selectedLocation= null;
let selectedHorizon= null;
let selectedLayers= {"ML fog probability": true, "Current weather": true, "Precipitation radar": false};


function selectLocation(name){
  selectedLocation= name;
  render();
}


function selectHorizon(horizon){
  selectedHorizon= horizon;
  render();
}


async function init(){
  snapshot= await loadSnapshot();
  renderLocationButtons(snapshot.locations);
  renderHorizonButtons(snapshot.forecasts_horizons || (snapshot.locations[0] ? Object.keys(snapshot.locations[0].fog_probabilities || {}).filter(k => k.endsWith("h")) : []));
  renderLayerCheckboxes();
  render();
}


function render(){
  const map= document.getElementById("map");
  const alertsPanel= document.getElementById("alerts");
  const timelinePanel= document.getElementById("timeline");
  map.innerHTML= "";
  if (! selectedLocation && snapshot && snapshot.locations && snapshot.locations.length){
    selectedLocation= snapshot.locations[0].name;
  }
  if (! selectedLocation && ! snapshot){
    return;
  }
  if (! selectedLocation){
    return;
  }
  const location= snapshot.locations.find(item => item.name== selectedLocation);
  if (! location){
    return;
  }
  // map markers
  L.map("map").setView([location.latitude || 0, location.longitude || 0], 6);
  if (location.current_weather && location.current_weather.available){
    L.circleMarker([location.latitude, location.longitude], {
      radius: 8,
      color: "#ffdd57",
      fillColor: "#ffdd57",
      fillOpacity: 0.8,
      weight: 1,
    }).bindPopup("Current weather");
  }
  const probabilities= location.fog_probabilities || {};
  for (const [horizon, probability] of Object.entries(probabilities)){
    if (probability === null || probability === undefined || probability === false){
      continue;
    }
    L.circleMarker([location.latitude, location.longitude], {
      radius: 10,
      color: probColor(probability),
      fillColor: probColor(probability),
      fillOpacity: 0.7,
      weight: 1,
    }).bindPopup(`ML fog probability ${horizon}: ${probability}`);
  }
  // current weather card
  const weatherCard= document.createElement("div");
  weatherCard.className= "card";
  weatherCard.innerHTML= "<h3>Current weather</h3>";
  if (location.current_weather.available){
    weatherCard.innerHTML+= `<div class="row"><span class="k">Temperature</span><span class="v">${location.current_weather.temperature}</span></div>`;
    weatherCard.innerHTML+= `<div class="row"><span class="k">Dew point</span><span class="v">${location.current_weather.dew_point}</span></div>`;
    weatherCard.innerHTML+= `<div class="row"><span class="k">Wind speed</span><span class="v">${location.current_weather.wind_speed}</span></div>`;
    weatherCard.innerHTML+= `<div class="row"><span class="k">Cloud cover</span><span class="v">${location.current_weather.cloud_cover}</span></div>`;
    weatherCard.innerHTML+= `<div class="row"><span class="k">Observed at</span><span class="v">${toIST(location.current_weather.observed_at)}</span></div>`;
  } else {
    weatherCard.innerHTML+= "<div class='none'>Data unavailable (no current weather in snapshot).</div>";
  }
  if (location.current_weather && location.current_weather.stale){
    weatherCard.innerHTML+= `<div class='stale'>Data stale.</div>`;
  }
  const alertHost= document.getElementById("alerts");
  alertHost.innerHTML= "<h3>Alerts / Activity</h3>";
  alertHost.innerHTML+= weatherCard.outerHTML;
  if (location.alerts && location.alerts.length){
    for (const alert of location.alerts){
      const div= document.createElement("div");
      div.className= "card";
      div.innerHTML= `Season: ${alert.season}<br>Fog hours: ${alert.fog_hours}<br>Coverage: ${alert.coverage_pct}%`;
      alertHost.appendChild(div);
    }
  }
  if (! location.models || ! location.models.available){
    const div= document.createElement("div");
    div.className= "card muted";
    div.innerHTML= "ML model: unavailable (no trained model artifacts).";
    alertHost.appendChild(div);
  }
  // timeline
  timelinePanel.innerHTML= "<h3>Hourly forecast timeline</h3>";
  if (location.forecast_hours && location.forecast_hours.length){
    const table= document.createElement("table");
    table.className= "timeline-table";
    table.innerHTML= "<tr><th>Time (IST)</th><th>Probability</th></tr>";
    for (const hour of location.forecast_hours){
      table.innerHTML+= `<tr><td>${toIST(hour)}</td><td>${hour}</td></tr>`;
    }
    timelinePanel.appendChild(table);
  } else {
    timelinePanel.innerHTML+= "<div class='none'>No forecast timeline data in snapshot.</div>";
  }
}


init();
