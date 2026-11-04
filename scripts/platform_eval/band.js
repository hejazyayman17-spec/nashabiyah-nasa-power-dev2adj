// Does the platform's ET0 error band cover the real error? Platform engine, NASA raw inputs → corrected ET0 ± unc vs station ET0.
const fs=require('fs'),vm=require('vm');const P=process.env.PLATFORM||'../syria-irrigation-platform/';
vm.runInThisContext(fs.readFileSync(P+'js/engine/correction.js','utf8'));
const model=JSON.parse(fs.readFileSync(P+'data/correction/correction_coefficients.json','utf8'));
const S='results/statsuite/';
const meta=Object.fromEntries(fs.readFileSync(S+'sites_metadata.csv','utf8').trim().split('\n').slice(1).map(l=>{const m=l.match(/^([^,]+),(?:"[^"]*"|[^,]*),([-\d.]+),([-\d.]+),([-\d.]+)/);return [m[1],{lat:+m[2],lon:+m[3],elev:+m[4]}]}));
const SITES={Nashabiyah:'protected',Damascus_airport:'exposed',Gaziantep_TR:'ordinary',Kilis_TR:'ordinary',Mafraq_JO:'ordinary',Aleppo:'ordinary'};
const out=[];
for(const [site,type] of Object.entries(SITES)){
  const rows=fs.readFileSync(S+`pairs/${site}.csv`,'utf8').trim().split('\n');const h=rows[0].split(',');
  const D=rows.slice(1).map(l=>{const v=l.split(',');return Object.fromEntries(h.map((k,i)=>[k,k==='date'?v[i]:(v[i]===''?NaN:+v[i])]))});
  const m=meta[site];
  for(const scen of ['as-is','no-own-cell']){
    const mod=scen==='as-is'?model:{...model,cells:model.cells.filter(c=>!G_same(c,m))};
    const eng=GCSAR.Correction.engine(mod),s={lat:m.lat,lon:m.lon,elevationM:m.elev,siteType:type,measuredWindFactor:null},r=eng.resolve(s);
    let n=0,se=0,sb=0,so=0,sr=0,cov=0,cov2=0,su=0;const mon={};
    for(const d of D){ if(![d.Tmax_nasa,d.Tmin_nasa,d.Tdew_nasa,d.Rs_nasa,d.U2_nasa,d.ET0_st].every(Number.isFinite))continue;
      const c=eng.correct(s,{date:d.date,tmax:d.Tmax_nasa,tmin:d.Tmin_nasa,tdew:d.Tdew_nasa,rs:d.Rs_nasa,ws2m:d.U2_nasa},r);
      const e=c.et0-d.ET0_st;n++;se+=e*e;sb+=e;so+=d.ET0_st;sr+=c.et0Raw-d.ET0_st;su+=c.unc;if(Math.abs(e)<=c.unc)cov++;if(Math.abs(e)<=2*c.unc)cov2++;
      const k=d.date.slice(0,7);(mon[k]=mon[k]||{o:0,s:0,u:0,n:0});mon[k].o+=d.ET0_st;mon[k].s+=c.et0;mon[k].u+=c.unc;mon[k].n++;}
    // monthly totals: error vs the band summed as fully correlated (upper bound) for complete months
    const ms=Object.values(mon).filter(x=>x.n>=25);const mcov=ms.filter(x=>Math.abs(x.s-x.o)<=x.u).length/ms.length;
    const mrmse=Math.sqrt(ms.reduce((a,x)=>a+((x.s-x.o)/x.n)**2,0)/ms.length);
    out.push({site,type,scen,level:r.level,wind:r.windSource,n,bias_pct:+(100*sb/so).toFixed(1),raw_bias_pct:+(100*sr/so).toFixed(1),rmse:+Math.sqrt(se/n).toFixed(2),band:+(su/n).toFixed(2),cov1:+(100*cov/n).toFixed(0),cov2:+(100*cov2/n).toFixed(0),months:ms.length,month_cov:+(100*mcov).toFixed(0),month_rmse_mmd:+mrmse.toFixed(2)});
  }
}
function G_same(c,m){const [a,b]=GCSAR.Correction.cellCentre(m.lat,m.lon);return Math.abs(a-c.cell_lat)<1e-6&&Math.abs(b-c.cell_lon)<1e-6}
console.table(out);fs.writeFileSync('band.json',JSON.stringify(out,null,1));
