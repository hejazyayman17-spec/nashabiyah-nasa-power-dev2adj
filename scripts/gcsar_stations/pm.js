// Indicative FAO-56 PM from station data with Tmean only (Tmax = Tmin = Tmean → es underestimated), RHmean (RH_b), Rs from sunshine (Angström 0.25/0.50), station wind taken as 2 m.
const fs=require('fs'),vm=require('vm');const path=require('path');const P=(process.env.PLATFORM||path.join(__dirname,'..','..','..','syria-irrigation-platform'))+path.sep;vm.runInThisContext(fs.readFileSync(P+'js/engine/fao56.js','utf8'));const F=GCSAR.Fao56;
const C=JSON.parse(fs.readFileSync('clean.json','utf8'));const SITES={'المريعية':[35.333,204],'المقاسم الخمسة':[36.5,300],'عب الخوين':[36.03,271],'المختارية':[34.75,487],'تيزين':[35.08,307],'صربايا':[36.2,295],'النشابية':[33.5,620]};
for(const [st,[lat,el]] of Object.entries(SITES)){let a=0,b=0,c=0,n=0;
  for(const x of C){if(x.st!==st||[x.t,x.rh_b,x.sun,x.u,x.et_pen,x.epan].some(v=>v==null))continue;
    const J=Math.floor((new Date(x.date+'T00:00:00')-new Date(x.date.slice(0,4)+'-01-01T00:00:00'))/864e5)+1,phi=lat*Math.PI/180,dr=1+0.033*Math.cos(2*Math.PI*J/365),sd=0.409*Math.sin(2*Math.PI*J/365-1.39),ws=Math.acos(-Math.tan(phi)*Math.tan(sd)),Ra=24*60/Math.PI*0.082*dr*(ws*Math.sin(phi)*Math.sin(sd)+Math.cos(phi)*Math.cos(sd)*Math.sin(ws)),N=24/Math.PI*ws,Rs=(0.25+0.5*Math.min(x.sun,N)/N)*Ra;
    const r=F.et0FromRecord({Tmin_C:x.t,Tmax_C:x.t,RHmean_pct:x.rh_b,WindSpeed_m_s:x.u,WindHeight_m:2,SolarRadiation_MJ_m2_day:Rs},{Latitude:lat,Elevation_m:el},new Date(x.date+'T00:00:00'));
    if(!Number.isFinite(r.et0))continue;a+=r.et0;b+=x.et_pen;c+=x.epan*0.7;n++}
  console.log(st,'n',n,'PM(station, Tmean)',(a/n).toFixed(2),'| station Penman col',(b/n).toFixed(2),'| pan×0.7',(c/n).toFixed(2))}
