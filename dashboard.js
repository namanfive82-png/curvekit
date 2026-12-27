(() => {
  "use strict";
  const ids = ["csvFile","resetDemo","downloadDemo","status","marketSelect","curveTypeSelect","curveNameSelect","shortTenor","longTenor","spreadLabel","currentSpread","spreadDate","spreadChange","changeDetail","curveStatus","curveStatusDetail","latestDate","observationCount","shortYieldHeader","longYieldHeader","metricsBody","historyCount","yieldChart","spreadChart","yieldCaption","spreadCaption"];
  const ui = Object.fromEntries(ids.map(id => [id, document.getElementById(id)]));
  const curveTypes = ["government","ois","swap"];
  const dates = ["2026-12-21","2026-12-22","2026-12-23","2026-12-24"];
  const tenors = [0.25,2,5,10,30];
  const curves = [
    ["UK","government","UK Gilts",[4.18,4.03,4.10,4.36,4.86]],
    ["UK","ois","SONIA OIS",[4.12,3.98,4.05,4.29,4.73]],
    ["US","government","US Treasuries",[3.86,3.96,4.08,4.29,4.77]],
    ["US","ois","SOFR OIS",[3.79,3.91,4.00,4.17,4.59]],
    ["EUROPE","government","German Bunds",[2.08,2.24,2.51,2.87,3.28]],
    ["EUROPE","ois","€STR OIS",[2.04,2.18,2.43,2.73,3.12]],
    ["EUROPE","swap","EURIBOR Swap",[2.15,2.31,2.56,2.90,3.34]]
  ];
  const shifts = [[-.018,-.010,0,.012,.026],[-.010,-.006,.002,.010,.018],[0,0,.006,.014,.020],[.010,.006,0,-.008,-.014]];
  let observations = [];
  let dataLabel = "Illustrative demo data (synthetic)";
  const number = (v, d=1) => Number(v).toFixed(d);
  const sign = v => (v > 0 ? "+" : "") + number(v,1);
  const tenorLabel = v => v === .25 ? "3M" : v === .5 ? "6M" : v === 1 ? "1Y" : number(v,2).replace(/\.00$/,"") + "Y";

  function demoRows() {
    const rows = [];
    dates.forEach((date, i) => curves.forEach(curve => tenors.forEach((tenor, j) => rows.push({
      date, maturity_years: tenor, yield_pct: Number((curve[3][j] + shifts[i][j]).toFixed(3)),
      market: curve[0], curve_type: curve[1], curve_name: curve[2]
    }))));
    return rows;
  }

  function parseCsv(text) {
    const records = [];
    let row = [], field = "", quoted = false;
    for (let i=0; i<text.length; i++) {
      const ch = text[i];
      if (quoted) {
        if (ch === '"' && text[i+1] === '"') { field += '"'; i++; }
        else if (ch === '"') quoted = false;
        else field += ch;
      } else if (ch === '"') quoted = true;
      else if (ch === ",") { row.push(field); field = ""; }
      else if (ch === "\n") { row.push(field.replace(/\r$/,"")); if (row.some(v=>v.trim())) records.push(row); row=[]; field=""; }
      else field += ch;
    }
    if (quoted) throw new Error("CSV contains an unclosed quoted field.");
    row.push(field.replace(/\r$/,"")); if (row.some(v=>v.trim())) records.push(row);
    if (records.length < 2) throw new Error("CSV must contain a header and at least one observation.");
    const headers = records[0].map((v,i)=>(i===0?v.replace(/^\uFEFF/,""):v).trim().toLowerCase());
    const required = ["date","maturity_years","yield_pct"];
    const missing = required.filter(h=>!headers.includes(h));
    if (missing.length) throw new Error("CSV is missing required column(s): " + missing.join(", "));
    const seen = new Set();
    return records.slice(1).map((values,i) => {
      const obj = {};
      headers.forEach((h,j)=>obj[h]=(values[j] ?? "").trim());
      const line = i+2, d = obj.date;
      if (!/^\d{4}-\d{2}-\d{2}$/.test(d) || Number.isNaN(Date.parse(d)) || new Date(d+"T00:00:00Z").toISOString().slice(0,10)!==d)
        throw new Error("Invalid ISO date on CSV line " + line + ".");
      if (obj.maturity_years === "" || obj.yield_pct === "") throw new Error("Maturity and yield fields cannot be blank on CSV line " + line + ".");
      const maturity = Number(obj.maturity_years), yieldPct = Number(obj.yield_pct);
      if (!Number.isFinite(maturity) || maturity<=0) throw new Error("Maturity must be a finite positive number on CSV line " + line + ".");
      if (!Number.isFinite(yieldPct)) throw new Error("Yield must be finite on CSV line " + line + ".");
      const market = (obj.market || "UNSPECIFIED").toUpperCase();
      const curve_type = (obj.curve_type || "government").toLowerCase();
      if (!curveTypes.includes(curve_type)) throw new Error("Unsupported curve_type on CSV line " + line + ". Use government, ois, or swap.");
      const curve_name = obj.curve_name || "Unnamed curve";
      const key = [market,curve_type,curve_name,d,maturity].join("|");
      if (seen.has(key)) throw new Error("Duplicate maturity " + maturity + " for " + market + "/" + curve_type + "/" + curve_name + " on " + d + ".");
      seen.add(key);
      return {date:d,maturity_years:maturity,yield_pct:yieldPct,market,curve_type,curve_name};
    });
  }

  function status(message, error=false) {
    ui.status.textContent = message;
    ui.status.classList.toggle("error", error);
  }
  function setOptions(select, values, preferred) {
    const old = preferred || select.value;
    select.replaceChildren();
    values.forEach(v => { const op=document.createElement("option"); op.value=v; op.textContent=v; select.appendChild(op); });
    if (values.includes(old)) select.value=old;
    else if (values.length) select.value=values[0];
  }
  function refreshOptions(preferredMarket, preferredType, preferredName) {
    const markets = [...new Set(observations.map(r=>r.market))].sort();
    setOptions(ui.marketSelect, markets, preferredMarket || (markets.includes("UK")?"UK":undefined));
    const inMarket = observations.filter(r=>r.market===ui.marketSelect.value);
    const types = curveTypes.filter(t=>inMarket.some(r=>r.curve_type===t));
    setOptions(ui.curveTypeSelect, types, preferredType || (types.includes("government")?"government":undefined));
    const names = [...new Set(inMarket.filter(r=>r.curve_type===ui.curveTypeSelect.value).map(r=>r.curve_name))].sort();
    setOptions(ui.curveNameSelect, names, preferredName);
  }
  function activeRows() {
    return observations.filter(r=>r.market===ui.marketSelect.value && r.curve_type===ui.curveTypeSelect.value && r.curve_name===ui.curveNameSelect.value);
  }
  function spreadMetrics(rows, shortTenor, longTenor) {
    const byDate = new Map();
    rows.forEach(r=>{ if (!byDate.has(r.date)) byDate.set(r.date,new Map()); byDate.get(r.date).set(r.maturity_years,r.yield_pct); });
    let previous=null;
    return [...byDate.keys()].sort().flatMap(date=>{
      const map=byDate.get(date);
      if (!map.has(shortTenor) || !map.has(longTenor)) return [];
      const shortYield=map.get(shortTenor), longYield=map.get(longTenor);
      const spread=(longYield-shortYield)*100;
      const metric={date,shortYield,longYield,spread,change:previous===null?null:spread-previous,inverted:spread<0};
      previous=spread; return [metric];
    });
  }
  function drawChart(canvas, points, yTitle, formatter, xTitle) {
    const rect=canvas.getBoundingClientRect(), width=Math.max(320,rect.width||600), height=265, ratio=window.devicePixelRatio||1;
    canvas.width=Math.round(width*ratio); canvas.height=Math.round(height*ratio); canvas.style.height=height+"px";
    const ctx=canvas.getContext("2d"); ctx.setTransform(ratio,0,0,ratio,0,0); ctx.clearRect(0,0,width,height);
    const left=58,right=14,top=15,bottom=43,pw=width-left-right,ph=height-top-bottom;
    ctx.font="10px system-ui"; ctx.fillStyle="#758393"; ctx.strokeStyle="#e9edf1"; ctx.lineWidth=1;
    if (!points.length) { ctx.textAlign="center"; ctx.fillText("No matching observations",width/2,height/2); return; }
    const vals=points.map(p=>p.value); let min=Math.min(...vals),max=Math.max(...vals);
    if (min===max) { min-=1; max+=1; } const pad=(max-min)*.13; min-=pad; max+=pad;
    const x=i=>points.length===1?left+pw/2:left+i/(points.length-1)*pw;
    const y=v=>top+(max-v)/(max-min)*ph;
    for(let t=0;t<=4;t++){const v=min+(max-min)*t/4,py=y(v);ctx.beginPath();ctx.moveTo(left,py);ctx.lineTo(width-right,py);ctx.stroke();ctx.textAlign="right";ctx.textBaseline="middle";ctx.fillText(formatter(v),left-8,py);}
    ctx.strokeStyle="#2b6da9";ctx.lineWidth=2.4;ctx.lineJoin="round";ctx.lineCap="round";ctx.beginPath();
    points.forEach((p,i)=>{if(i===0)ctx.moveTo(x(i),y(p.value));else ctx.lineTo(x(i),y(p.value));});ctx.stroke();
    ctx.fillStyle="#fff";ctx.strokeStyle="#2b6da9";points.forEach((p,i)=>{ctx.beginPath();ctx.arc(x(i),y(p.value),3.4,0,Math.PI*2);ctx.fill();ctx.stroke();});
    ctx.fillStyle="#758393";ctx.textAlign="center";ctx.textBaseline="top";
    const step=Math.max(1,Math.ceil(points.length/7));points.forEach((p,i)=>{if(i%step===0||i===points.length-1)ctx.fillText(p.label,x(i),height-bottom+9);});
    ctx.save();ctx.translate(13,top+ph/2);ctx.rotate(-Math.PI/2);ctx.fillText(yTitle,0,0);ctx.restore();
    ctx.textAlign="center";ctx.textBaseline="bottom";ctx.fillText(xTitle,left+pw/2,height-1);
  }
  function renderTable(metrics, short, long) {
    ui.metricsBody.replaceChildren();
    ui.shortYieldHeader.textContent=tenorLabel(short)+" yield";
    ui.longYieldHeader.textContent=tenorLabel(long)+" yield";
    if(!metrics.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.className="empty-row";td.textContent="No observations contain both selected tenors.";tr.appendChild(td);ui.metricsBody.appendChild(tr);return;}
    [...metrics].reverse().forEach(m=>{
      const tr=document.createElement("tr");
      [m.date,number(m.shortYield,3)+"%",number(m.longYield,3)+"%",sign(m.spread)+" bp",m.change===null?"—":sign(m.change)+" bp"].forEach(v=>{const td=document.createElement("td");td.textContent=v;tr.appendChild(td);});
      const td=document.createElement("td"),pill=document.createElement("span"),flat=Math.abs(m.spread)<1e-9;
      pill.className="status-pill"+(m.inverted?" inverted":flat?" flat":"");pill.textContent=m.inverted?"Inverted":flat?"Flat":"Normal";td.appendChild(pill);tr.appendChild(td);ui.metricsBody.appendChild(tr);
    });
  }
  function clearMetrics(message) {
    [ui.currentSpread,ui.spreadChange,ui.curveStatus,ui.latestDate].forEach(n=>{n.textContent="—";n.classList.remove("positive","negative");});
    ui.spreadDate.textContent=message;ui.observationCount.textContent="No curve points";ui.historyCount.textContent="0 observations";
    ui.yieldCaption.textContent=message;ui.spreadCaption.textContent=message;
    renderTable([],Number(ui.shortTenor.value),Number(ui.longTenor.value));
    drawChart(ui.yieldChart,[],"Yield (%)",v=>number(v,2),"Maturity");
    drawChart(ui.spreadChart,[],"Spread (bp)",v=>number(v,1),"Date");
  }
  function update() {
    const short=Number(ui.shortTenor.value),long=Number(ui.longTenor.value);
    if(!Number.isFinite(short)||!Number.isFinite(long)||short<=0||long<=short){clearMetrics("Choose valid tenors.");status("Short tenor must be positive and less than the long tenor.",true);return;}
    const rows=activeRows(); if(!rows.length){clearMetrics("No rows for this selection.");status("No observations match this market and curve selection.",true);return;}
    const metrics=spreadMetrics(rows,short,long), datesAvail=[...new Set(rows.map(r=>r.date))].sort(), latest=datesAvail.at(-1);
    const lastRows=rows.filter(r=>r.date===latest).sort((a,b)=>a.maturity_years-b.maturity_years);
    const current=metrics.at(-1), pair=tenorLabel(long)+" − "+tenorLabel(short);
    ui.spreadLabel.textContent=pair.toUpperCase()+" SPREAD";ui.latestDate.textContent=latest;
    ui.observationCount.textContent=lastRows.length+" tenor points on latest date";ui.historyCount.textContent=metrics.length+" spread observations";
    ui.spreadDate.textContent=current?"As at "+current.date:"Selected tenor pair not available";
    if(current){
      ui.currentSpread.textContent=sign(current.spread)+" bp";ui.currentSpread.classList.toggle("negative",current.spread<0);ui.currentSpread.classList.toggle("positive",current.spread>0);
      ui.spreadChange.textContent=current.change===null?"—":sign(current.change)+" bp";
      ui.changeDetail.textContent=current.change===null?"No prior complete observation":current.change>0?"Steepening · spread widened":current.change<0?"Flattening · spread narrowed":"Unchanged · spread did not move";
      ui.spreadChange.classList.toggle("positive",current.change>0);ui.spreadChange.classList.toggle("negative",current.change<0);
      ui.curveStatus.textContent=current.inverted?"Inverted":Math.abs(current.spread)<1e-9?"Flat":"Normal";
      ui.curveStatus.classList.toggle("negative",current.inverted);ui.curveStatus.classList.toggle("positive",!current.inverted);
      ui.curveStatusDetail.textContent=current.inverted?tenorLabel(long)+" yield is below "+tenorLabel(short)+" yield":"Long tenor is at or above short tenor";
    } else {ui.currentSpread.textContent="—";ui.spreadChange.textContent="—";ui.changeDetail.textContent="Selected tenor pair unavailable";ui.curveStatus.textContent="Unavailable";ui.curveStatusDetail.textContent="Both tenors are required on a date.";}
    drawChart(ui.yieldChart,lastRows.map(r=>({label:tenorLabel(r.maturity_years),value:r.yield_pct})),"Yield (%)",v=>number(v,2),"Maturity");
    drawChart(ui.spreadChart,metrics.map(m=>({label:m.date.slice(5),value:m.spread})),"Spread (bp)",v=>number(v,1),"Observation date");
    renderTable(metrics,short,long);
    ui.yieldCaption.textContent=ui.marketSelect.value+" · "+ui.curveNameSelect.value+" · latest date "+latest;
    ui.spreadCaption.textContent=pair+" = (long yield − short yield) × 100; no interpolation.";
    status(dataLabel+" · "+observations.length+" rows. Selected: "+ui.marketSelect.value+" / "+ui.curveTypeSelect.value+" / "+ui.curveNameSelect.value+".");
  }
  function loadDemo(){observations=demoRows();dataLabel="Illustrative demo data (synthetic; not live market quotes)";refreshOptions("UK","government","UK Gilts");update();}
  function downloadDemo(){
    const rows=demoRows(),headers=["date","maturity_years","yield_pct","market","curve_type","curve_name"];
    const csv=[headers.join(","),...rows.map(r=>[r.date,r.maturity_years,r.yield_pct,r.market,r.curve_type,'"'+r.curve_name.replace(/"/g,'""')+'"'].join(","))].join("\n");
    const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"})),a=document.createElement("a");
    a.href=url;a.download="curvekit_synthetic_sample.csv";document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);
  }
  ui.csvFile.addEventListener("change",async event=>{
    const file=event.target.files&&event.target.files[0];if(!file)return;
    try{observations=parseCsv(await file.text());dataLabel="Uploaded "+file.name;refreshOptions();update();}
    catch(err){status(err.message||"Could not read CSV.",true);}
    finally{ui.csvFile.value="";}
  });
  ui.resetDemo.addEventListener("click",loadDemo);ui.downloadDemo.addEventListener("click",downloadDemo);
  ui.marketSelect.addEventListener("change",()=>{refreshOptions();update();});
  ui.curveTypeSelect.addEventListener("change",()=>{refreshOptions(undefined,ui.curveTypeSelect.value);update();});
  [ui.curveNameSelect,ui.shortTenor,ui.longTenor].forEach(el=>el.addEventListener("change",update));
  window.addEventListener("resize",update);
  loadDemo();
})();