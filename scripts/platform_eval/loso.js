const fs=require('fs'),vm=require('vm');const P=process.env.PLATFORM||'../syria-irrigation-platform/';
vm.runInThisContext(fs.readFileSync(P+'js/engine/correction.js','utf8'));
const base=JSON.parse(fs.readFileSync(P+'data/correction/correction_coefficients.json','utf8'));
const S='results/statsuite/';
const meta=Object.fromEntries(fs.readFileSync(S+'sites_metadata.csv','utf8').trim().split('\n').slice(1).map(l=>{const m=l.match(/^([^,]+),(?:"[^"]*"|[^,]*),([-\d.]+),([-\d.]+),([-\d.]+)/);return [m[1],{lat:+m[2],lon:+m[3],elev:+m[4]}]}));
const own={Gaziantep_TR:0.67,Kilis_TR:0.63,Mafraq_JO:0.65,Nashabiyah:0.72};   // evidence list of the 'ordinary' default
function run(site,type,factor,dropCell){const mod=JSON.parse(JSON.stringify(base));if(factor)mod.wind_defaults[type].factor=factor;
  const m=meta[site];if(dropCell){const [a,b]=GCSAR.Correction.cellCentre(m.lat,m.lon);mod.cells=mod.cells.filter(c=>!(Math.abs(a-c.cell_lat)<1e-6&&Math.abs(b-c.cell_lon)<1e-6))}
  const rows=fs.readFileSync(S+`pairs/${site}.csv`,'utf8').trim().split('\n'),h=rows[0].split(',');
  const eng=GCSAR.Correction.engine(mod),s={lat:m.lat,lon:m.lon,elevationM:m.elev,siteType:type,measuredWindFactor:null},r=eng.resolve(s);
  let n=0,se=0,sb=0,so=0,cov=0;for(const l of rows.slice(1)){const v=l.split(','),d=Object.fromEntries(h.map((k,i)=>[k,k==='date'?v[i]:(v[i]===''?NaN:+v[i])]));
    if(![d.Tmax_nasa,d.Tmin_nasa,d.Tdew_nasa,d.Rs_nasa,d.U2_nasa,d.ET0_st].every(Number.isFinite))continue;
    const c=eng.correct(s,{date:d.date,tmax:d.Tmax_nasa,tmin:d.Tmin_nasa,tdew:d.Tdew_nasa,rs:d.Rs_nasa,ws2m:d.U2_nasa},r),e=c.et0-d.ET0_st;n++;se+=e*e;sb+=e;so+=d.ET0_st;if(Math.abs(e)<=c.unc)cov++}
  return {site,type,factor:factor||base.wind_defaults[type].factor,level:r.level,wind:r.windSource,bias_pct:+(100*sb/so).toFixed(1),rmse:+Math.sqrt(se/n).toFixed(2),cov1:+(100*cov/n).toFixed(0)}}
const T=[];
for(const s of Object.keys(own)){const others=Object.entries(own).filter(([k])=>k!==s).map(([,v])=>v);const f=others.reduce((a,b)=>a+b,0)/others.length;
  T.push({...run(s,s==='Nashabiyah'?'protected':'ordinary',s==='Nashabiyah'?f:f,true),case:'LOSO ordinary factor, own cell removed'});}
T.push({...run('Aleppo','exposed',null,false),case:'Aleppo as exposed (airport)'});
T.push({...run('Aleppo','exposed',1.25,false),case:'Aleppo exposed, factor from Damascus airport only (LOSO)'});
T.push({...run('Damascus_airport','exposed',0.96,false),case:'Damascus airport exposed, factor from Aleppo only (LOSO)'});
console.table(T);fs.writeFileSync('loso.json',JSON.stringify(T,null,1));
