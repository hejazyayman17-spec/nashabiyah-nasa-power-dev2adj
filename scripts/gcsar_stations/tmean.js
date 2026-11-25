// How much does computing PM with Tmean only (Tmax=Tmin=Tmean) understate ET0? Use NASA inputs at each cell, same days as the station.
const fs=require('fs'),vm=require('vm');const path=require('path');const P=(process.env.PLATFORM||path.join(__dirname,'..','..','..','syria-irrigation-platform'))+path.sep;vm.runInThisContext(fs.readFileSync(P+'js/engine/fao56.js','utf8'));const F=GCSAR.Fao56;
const C=JSON.parse(fs.readFileSync('clean.json','utf8'));const PD=path.join(__dirname,'..','..','results','statsuite','pairs')+path.sep;
for(const [st,pid,lat,el] of [['المريعية','Deir_ez-Zor',35.333,204],['المقاسم الخمسة','Hasakah',36.5,300],['عب الخوين','Raqqa',35.93,271],['المختارية','Homs',34.75,487]]){
  const rows=fs.readFileSync(PD+pid+'.csv','utf8').trim().split('\n'),h=rows[0].split(',');const N={};for(const l of rows.slice(1)){const v=l.split(',');N[v[0]]=Object.fromEntries(h.map((k,i)=>[k,+v[i]]))}
  let a=0,b=0,n=0;for(const x of C){if(x.st!==st||!N[x.date])continue;const d=N[x.date];if(![d.Tmax_nasa,d.Tmin_nasa,d.Tdew_nasa,d.Rs_nasa,d.U2_nasa].every(Number.isFinite))continue;
    const m={Latitude:lat,Elevation_m:el},dt=new Date(x.date+'T00:00:00'),T=(d.Tmax_nasa+d.Tmin_nasa)/2;
    const full=F.et0FromRecord({Tmin_C:d.Tmin_nasa,Tmax_C:d.Tmax_nasa,DewPoint_C:d.Tdew_nasa,WindSpeed_m_s:d.U2_nasa,WindHeight_m:2,SolarRadiation_MJ_m2_day:d.Rs_nasa},m,dt).et0;
    const rhm=100*F.e0(d.Tdew_nasa)/((F.e0(d.Tmax_nasa)+F.e0(d.Tmin_nasa))/2);   // the RHmean a station would report (approx.)
    const tm=F.et0FromRecord({Tmin_C:T,Tmax_C:T,RHmean_pct:Math.min(100,rhm),WindSpeed_m_s:d.U2_nasa,WindHeight_m:2,SolarRadiation_MJ_m2_day:d.Rs_nasa},m,dt).et0;
    if(Number.isFinite(full)&&Number.isFinite(tm)){a+=full;b+=tm;n++}}
  console.log(st,'Tmean-only / full PM =',(b/a).toFixed(3),'n',n)}
