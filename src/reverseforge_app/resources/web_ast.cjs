// Read observed source from stdin; emit only anonymous structural relationships.
const fs=require('fs'),parser=require(process.argv[2]);
const code=fs.readFileSync(0,'utf8');
const extended=process.argv[3]==='extended',deep=process.argv[3]==='deep'||extended,edgeCap=extended?12000:deep?4000:1200,nodeCap=extended?1500000:deep?450000:180000,funcCap=extended?30000:deep?12000:6000,callCap=extended?150000:deep?60000:20000;
let ast;
try{ast=parser.parse(code,{sourceType:'unambiguous',errorRecovery:true,plugins:['jsx']});}
catch{console.log(JSON.stringify({status:'parse failed'}));process.exit(0)}
const functions=[],calls=[],imports=[],stack=[],named=new Map(),counts={};
const known=new Set(['fetch','useState','useEffect','useReducer','useContext','useMemo','useCallback','createElement','createRoot','render','addEventListener','setTimeout','setInterval','getItem','setItem','removeItem','open','querySelector','appendChild','removeChild','dispatch','setState','getContext','drawImage','fillRect','strokeRect','beginPath','lineTo','moveTo','drawArrays','drawElements','requestAnimationFrame','instantiate','instantiateStreaming','createWorker','useStore','computed','ref','watch']);
const packages=['react','react-dom','vue','@angular/core','next','svelte','redux','zustand','axios','react-router','react-router-dom'];
function inc(k){counts[k]=(counts[k]||0)+1}
let visited=0;
function walk(n,parent,owner=0){
 if(!n||typeof n!=='object'||++visited>nodeCap)return;
 if(Array.isArray(n)){for(const x of n)walk(x,parent,owner);return}
 const type=n.type;
 if(type==='FunctionDeclaration'||type==='FunctionExpression'||type==='ArrowFunctionExpression'||type==='ObjectMethod'||type==='ClassMethod'){
   let id=functions.length+1;
   if(id<=funcCap){let name=n.id?.name||((parent?.type==='VariableDeclarator'&&parent.id?.type==='Identifier')?parent.id.name:null);
   functions.push({id,start:n.start,end:n.end,loc_start:[n.loc.start.line-1,n.loc.start.column],loc_end:[n.loc.end.line-1,n.loc.end.column],kind:type,parameters:n.params?.length||0,component_candidate:false,api_indicators:[]});
   if(name){if(!named.has(name))named.set(name,[]);named.get(name).push(id)}owner=id;}
 }
 if(type==='ImportDeclaration'||type==='ExportNamedDeclaration'||type==='ExportAllDeclaration'){
   inc(type);let v=n.source?.value;if(typeof v==='string')imports.push(packages.find(p=>v===p||v.startsWith(p+'/'))||(v.startsWith('.')?'relative module':'other module'));
 }
 if(type==='CallExpression'||type==='OptionalCallExpression'){
   let name=n.callee?.type==='Identifier'?n.callee.name:null;
   let member=n.callee?.type==='MemberExpression'&&!n.callee.computed?n.callee.property?.name:null;
   if(calls.length<callCap)calls.push({from:owner,name,api:known.has(name||member)?name||member:null});
 }
 if(type==='JSXElement'||type==='JSXFragment')inc('JSX');
 if(type==='MemberExpression'&&['localStorage','sessionStorage','indexedDB'].includes(n.object?.name))inc(n.object.name);
 if(type==='MemberExpression'&&n.object?.name==='document'&&n.property?.name==='cookie')inc('cookie_reference');
 for(const [k,v] of Object.entries(n))if(!['loc','start','end','extra','comments','tokens','errors','leadingComments','trailingComments','innerComments'].includes(k)&&v&&typeof v==='object')walk(v,n,owner);
}
walk(ast,null);
const relations=[],seen=new Set(),apis={};
for(const c of calls){if(c.api){apis[c.api]=(apis[c.api]||0)+1;if(c.from&&functions[c.from-1]){let f=functions[c.from-1];if(!f.api_indicators.includes(c.api))f.api_indicators.push(c.api)}};let ids=named.get(c.name);if(ids?.length===1&&relations.length<edgeCap){let key=c.from+':'+ids[0];if(!seen.has(key)){seen.add(key);relations.push({from:c.from,to:ids[0]})}}}
const groups={};
for(const f of functions){
 const a=f.api_indicators;
 f.component_candidate=a.some(x=>['useState','useEffect','useReducer','useContext'].includes(x))&&a.some(x=>['createElement','render'].includes(x));
 f.semantic_label=a.some(x=>['getContext','drawImage','fillRect','strokeRect','beginPath','lineTo','moveTo','drawArrays','drawElements','requestAnimationFrame'].includes(x))?'graphics rendering candidate':a.some(x=>['getItem','setItem','removeItem'].includes(x))?'storage operation candidate':a.includes('fetch')?'network request candidate':a.some(x=>['useState','useReducer','setState','dispatch'].includes(x))?'state update candidate':a.includes('addEventListener')?'event registration candidate':a.some(x=>['createElement','render','appendChild','removeChild'].includes(x))?'render / DOM candidate':'unclassified';
 groups[f.semantic_label]=(groups[f.semantic_label]||0)+1;
}
console.log(JSON.stringify({status:'observed',semantic_groups:groups,functions:functions.length,component_candidates:functions.filter(x=>x.component_candidate).length,import_categories:[...new Set(imports)].slice(0,30),counts,api_calls:apis,anonymous_functions:functions.slice(0,funcCap),name_match_edges:relations,limits:{note:'Unique identifier-name candidates, not scope resolved; semantic labels not library attribution',nodeCap,funcCap,callCap,edgeCap},truncated:visited>nodeCap||functions.length>=funcCap||calls.length>=callCap||relations.length>=edgeCap}));
