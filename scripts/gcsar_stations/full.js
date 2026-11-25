// Full check at the exact station points (tools/station_eval products): rain (NASA, CHIRPS, hybrid), inputs, wind factor, ET0.
const fs=require('fs'),vm=require('vm');const path=require('path');const P=(process.env.PLATFORM||path.join(__dirname,'..','..','..','syria-irrigation-platform'))+path.sep;
for(const f of ['fao56','correction'])vm.runInThisContext(fs.readFileSync(P+`js/engine/${f}.js`,'utf8'));
const F=GCSAR.Fao56,model=JSON.parse(fs.readFileSync(P+'data/correction/correction_coefficients.json','utf8')),eng=GCSAR.Correction.engine(model);
const PR=JSON.parse(fs.readFileSync(P+'tools/station_eval/out/products.json','utf8')),ST=JSON.parse(fs.readFileSync(P+'tools/station_eval/stations.json','utf8')).stations;
const C=JSON.parse(fs.readFileSync('clean.json','utf8'));
const NAME={muraiyah:'المريعية',maqasem_r:'المقاسم الخمسة',abkhuwain:'عب الخوين',sarbaya:'صربايا',ketyan:'كتيان',tizin:'تيزين',mukhtariya_r:'المختارية',mhasseh_r:'محسة',khanarnabah:'خان أرنبة',sittkhiris:'ستخيرس',akkar:'عكار',nashabiyah:'النشابية',telhadya:'TEL HADYA'};
const EAST=new Set(['muraiyah','maqasem_r','abkhuwain','mhasseh_r']);
const mean=a=>a.reduce((s,x)=>s+x,0)/a.length, ry=d=>{const y=+d.slice(0,4),m=+d.slice(5,7);return m>=9?y:y-1};
const out=[],pool={};
for(const s of ST){const pr=PR[s.id];if(!pr||!pr.nasa)continue;const obs=C.filter(x=>x.st===NAME[s.id]);const N=pr.nasa,CH=pr.chirps||{};
  // hybrid daily
  const nm={};for(const [d,v] of Object.entries(N))if(v.rain!=null)nm[d.slice(0,7)]=(nm[d.slice(0,7)]||0)+v.rain;
  const hyb=d=>{const v=N[d]&&N[d].rain;if(v==null)return null;const c=CH[d.slice(0,7)],n=nm[d.slice(0,7)];return c!=null&&n>=1?v*c/n:v};
  const T={},cnt={};for(const x of obs){if(x.p==null||!N[x.date]||N[x.date].rain==null)continue;const r=ry(x.date);T[r]=T[r]||{o:0,n:0,h:0};T[r].o+=x.p;T[r].n+=N[x.date].rain;T[r].h+=hyb(x.date);cnt[r]=(cnt[r]||0)+1}
  const yrs=Object.keys(T).filter(r=>cnt[r]>=355).map(Number).sort();
  for(const r of yrs){const ms=[9,10,11,12].map(m=>`${r}-${String(m).padStart(2,'0')}`).concat([1,2,3,4,5,6,7,8].map(m=>`${r+1}-${String(m).padStart(2,'0')}`));T[r].c=ms.reduce((a,m)=>a+(CH[m]??NaN),0)}
  const so=yrs.map(r=>T[r].o).sort((a,b)=>a-b),lo=so[Math.floor(so.length/3)],hi=so[Math.floor(2*so.length/3)];
  const rain={};for(const k of ['n','c','h']){const v=yrs.filter(r=>Number.isFinite(T[r][k]));if(!v.length)continue;const o=mean(v.map(r=>T[r].o)),m=mean(v.map(r=>T[r][k]));rain[k]={bias:100*(m-o)/o,rmse:Math.sqrt(mean(v.map(r=>(T[r][k]-T[r].o)**2)))};
    for(const r of v){const cl=so.length>=6?(T[r].o<lo?'dry':T[r].o>=hi?'wet':'normal'):null;for(const c of ['all',cl]){if(!c)continue;const key=`${EAST.has(s.id)?'east':'west'}|${k}|${c}`;(pool[key]=pool[key]||[]).push([T[r].o,T[r][k]])}}}
  // inputs & ET0
  let su=0,nu=0,n=0,dT=0,eS=0,eP=0,eF=0,eR=0,k=0;const base={lat:s.lat,lon:s.lon,elevationM:s.elev,siteType:'ordinary',measuredWindFactor:null},r0=eng.resolve(base);
  const us=[],un=[];for(const x of obs){const d=N[x.date];if(!d||[d.tmax,d.tmin,d.tdew,d.rs,d.u2].some(v=>v==null))continue;if(x.u!=null){us.push(x.u);un.push(d.u2)}if(x.t!=null){dT+=(d.tmax+d.tmin)/2-x.t;n++}}
  const wf=us.length?mean(us)/mean(un):null;const meas={...base,measuredWindFactor:wf},r1=eng.resolve(meas);
  for(const x of obs){const d=N[x.date];if(!d||[d.tmax,d.tmin,d.tdew,d.rs,d.u2].some(v=>v==null)||[x.t,x.rh_b,x.sun,x.u].some(v=>v==null))continue;
    const J=Math.floor((new Date(x.date+'T00:00:00')-new Date(x.date.slice(0,4)+'-01-01T00:00:00'))/864e5)+1,phi=s.lat*Math.PI/180,dr=1+0.033*Math.cos(2*Math.PI*J/365),sd=0.409*Math.sin(2*Math.PI*J/365-1.39),ws=Math.acos(-Math.tan(phi)*Math.tan(sd)),Ra=24*60/Math.PI*0.082*dr*(ws*Math.sin(phi)*Math.sin(sd)+Math.cos(phi)*Math.cos(sd)*Math.sin(ws)),NN=24/Math.PI*ws,Rs=(0.25+0.5*Math.min(x.sun,NN)/NN)*Ra;
    const st=F.et0FromRecord({Tmin_C:x.t,Tmax_C:x.t,RHmean_pct:x.rh_b,WindSpeed_m_s:x.u,WindHeight_m:2,SolarRadiation_MJ_m2_day:Rs},{Latitude:s.lat,Elevation_m:s.elev},new Date(x.date+'T00:00:00')).et0/0.94;
    const inp={date:x.date,tmax:d.tmax,tmin:d.tmin,tdew:d.tdew,rs:d.rs,ws2m:d.u2},a=eng.correct(base,inp,r0),b=eng.correct(meas,inp,r1);
    if(!Number.isFinite(st))continue;eS+=st;eR+=a.et0Raw;eP+=a.et0;eF+=b.et0;k++}
  out.push({id:s.id,name:s.name,years:yrs.length,rain:Object.fromEntries(Object.entries(rain).map(([a,b])=>[a,`${b.bias>0?'+':''}${b.bias.toFixed(0)}% / ${b.rmse.toFixed(0)}`])),dT:+(dT/n).toFixed(1),windFactor:wf&&+wf.toFixed(2),et0_station:+(eS/k).toFixed(2),raw:`${(100*(eR/eS-1)).toFixed(0)}%`,platform:`${(100*(eP/eS-1)).toFixed(0)}%`,with_station_wind:`${(100*(eF/eS-1)).toFixed(0)}%`,level:r0.level,days:k});
}
console.table(out.map(o=>({...o,rain:undefined,nasa:o.rain.n,chirps:o.rain.c,hybrid:o.rain.h})));
for(const [k,v] of Object.entries(pool).sort()){const o=mean(v.map(x=>x[0])),m=mean(v.map(x=>x[1]));console.log(k.padEnd(18),'n',v.length,'bias',(100*(m-o)/o).toFixed(0)+'%','RMSE',Math.sqrt(mean(v.map(x=>(x[1]-x[0])**2))).toFixed(0))}
fs.writeFileSync('full_results.json',JSON.stringify({stations:out,pool},null,1));
