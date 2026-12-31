function reportTable(headers,rows){
  const table=element("table","report-table");
  const head=table.createTHead().insertRow();
  headers.forEach(name=>head.append(element("th",null,name)));
  const body=table.createTBody();
  rows.forEach(values=>{
    const row=body.insertRow();
    values.forEach(value=>row.append(element("td",null,value??"—")));
  });
  return table;
}
function renderReports(){
  const station=selected();
  const cards=document.getElementById("horizon-cards");
  clear(cards);
  for(const h of HORIZONS){
    const p=probabilityFor(station,h);
    const button=element("button","horizon-report");
    button.setAttribute("aria-pressed",String(h===state.selectedHorizon));
    button.append(element("span",null,h+" hours"),element("strong",null,p.value===null?"—":Math.round(p.value*100)+"%"),element("small",null,p.value===null?"Awaiting forecast":p.stale?"Stale forecast":"Issued forecast"));
    button.onclick=()=>{state.selectedHorizon=h;renderAll();};
    cards.append(button);
  }
  const host=document.getElementById("verification-detail");
  clear(host);
  const live=Array.isArray(station?.live)?station.live.filter(r=>Number(r.horizon)===state.selectedHorizon):[];
  host.append(element("h3",null,"Issued forecasts"),element("p",null,"Matched to the airport METAR for the target hour. Unknown observations are excluded from scoring."));
  if(live.length){
    const rows=live.slice().reverse().map(r=>[formatUTC(r.issue_time),formatUTC(r.target_time),valueWithUnit(asNumber(r.probability)===null?null:r.probability*100,"%"),r.outcome||"Awaiting verification"]);
    host.append(reportTable(["Issued","Valid","Probability","Outcome"],rows));
    const months=new Map();
    live.forEach(r=>{if(r.outcome){const key=r.target_time.slice(0,7);const counts=months.get(key)||{};counts[r.outcome]=(counts[r.outcome]||0)+1;months.set(key,counts);}});
    if(months.size)host.append(element("h3",null,"Verified outcomes by target month"),reportTable(["Month (UTC)","Hits","Misses","False alarms","Correct negatives"],Array.from(months).sort().map(([m,c])=>[m,c.Hit||0,c.Miss||0,c["False alarm"]||0,c["Correct negative"]||0])));
  }else host.append(element("div","empty-state","No forecasts issued for this horizon."));
  renderArchive();
}
function renderArchive(){
  const host=document.getElementById("archive-chart");
  clear(host);
  const rows=state.archive?.[selected()?.name]||[];
  const preview=document.getElementById("winter-preview");
  clear(preview);
  preview.append(element("h3",null,"Observed winter fog"),element("p",null,"Fog hours as a share of classified METAR hours"));
  host.append(element("h3",null,"Winter visibility record"));
  if(!rows.length){host.append(element("p",null,"Monthly observations unavailable."));return;}
  const seasons=Object.groupBy(rows,r=>Number(r.month.slice(0,4))-(Number(r.month.slice(5))<11?1:0));
  const strip=element("div","winter-strip");
  for(const [year,months] of Object.entries(seasons)){
    const known=months.reduce((a,m)=>a+m.known,0),fog=months.reduce((a,m)=>a+m.fog,0);
    const bar=element("button","winter-column");
    const percent=known?100*fog/known:null;
    bar.title=year+" winter: "+valueWithUnit(percent,"%");
    bar.setAttribute("aria-label",bar.title);
    const fill=element("i");fill.style.height=(percent??0)+"%";
    bar.append(fill,element("small",null,year.slice(-2)));
    bar.onclick=()=>{state.winter=year;renderArchive();location.hash="historical";};
    strip.append(bar);
  }
  preview.append(strip);
  const select=document.createElement("select");
  select.setAttribute("aria-label","Historical winter");
  Object.keys(seasons).reverse().forEach(year=>select.add(new Option(year+"–"+(Number(year)+1),year)));
  if(seasons[state.winter])select.value=state.winter;
  select.onchange=()=>{state.winter=select.value;renderArchive();};
  host.append(select,element("p",null,"Fog share of hours with known visibility. Each bar uses the same 0–100% scale."));
  for(const [year,months] of Object.entries(seasons)){
    const known=months.reduce((a,r)=>a+r.known,0), fog=months.reduce((a,r)=>a+r.fog,0);
    const percentage=known?fog*100/known:null;
    const row=element("button","season-bar");
    row.title=fog+" fog hours / "+known+" classified hours";
    row.onclick=()=>{state.winter=year;renderArchive();};
    const track=element("span","season-track"), fill=element("i");
    fill.style.width=(percentage??0)+"%";track.append(fill);
    row.append(element("span",null,year+"–"+String(Number(year)+1).slice(-2)),track,element("span",null,valueWithUnit(percentage,"%")));
    host.append(row);
  }
  host.append(element("h3",null,"Monthly observations · "+select.selectedOptions[0].text),reportTable(["UTC month","Fog hours","Known hours","Median visibility (m)","Events","Mean span (h)"],seasons[select.value].map(r=>[r.month,r.fog,r.known,valueWithUnit(r.median_m),r.events,r.events?valueWithUnit(r.event_span_hours/r.events):"—"])),element("p",null,"Visibility uses hourly minima. Event spans include gaps within grouped episodes and are assigned to the month of onset."));
}
function renderEvaluation(host,report){
  clear(host);
  const card=element("article","panel report-panel");
  host.append(card);
  card.append(element("h3",null,state.selectedHorizon+"-hour held-out evaluation"));
  if(!report?.model){card.append(element("p",null,"Evaluation unavailable. Precision, recall, false-alarm ratio, PR-AUC, Brier score and calibration will appear after independent winter testing."));return;}
  const methods={LightGBM:report.model,...report.baselines};
  card.append(reportTable(["Method","Precision","Recall","False-alarm ratio","PR-AUC","Brier"],Object.entries(methods).filter(([,v])=>v).map(([k,v])=>[k,...["precision","recall","false_alarm_rate","pr_auc","brier_score"].map(key=>asNumber(v[key])?.toFixed(3))])));
  if(Array.isArray(report.model.reliability))card.append(element("h3",null,"Reliability"),reportTable(["Probability bin","Forecast mean","Observed rate"],report.model.reliability.map(r=>[r.interval?.join("–"),r.mean_probability?.toFixed(3),r.observed_rate?.toFixed(3)])));
}
