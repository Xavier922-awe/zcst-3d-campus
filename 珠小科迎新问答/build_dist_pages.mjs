import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('.',import.meta.url));
const out=path.join(root,'dist_pages');
const audit=path.resolve(root,'../珠科校园外景精建/renders_stage5');
const heroes='bowen_building golf_center grad_school guiyuan_dorms guoxue_building hongyi_building huide_east huide_west intl_hotel jiufan_canteen library_building meiyuan_dorms mingde_building minxue_building rongyuan_east_dorms rongyuan_west_dorms shanxiang_canteen wuhuan_gym yayun_building youyong_guan zhishan_building zhuyuan_dorms'.split(' ');
function walk(dir,prefix=''){
  return fs.readdirSync(dir,{withFileTypes:true}).flatMap(e=>{
    if(e.isSymbolicLink()) throw Error('Unexpected link '+e.name);
    return e.isDirectory()?walk(path.join(dir,e.name),prefix+e.name+'/'):[prefix+e.name];
  });
}
const files=[
  ...'index.html poster.html style.css app.js assistant.js knowledge.js campus.jpg zhuxiaoke.png welcome-poster.png character-design.png functions/api/chat.js game/index.html game/game.css game/game.js'.split(' '),
  ...'campus-exterior.glb zhuxiaoke.glb buildings/street_furniture.glb campus-minimap.webp campus-minimap.json campus-road-graph.json zcst-emblem-red.png env/qwantani_morning_puresky_1k.hdr'.split(' ').map(n=>'game/assets/'+n),
  ...heroes.map(n=>'game/assets/buildings/'+n+'.glb'),
  ...walk(path.join(root,'game/vendor'),'game/vendor/').filter(n=>n!=='game/vendor/jsm/libs/draco/draco_decoder.wasm' && /(\.js|\.wasm|\/LICENSE)$/.test(n))
];
const report={files:files.length,total_bytes:0,largest_bytes:0,glbs:0,case_issues:0,missing_refs:0,hardcoded_localhost:0,external_cdn:0,redundant:0,issues:[],manifest:{}};
function flag(k,n){report[k]++;report.issues.push([k,n]);}
function ref(f,r){
  if(!r||/^(?:#|data:|https?:|blob:)/.test(r))return;
  const n=path.posix.normalize(path.posix.join(path.posix.dirname(f),r.split(/[?#]/)[0]));
  if(files.includes(n)||n==='api/chat'&&files.includes('functions/api/chat.js'))return;
  flag(files.some(x=>x.toLowerCase()===n.toLowerCase())?'case_issues':'missing_refs',f+' -> '+n);
}
for(const f of files){
  let dir=root;
  for(const segment of f.split('/')){
    if(!fs.readdirSync(dir).includes(segment))throw Error('Missing or incorrect case: '+f);
    dir=path.join(dir,segment);
    if(fs.lstatSync(dir).isSymbolicLink())throw Error('Link '+f);
  }
  const size=fs.statSync(dir).size;
  if(size>=25*1024**2)throw Error('Oversize '+f);
  report.manifest[f]=size;report.total_bytes+=size;
  if(size>report.largest_bytes){report.largest_bytes=size;report.largest_file=f;}
  if(f.endsWith('.glb'))report.glbs++;
  if(!/\.(html|css|js)$/.test(f))continue;
  const s=fs.readFileSync(dir,'utf8');
  if(/(?:localhost|127\.0\.0\.1|0\.0\.0\.0)(?=[:/])/i.test(s))flag('hardcoded_localhost',f);
  if(/https?:\/\/(?:cdn\.|unpkg\.|esm\.sh|fonts\.google|[^/]*jsdelivr)|<(?:script|img|link)\b[^>]*\b(?:src|href)=["'](?:https?:)?\/\//i.test(s))flag('external_cdn',f);
  if(f.endsWith('.html'))for(const [,r] of s.matchAll(/\b(?:href|src)=["']([^"']+)["']/g))ref(f,r);
  if(f.endsWith('.css'))for(const [,r] of s.matchAll(/url\(['"]?([^'")]+)['"]?\)/g))ref(f,r);
  if(f.endsWith('.js'))for(const [,r] of s.matchAll(/(?:from\s*|import\s*\(?|fetch\(|loadAsync\(|\burl:\s*|\.src\s*=\s*)["'](\.{0,2}\/[^"']+|assets\/[^"']+)["']/g))ref(f,r);
}
for(const s of ['draco_decoder.wasm','draco_wasm_wrapper.js','draco_decoder.js'])ref('game/game.js','vendor/jsm/libs/draco/gltf/'+s);
if(fs.existsSync(out)){
  if(fs.lstatSync(out).isSymbolicLink())throw Error('Unsafe output');
  for(const f of walk(out))if(!files.includes(f))flag('redundant',f);
}
if(report.issues.length||report.glbs!==25)throw Error(JSON.stringify(report.issues));
for(const f of files){
  const dst=path.join(out,f);
  fs.mkdirSync(path.dirname(dst),{recursive:true});
  fs.copyFileSync(path.join(root,f),dst);
  if(!fs.readFileSync(dst).equals(fs.readFileSync(path.join(root,f))))throw Error(f);
}
if(walk(out).length!==files.length)throw Error('Output mismatch');
fs.mkdirSync(audit,{recursive:true});
fs.writeFileSync(path.join(audit,'dist_audit.json'),JSON.stringify(report,null,2));
console.log(report.files,report.total_bytes,report.largest_file,report.largest_bytes);
