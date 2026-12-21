let loadChart, volumeChart;
const fmt = (v, digits=0) => v === null || v === undefined || v === "" ? "—" : Number(v).toFixed(digits);
const dateLabel = s => s ? new Date(s).toLocaleDateString("pt-BR",{day:"2-digit",month:"2-digit"}) : "—";
function chartDefaults(){return {responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:"#9aabba",boxWidth:10,font:{size:10}}}},scales:{x:{ticks:{color:"#8295a7"},grid:{color:"#243342"}},y:{ticks:{color:"#8295a7"},grid:{color:"#243342"}}}}}
function weeklyBuckets(activities){
  const map = new Map();
  activities.forEach(a=>{if(!a.date)return;const d=new Date(a.date);const day=(d.getDay()+6)%7;d.setDate(d.getDate()-day);const key=d.toISOString().slice(0,10);map.set(key,(map.get(key)||0)+(a.distance_km||0));});
  return [...map.entries()].sort((a,b)=>a[0].localeCompare(b[0])).slice(-10);
}
function render(data){
  const s=data.summary||{};
  document.getElementById("ctl").textContent=fmt(s.ctl);
  document.getElementById("atl").textContent=fmt(s.atl);
  document.getElementById("form").textContent=fmt(s.form);
  document.getElementById("weekly").textContent=fmt(s.weekly_km,1)+" km";
  document.getElementById("updated").textContent="Atualizado: "+(data.updated_at||"—");
  const tbody=document.getElementById("activities");
  tbody.innerHTML="";
  (data.activities||[]).slice(0,10).forEach(a=>{
    const tr=document.createElement("tr");
    [dateLabel(a.date),a.name||"Corrida",fmt(a.distance_km,2)+" km",fmt(a.icu_training_load)].forEach(v=>{const td=document.createElement("td");td.textContent=v;tr.appendChild(td)});
    tbody.appendChild(tr);
  });
  if(!tbody.children.length)tbody.innerHTML='<tr><td colspan="4">Nenhuma corrida encontrada no período.</td></tr>';
  const wellness=data.wellness||[];
  const ctx=document.getElementById("loadChart");
  if(loadChart)loadChart.destroy();
  loadChart=new Chart(ctx,{type:"line",data:{labels:wellness.map(x=>dateLabel(x.date)),datasets:[
    {label:"CTL",data:wellness.map(x=>x.ctl),borderColor:"#a3e635",backgroundColor:"#a3e635",tension:.3,spanGaps:true},
    {label:"ATL",data:wellness.map(x=>x.atl),borderColor:"#60a5fa",backgroundColor:"#60a5fa",tension:.3,spanGaps:true},
    {label:"Form",data:wellness.map(x=>x.form),borderColor:"#f59e0b",backgroundColor:"#f59e0b",tension:.3,spanGaps:true}
  ]},options:chartDefaults()});
  const weeks=weeklyBuckets(data.activities||[]);
  if(volumeChart)volumeChart.destroy();
  volumeChart=new Chart(document.getElementById("volumeChart"),{type:"bar",data:{labels:weeks.map(x=>dateLabel(x[0])),datasets:[{label:"km",data:weeks.map(x=>Number(x[1].toFixed(1))),backgroundColor:"#a3e635",borderRadius:5}]},options:{...chartDefaults(),plugins:{legend:{display:false}}}});
}
async function load(){
  const notice=document.getElementById("notice");
  try{
    const status=await fetch("/api/status").then(r=>r.json());
    document.getElementById("connection").textContent=status.connected?"API configurada":"API não configurada";
    const r=await fetch("/api/dashboard");
    const data=await r.json();
    if(!r.ok)throw new Error(data.detail||"Erro ao carregar dados");
    render(data);notice.textContent="Conectado ao Intervals.icu. Atualização automática a cada "+status.refresh_minutes+" minutos.";
  }catch(e){notice.textContent=e.message;document.getElementById("connection").textContent="Aguardando configuração";}
}
document.getElementById("refresh").addEventListener("click",async()=>{
  const b=document.getElementById("refresh");b.disabled=true;b.textContent="Sincronizando…";
  try{const r=await fetch("/api/refresh",{method:"POST"});const d=await r.json();if(!r.ok)throw new Error(d.detail);await load();}
  catch(e){document.getElementById("notice").textContent=e.message;}
  finally{b.disabled=false;b.textContent="↻ Atualizar";}
});
load();
