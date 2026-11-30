const vm=require('node:vm');
const inp=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const num=(x)=>typeof x==='number'&&Number.isFinite(x);
const pick=(s,ks)=>ks.find((k)=>num(s[k]));
const wk=['weight','odds','chance','prob','probability','p','w'];
const valueOf=(s)=>num(s.times)?{m:s.times}:num(s.multiplier)?{m:s.multiplier}:s.kind==='cash'&&num(s.cents)?{c:s.cents}:s.kind==='lose'&&num(s.cents)?{c:-s.cents}:num(s.value)?{c:s.value}:null;
const load=(f)=>{
  const code=f.code.replace(/^\s*import\s[^;]*;/gm,'').replace(/^\s*export\s+default\s+/gm,'').replace(/^\s*export\s+\{[^}]*\};?/gm,'').replace(/^export\s+/gm,'');
  const names=[...new Set([...code.matchAll(/^(?:const|let|var|function)\s+([A-Za-z_$][\w$]*)/gm)].map((m)=>m[1]))];
  const ctx=vm.createContext({},{codeGeneration:{strings:false,wasm:false}});
  try{return JSON.parse(vm.runInContext(`${code}\n;JSON.stringify({${names.map((n)=>`"${n}":(()=>{try{return ${n}}catch(e){}})()`).join(',')}})`,ctx,{timeout:2000}))}catch(e){return {}}
};
const isWheel=(a)=>Array.isArray(a)&&a.length>=8&&a.every((s)=>s&&typeof s==='object'&&!Array.isArray(s));
const find=(o)=>Object.entries(o).flatMap(([k,v])=>isWheel(v)?[[k,v]]:v&&typeof v==='object'&&!Array.isArray(v)?Object.entries(v).filter(([,x])=>isWheel(x)).map(([j,x])=>[`${k}.${j}`,x]):[]);
const rng=(seed)=>{let a=seed>>>0;return()=>{a=(a+0x6D2B79F5)>>>0;let t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296}};
const analyze=(file,name,sl,model,spins,price)=>{
  const n=sl.length,wkey=sl.every((s)=>pick(s,wk))?pick(sl[0],wk):null,w=sl.map((s)=>wkey?s[wkey]:1),tot=w.reduce((a,b)=>a+b,0),p=w.map((x)=>x/tot);
  const cum=p.reduce((a,x,i)=>[...a,(a[i-1]||0)+x],[]);
  const r=rng(7777),draw=()=>{const u=r();return model==='round'&&!wkey?Math.round(u*(n-1)):model==='mod32'&&!wkey?Math.floor(u*4294967296)%n:wkey?Math.min(cum.findIndex((c)=>u<c)<0?n-1:cum.findIndex((c)=>u<c),n-1):Math.floor(u*n)};
  const counts=new Array(n).fill(0),isMult=sl.some((s)=>valueOf(s)&&'m' in valueOf(s));
  let draws=0,total=0,unk=0,wins=0,ties=0,losses=0;
  const spin=()=>{for(let g=0;g<100;g++){const i=draw();counts[i]++;draws++;const s=sl[i];if(s.kind==='again')continue;if(Array.isArray(s.options)&&s.options.length){const o=s.options[Math.floor(r()*s.options.length)];if(o.kind==='again')continue;const v=valueOf(o);return v?v.c:null}const v=valueOf(s);return v?(v.m??v.c):null}return null};
  for(let k=0;k<spins;k++){const v=spin();if(v===null)unk++;else{total+=v;if(isMult){v>1?wins++:v===1?ties++:losses++}}}
  const ex=draws/n,chi2=counts.reduce((a,c,i)=>a+(c-draws*p[i])**2/(draws*p[i]),0),df=n-1,crit=df*Math.pow(1-2/(9*df)+3.0902*Math.sqrt(2/(9*df)),3);
  let A=0,B=0,U=0;
  sl.forEach((s,i)=>{if(s.kind==='again'){B+=p[i];return}if(Array.isArray(s.options)&&s.options.length){const k=s.options.length;s.options.forEach((o)=>{if(o.kind==='again')B+=p[i]/k;else{const v=valueOf(o);v?A+=p[i]/k*v.c:U+=p[i]/k}});return}const v=valueOf(s);v?A+=p[i]*(v.m??v.c):U+=p[i]});
  const groups={};sl.forEach((s)=>{const k=`${s.label??s.kind} [${s.kind}${s.type?' '+s.type:''}${s.severity?' '+s.severity:''}]`;groups[k]=(groups[k]||0)+1});
  const ms=isMult?sl.map((s)=>valueOf(s)?.m??0):[],evExact=A/(1-B),unkExact=U/(1-B);
  const ev=total/spins,priced=!isMult&&price&&/paid/i.test(name);
  return {file,wheel:name,groups,sumTimes:isMult?+ms.reduce((a,b)=>a+b,0).toFixed(6):null,winSlices:isMult?ms.filter((x)=>x>1).length:null,tieSlices:isMult?ms.filter((x)=>x===1).length:null,loseSlices:isMult?ms.filter((x)=>x<1).length:null,zeroSlices:isMult?ms.filter((x)=>x===0).length:null,slices:n,weighted:!!wkey,model,spins,draws,freq:counts.map((c,i)=>({i,label:String(sl[i].label??sl[i].kind),pct:+(100*c/draws).toFixed(3),exactPct:+(100*p[i]).toFixed(3)})),chi2:+chi2.toFixed(2),df,crit:+crit.toFixed(2),uniform:chi2<crit,kind:isMult?'multiplier':'cash',ev:+ev.toFixed(isMult?5:1),evExact:+evExact.toFixed(isMult?5:1),unmonetized:+(100*unk/spins).toFixed(3),unmonetizedExact:+(100*unkExact).toFixed(3),winPct:isMult?+(100*wins/spins).toFixed(3):null,tiePct:isMult?+(100*ties/spins).toFixed(3):null,lossPct:isMult?+(100*losses/spins).toFixed(3):null,houseEdge:isMult?+(100*(1-ev)).toFixed(4):null,houseEdgeExact:isMult?+(100*(1-evExact)).toFixed(4):null,prices:priced?[0,1,2].map((k)=>({spin:k+1,price:price*(inp.doubling?2**k:1),edgePct:+(100*(1-ev/(price*(inp.doubling?2**k:1)))).toFixed(2)})):null};
};
const out=inp.files.flatMap((f)=>find(load(f)).map(([name,sl])=>analyze(f.path,name,sl,inp.model,inp.spins,inp.price)));
process.stdout.write(JSON.stringify(out));
