// Muraiyah & Maqasem: monthly ET0 (station), platform default wind factor vs station wind factor, and VPD → wind effect by season.
const fs=require('fs'),vm=require('vm');const path=require('path');const P=(process.env.PLATFORM||path.join(__dirname,'..','..','..','syria-irrigation-platform'))+path.sep;
for(const f of ['fao56','correction'])vm.runInThisContext(fs.readFileSync(P+`js/engine/${f}.js`,'utf8'));
const F=GCSAR.Fao56,eng=GCSAR.Correction.engine(JSON.parse(fs.readFileSync(P+'data/correction/correction_coefficients.json','utf8')));
const PR=JSON.parse(fs.readFileSync(P+'tools/station_eval/out/products.json','utf8')),ST=JSON.parse(fs.readFileSync(P+'tools/station_eval/stations.json','utf8')).stations,C=JSON.parse(fs.readFileSync('clean.json','utf8'));
const L=[];for(const [z,id,nm,wf] of [['1','akkar','عكار',0.81],['1','mukhtariya_r','المختارية',0.92],['2','tizin','تيزين',0.60],['2','maqasem_r','المقاسم الخمسة',0.53],['3','muraiyah','المريعية',0.56],['3','nashabiyah','النشابية',0.46],['4','abkhuwain','عب الخوين',0.98],['5','mhasseh_r','محسة',1.81]]){const s=ST.find(x=>x.id===id),N=PR[id].nasa;
  const b0={lat:s.lat,lon:s.lon,elevationM:s.elev,siteType:'ordinary',measuredWindFactor:null},b1={...b0,measuredWindFactor:wf},r0=eng.resolve(b0),r1=eng.resolve(b1);
  const M={};for(const x of C){if(x.st!==nm)continue;const d=N[x.date];if(!d||[d.tmax,d.tmin,d.tdew,d.rs,d.u2].some(v=>v==null))continue;
    const inp={date:x.date,tmax:d.tmax,tmin:d.tmin,tdew:d.tdew,rs:d.rs,ws2m:d.u2},a=eng.correct(b0,inp,r0),b=eng.correct(b1,inp,r1),m=+x.date.slice(5,7);
    const vpd=(F.e0(a.tmax)+F.e0(a.tmin))/2-F.e0(a.tdew);(M[m]=M[m]||{a:0,b:0,v:0,u:0,n:0});M[m].a+=a.et0;M[m].b+=b.et0;M[m].v+=vpd;M[m].u+=d.u2;M[m].n++}
  let ta=0,tb=0,sum=0,su=0;const row={zone:z,station:nm,factor:wf};const vs=[],ds=[];
  for(const m of Object.keys(M).map(Number).sort((a,b)=>a-b)){const x=M[m],k=x.n;ta+=x.a/k*30.4;tb+=x.b/k*30.4;const dd=(x.a-x.b)/k;vs.push(x.v/k);ds.push(dd);if(m>=6&&m<=9)su+=dd*30.4;sum+=dd*30.4;if(m===1){row.VPD_jan=+(x.v/k).toFixed(2);row.diff_jan=+dd.toFixed(2)}if(m===7){row.VPD_jul=+(x.v/k).toFixed(2);row.diff_jul=+dd.toFixed(2)}}
  const mv=vs.reduce((a,b)=>a+b)/12,md=ds.reduce((a,b)=>a+b)/12,r=vs.reduce((a,v,i)=>a+(v-mv)*(ds[i]-md),0)/Math.sqrt(vs.reduce((a,v)=>a+(v-mv)**2,0)*ds.reduce((a,d)=>a+(d-md)**2,0));Object.assign(row,{annual_mm:+sum.toFixed(0),share_JunSep:Math.round(100*su/sum)+'%',r_VPD:+r.toFixed(2),annual_pct:+(100*sum/tb).toFixed(0)});L.push(row)}console.table(L);fs.writeFileSync('season_zones.json',JSON.stringify(L,null,1));
