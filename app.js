let charts={};let DATA=null;
const $=id=>document.getElementById(id);
const num=(v,d=0)=>v===null||v===undefined||v===""?"—":Number(v).toFixed(d);
const dateLabel=s=>s?new Date(s).toLocaleDateString("pt-BR",{day:"2-digit",month:"2-digit"}):"—";
const pace=v=>v&&v>0?`${Math.floor(v)}:${String(Math.round((v%1)*60)).padStart(2,"0")}`:"—";
function chartOpts(reverse=false){return{responsive:true,maintainAspectRatio:false,interaction:{mode:"index",intersect:false},plugins:{legend:{labels:{color:"#9aabba",boxWidth:10}}},scales:{x:{ticks:{color:"#8295a7"},grid:{color:"#243342"}},y:{reverse,ticks:{color:"#8295a7"},grid:{color:"#243342"}}}}}
function makeChart(id,type,labels,datasets,options={}){if(charts[id])charts[id].destroy();charts[id]=new Chart($(id),{type,data:{labels,datasets},options:{...chartOpts(options.reverse),...options}})}
function filteredActivities(){
 const term=($("activitySearch")?.value||"").toLowerCase(),period=$("activityPeriod")?.value||"all",cut=period==="all"?null:Date.now()-Number(period)*86400000;
 return (DATA?.activities||[]).filter(a=>(!term||(a.name||"").toLowerCase().includes(term))&&(!cut||new Date(a.date).getTime()>=cut));
}
function rows(target,acts,extended=false){
 const el=$(target);el.innerHTML="";
 if(!acts.length){el.innerHTML=`<tr><td colspan="${extended?6:4}">Nenhuma corrida encontrada no período.</td></tr>`;return}
 acts.forEach(a=>{const tr=document.createElement("tr");const vals=[dateLabel(a.date),a.name||"Corrida",num(a.distance_km,2)+" km",pace(a.pace_min_km)];if(extended)vals.push(a.avg_hr?Math.round(a.avg_hr)+" bpm":"—",num(a.icu_training_load));vals.forEach(v=>{const td=document.createElement("td");td.textContent=v;tr.appendChild(td)});el.appendChild(tr)});
}
function render(data){
 DATA=data;const s=data.summary||{},acts=data.activities||[],well=data.wellness||[];
 $("ctl").textContent=num(s.ctl);$("atl").textContent=num(s.atl);$("tsb").textContent=num(s.tsb);$("weekly").textContent=num(s.weekly_km,1)+" km";
 $("updated").textContent="Atualizado: "+(data.updated_at||"—");
 $("connection").textContent="API conectada · "+acts.length+" corridas";
 rows("recentRows",acts.slice(0,8));rows("allRows",filteredActivities(),true);$("activityCount").textContent=acts.length+" ATIVIDADES";
 const valid=acts.filter(a=>a.pace_min_km&&a.pace_min_km>0),withHr=acts.filter(a=>a.avg_hr&&a.avg_hr>0);
 const thirty=Date.now()-30*86400000,acts30=acts.filter(a=>new Date(a.date).getTime()>=thirty);
 const p30=acts30.filter(a=>a.pace_min_km>0),dist=p30.reduce((n,a)=>n+a.distance_km,0),secs=p30.reduce((n,a)=>n+a.pace_min_km*a.distance_km,0);
 $("pace30").textContent=dist?pace(secs/dist):"—";
 const hr30=acts30.filter(a=>a.avg_hr>0);$("hr30").textContent=hr30.length?Math.round(hr30.reduce((n,a)=>n+a.avg_hr,0)/hr30.length)+" bpm":"—";
 $("longest").textContent=num(Math.max(0,...acts.map(a=>a.distance_km||0)),1)+" km";$("runCount").textContent=acts.length;
 const labs=well.map(w=>dateLabel(w.date));
 makeChart("loadChart","line",labs,[{label:"CTL",data:well.map(w=>w.ctl),borderColor:"#a3e635",tension:.25,spanGaps:true},{label:"ATL",data:well.map(w=>w.atl),borderColor:"#60a5fa",tension:.25,spanGaps:true},{label:"TSB",data:well.map(w=>w.tsb),borderColor:"#f59e0b",tension:.25,spanGaps:true}]);
 const weeks=new Map();acts.forEach(a=>{if(!a.date)return;const d=new Date(a.date);d.setDate(d.getDate()-((d.getDay()+6)%7));const k=d.toISOString().slice(0,10);weeks.set(k,(weeks.get(k)||0)+a.distance_km)});const weekArr=[...weeks.entries()].sort((a,b)=>a[0].localeCompare(b[0])).slice(-10);
 makeChart("volumeChart","bar",weekArr.map(x=>dateLabel(x[0])),[{label:"km",data:weekArr.map(x=>+x[1].toFixed(1)),backgroundColor:"#a3e635",borderRadius:5}],{plugins:{legend:{display:false}}});
 const ordered=valid.slice().reverse().slice(-50),hrOrdered=withHr.slice().reverse().slice(-50);
 makeChart("paceChart","line",ordered.map(a=>dateLabel(a.date)),[{label:"Pace min/km",data:ordered.map(a=>a.pace_min_km),borderColor:"#a3e635",pointRadius:3,tension:.2}],{reverse:true});
 makeChart("hrChart","line",hrOrdered.map(a=>dateLabel(a.date)),[{label:"FC média bpm",data:hrOrdered.map(a=>a.avg_hr),borderColor:"#60a5fa",pointRadius:3,tension:.2}]);
 const both=acts.filter(a=>a.pace_min_km&&a.avg_hr);makeChart("paceHrChart","scatter",[],[{label:"Uma bolha por corrida (x pace, y FC)",data:both.map(a=>({x:a.pace_min_km,y:a.avg_hr})),backgroundColor:"#a3e635"}],{scales:{x:{title:{display:true,text:"Pace (min/km)",color:"#8295a7"},ticks:{color:"#8295a7"},grid:{color:"#243342"}},y:{title:{display:true,text:"FC média (bpm)",color:"#8295a7"},ticks:{color:"#8295a7"},grid:{color:"#243342"}}}});
 makeChart("intelChart","line",labs,[{label:"CTL",data:well.map(w=>w.ctl),borderColor:"#a3e635",spanGaps:true},{label:"ATL",data:well.map(w=>w.atl),borderColor:"#60a5fa",spanGaps:true},{label:"TSB",data:well.map(w=>w.tsb),borderColor:"#f59e0b",spanGaps:true}]);
 const insights=[`TSB mais recente: ${num(s.tsb)}. O TSB é apresentado como CTL − ATL quando não vem explicitamente da API.`,`Volume nos últimos 7 dias: ${num(s.weekly_km,1)} km.`,`Foram carregadas ${acts.length} corridas. A evolução de pace e FC considera apenas atividades com cada métrica disponível.`,`Comparações de pace devem considerar distância, altimetria, tipo de sessão, clima e esforço; os gráficos não isolam essas variáveis.`];
 $("insights").innerHTML="";insights.forEach(t=>{const p=document.createElement("p");p.textContent=t;$("insights").appendChild(p)});
}
const pages={overview:["Overview","Seu treinamento, em uma única visão."],activities:["Activities","Histórico completo de corridas sincronizadas."],performance:["Performance","Comparativo de pace e evolução da frequência cardíaca."],intelligence:["Training Intelligence","Carga, fitness, fadiga e equilíbrio de treinamento."]};
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>{document.querySelectorAll(".nav").forEach(x=>x.classList.toggle("active",x===b));document.querySelectorAll(".page").forEach(x=>x.classList.toggle("active",x.id===b.dataset.page));$("pageTitle").textContent=pages[b.dataset.page][0];$("pageSubtitle").textContent=pages[b.dataset.page][1]}));
$("activitySearch").addEventListener("input",()=>rows("allRows",filteredActivities(),true));$("activityPeriod").addEventListener("change",()=>rows("allRows",filteredActivities(),true));
async function load(){try{const status=await fetch("/api/status");if(!status.ok)throw new Error("Falha ao verificar status");const st=await status.json();const r=await fetch("/api/dashboard");const d=await r.json();if(!r.ok)throw new Error(d.detail||"Falha ao carregar dashboard");render(d);$("notice").textContent=`Intervals.icu conectado · sincronização automática a cada ${st.refresh_minutes} min · ${st.activity_count} atividades brutas consultadas.`}catch(e){$("notice").textContent=e.message}}
$("refresh").addEventListener("click",async()=>{const b=$("refresh");b.disabled=true;b.textContent="Sincronizando…";try{const r=await fetch("/api/refresh",{method:"POST"}),d=await r.json();if(!r.ok)throw new Error(d.detail);await load()}catch(e){$("notice").textContent=e.message}finally{b.disabled=false;b.textContent="↻ Atualizar"}});
load();
