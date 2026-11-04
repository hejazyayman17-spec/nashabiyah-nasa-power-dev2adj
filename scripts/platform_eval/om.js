// Open-Meteo evaluation, step 2: station (private pairs) vs NASA raw / NASA corrected (platform) / Open-Meteo analysis & leads.
const fs=require('fs'),vm=require('vm');const P=process.env.PLATFORM||'../syria-irrigation-platform/';
for(const f of ['fao56','correction'])vm.runInThisContext(fs.readFileSync(P+`js/engine/${f}.js`,'utf8'));
const F=GCSAR.Fao56,model=JSON.parse(fs.readFileSync(P+'data/correction/correction_coefficients.json','utf8')),eng=GCSAR.Correction.engine(model);
const OM=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));const S='results/statsuite/';
const meta=Object.fromEntries(fs.readFileSync(S+'sites_metadata.csv','utf8').trim().split('\n').slice(1).map(l=>{const m=l.match(/^([^,]+),(?:"[^"]*"|[^,]*),([-\d.]+),([-\d.]+),([-\d.]+)/);return [m[1],{lat:+m[2],lon:+m[3],elev:+m[4]}]}));
const TYPE={Nashabiyah:'protected',Aleppo:'exposed'};
const e0=F.e0;
const omEt0=(o,m,date)=>F.et0FromRecord({Tmin_C:o.tmin,Tmax_C:o.tmax,RHmin_pct:o.rhmin,RHmax_pct:o.rhmax,WindSpeed_m_s:F.wind2m(o.u10,10),WindHeight_m:2,SolarRadiation_MJ_m2_day:o.rs},{Latitude:m.lat,Elevation_m:m.elev},new Date(date+'T00:00:00')).et0;
const omEa=o=>(e0(o.tmin)*o.rhmax/100+e0(o.tmax)*o.rhmin/100)/2;
const res=[];
for(const [site,om] of Object.entries(OM)){
  const m=meta[site];if(!m||!fs.existsSync(S+`pairs/${site}.csv`))continue;
  const rows=fs.readFileSync(S+`pairs/${site}.csv`,'utf8').trim().split('\n'),h=rows[0].split(',');
  const D=rows.slice(1).map(l=>{const v=l.split(',');return Object.fromEntries(h.map((k,i)=>[k,k==='date'?v[i]:(v[i]===''?NaN:+v[i])]))}).filter(d=>d.date>='2024-01-01');
  const s={lat:m.lat,lon:m.lon,elevationM:m.elev,siteType:TYPE[site]||'ordinary',measuredWindFactor:null},r=eng.resolve(s);
  const series={'NASA raw':d=>({tmax:d.Tmax_nasa,tmin:d.Tmin_nasa,ea:e0(Math.min(d.Tdew_nasa,d.Tmin_nasa)),u2:d.U2_nasa,et0:null}),
    'NASA corrected':d=>{if(![d.Tmax_nasa,d.Tmin_nasa,d.Tdew_nasa,d.Rs_nasa,d.U2_nasa].every(Number.isFinite))return null;const c=eng.correct(s,{date:d.date,tmax:d.Tmax_nasa,tmin:d.Tmin_nasa,tdew:d.Tdew_nasa,rs:d.Rs_nasa,ws2m:d.U2_nasa},r);return {tmax:c.tmax,tmin:c.tmin,ea:e0(c.tdew),u2:c.u2,et0:c.et0}}};
  const add=(name,src)=>series[name]=d=>{const o=src&&src[d.date];if(!o)return null;return {tmax:o.tmax,tmin:o.tmin,ea:omEa(o),u2:F.wind2m(o.u10,10),et0:omEt0(o,m,d.date)}};
  add('OM analysis',om.hist);for(const L of ['1','3','5','7'])add(`OM lead ${L}d`,om.lead&&om.lead[L]);
  for(const [name,fn] of Object.entries(series)){
    const acc={tmax:[],tmin:[],ea:[],u2:[],et0:[]};
    for(const d of D){const x=fn(d);if(!x)continue;const ob={tmax:d.Tmax_st,tmin:d.Tmin_st,ea:Number.isFinite(d.Tdew_st)?e0(d.Tdew_st):NaN,u2:d.U2_st,et0:d.ET0_st};
      for(const k in acc)if(Number.isFinite(ob[k])&&Number.isFinite(x[k]))acc[k].push([ob[k],x[k]]);}
    const st=p=>p.length<30?null:{n:p.length,bias:+(p.reduce((a,[o,s])=>a+s-o,0)/p.length).toFixed(2),pct:+(100*p.reduce((a,[o,s])=>a+s-o,0)/p.reduce((a,[o])=>a+o,0)).toFixed(1),rmse:+Math.sqrt(p.reduce((a,[o,s])=>a+(s-o)**2,0)/p.length).toFixed(2)};
    res.push({site,series:name,...Object.fromEntries(Object.entries(acc).map(([k,p])=>[k,st(p)]))});
  }
}
fs.writeFileSync('om_results.json',JSON.stringify(res,null,1));
const f=x=>x?`${x.bias>0?'+':''}${x.bias}/${x.rmse}`:'—',fp=x=>x?`${x.pct>0?'+':''}${x.pct}%/${x.rmse}`:'—';
console.log('site | series | Tmax bias/RMSE | Tmin | ea kPa | u2 m/s | ET0 bias%/RMSE');
for(const x of res)console.log([x.site,x.series,f(x.tmax),f(x.tmin),f(x.ea),f(x.u2),fp(x.et0)].join(' | '));
