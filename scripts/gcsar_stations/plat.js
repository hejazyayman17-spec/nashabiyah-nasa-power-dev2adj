const fs=require('fs'),vm=require('vm');const path=require('path');const P=(process.env.PLATFORM||path.join(__dirname,'..','..','..','syria-irrigation-platform'))+path.sep;
vm.runInThisContext(fs.readFileSync(P+'js/engine/correction.js','utf8'));
const model=JSON.parse(fs.readFileSync(P+'data/correction/correction_coefficients.json','utf8')),eng=GCSAR.Correction.engine(model);
const C=JSON.parse(fs.readFileSync('clean.json','utf8'));const PD=path.join(__dirname,'..','..','results','statsuite','pairs')+path.sep;
const SITES={'المريعية':['Deir_ez-Zor',35.333,40.15,204],'المقاسم الخمسة':['Hasakah',36.5,40.75,300],'عب الخوين':['Raqqa',35.933,39.017,271],'المختارية':['Homs',34.75,36.74,487]};
for(const [st,[pid,lat,lon,el]] of Object.entries(SITES)){
  const rows=fs.readFileSync(PD+pid+'.csv','utf8').trim().split('\n'),h=rows[0].split(',');const N={};
  for(const l of rows.slice(1)){const v=l.split(',');N[v[0]]=Object.fromEntries(h.map((k,i)=>[k,+v[i]]))}
  for(const type of ['ordinary','exposed']){
    const s={lat,lon,elevationM:el,siteType:type,measuredWindFactor:null},r=eng.resolve(s);let a=0,b=0,c=0,n=0,cr=0,ur=0;
    for(const x of C){if(x.st!==st||!N[x.date]||x.et_pen==null||x.epan==null)continue;const d=N[x.date];if(![d.Tmax_nasa,d.Tmin_nasa,d.Tdew_nasa,d.Rs_nasa,d.U2_nasa].every(Number.isFinite))continue;
      const k=eng.correct(s,{date:x.date,tmax:d.Tmax_nasa,tmin:d.Tmin_nasa,tdew:d.Tdew_nasa,rs:d.Rs_nasa,ws2m:d.U2_nasa},r);a+=k.et0;cr+=k.et0Raw;b+=x.et_pen;c+=x.epan*0.7;ur+=k.unc;n++}
    console.log(st,type,'level',r.level,'| n',n,'| NASA raw',(cr/n).toFixed(2),'| platform corrected',(a/n).toFixed(2),'±',(ur/n).toFixed(2),'| station Penman',(b/n).toFixed(2),'| pan×0.7',(c/n).toFixed(2),'| corrected/Penman',(a/b).toFixed(2));
  }}
