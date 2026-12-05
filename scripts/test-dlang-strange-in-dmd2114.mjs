import {readFileSync,writeFileSync,mkdtempSync,rmSync,mkdirSync,existsSync,realpathSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,dirname,basename} from 'node:path';
import {spawnSync} from 'node:child_process';

function requireThat(ok, why){if(!ok)throw new Error(why)}
function extract(article){
  const md=article.replace(/\r\n/g,"\n");
  const fences=Array.from(md.matchAll(/^```([^\n]*)\n([\s\S]*?)^```[ \t]*$/gm),m=>({lang:m[1],body:m[2]}));
  const exactly=(xs,why)=>{requireThat(xs.length===1,why);return xs[0]};
  const source=exactly(fences.filter(f=>f.lang==="d:users.d"),"expected one complete users.d block").body;
  const cmd=exactly(fences.filter(f=>f.lang==="powershell" && /^dmd users\.d -preview=tuples /.test(f.body)),"expected one 14-preview command").body.trim();
  const args=cmd.split(/\s+/).slice(2);
  requireThat(args.length===14&&new Set(args).size===14&&args.every(x=>/^-preview=[A-Za-z0-9]+$/.test(x))&&args.includes("-preview=tuples")&&args.includes("-preview=fastdfa"),"invalid preview list");
  const old=exactly(fences.filter(f=>f.lang==="d"&&/^double dAverage, otherAverage = /.test(f.body)),"missing original declaration").body.trim();
  const replacement=exactly(fences.filter(f=>f.lang==="d"&&/^double dAverage = /.test(f.body)),"missing fixed declaration").body.trim();
  requireThat(old==="double dAverage, otherAverage = cast(double)otherAgeSum / otherCount;"&&replacement==="double dAverage = cast(double)dAgeSum / dCount, otherAverage = cast(double)otherAgeSum / otherCount;","unexpected declaration change");
  requireThat(source.split(old).length===2,"original declaration must occur exactly once");
  const fixed=source.replace(old,replacement);
  const expected=exactly(fences.filter(f=>f.lang==="text"&&f.body.startsWith("New user:")),"missing or duplicate expected output").body.trim();
  requireThat(expected.split("\n").length===8&&expected.includes("D: 2 (average 26.50), Others: 1 (average 17.00)")&&expected.endsWith("Age gap: 9.50"),"unexpected sample output");
  requireThat(fences.filter(f=>f.lang==="d").every(f=>f.body.split("\n").filter(l=>l.trim()).every(l=>fixed.includes(l.trim())||source.includes(l.trim()))),"explanation has unchecked source lines");
  return {source,fixed,args,expected};
}
function normal(s){return (s??"").replace(/\r\n/g,"\n")}
function processOK(r){requireThat(!r.error&&!r.signal&&Number.isInteger(r.status),"process could not execute")}
function checkProgram(kind,r,expected){
  processOK(r);
  requireThat(r.status===0&&normal(r.stderr)==="","execution failed or unexpected stderr");
  let actual=normal(r.stdout).replace(/\n$/,"");
  if(kind==="A"){
    requireThat(/^D: 2 \(average [+-]?nan\), Others: 1 \(average 17\.00\)$/im.test(actual)&&/^Age gap: [+-]?nan$/im.test(actual),"expected two NaN fields");
    actual=actual.replace(/^D: 2 \(average [+-]?nan\)/im,"D: 2 (average 26.50)").replace(/^Age gap: [+-]?nan$/im,"Age gap: 9.50");
  }
  requireThat(actual===expected,"unexpected output (including extra or missing lines)");
}
function checkCompile(kind,r,source){
  processOK(r);
  const out=normal(r.stdout)+"\n"+normal(r.stderr);
  if(kind!=="B"){
    requireThat(r.status===0&&out.trim()==="","compile failed or unexpected diagnostic");
    return;
  }
  requireThat(r.status===1,"wrong compiler exit");
  const lines=source.split("\n");
  const read=lines.findIndex(l=>l.includes("dAverage - otherAverage"))+1;
  const decl=lines.findIndex(l=>l.includes("double dAverage, otherAverage"))+1;
  requireThat(read>0&&decl>0,"missing diagnostic source lines");
  const expected=[
    [read,"Error: Expression reads a default initialized variable that is a floating point type"],
    [read,"It will have the value of Not Any Number(nan), it will be propagated with mathematical operations"],
    [decl,"For variable `dAverage`"],
    [decl,"Initialize to double.nan or 0 explicitly to disable this error"]
  ];
  const seen=[];
  for(const l of out.split("\n")){
    if(!l.trim())continue;
    const m=l.match(/^(?:.*[\\/])?users\.d\((\d+)(?:,\d+)?\):\s*(.+)$/);
    if(m){seen.push([Number(m[1]),m[2]]);continue}
    if(l.trim()===lines[read-1].trim()||l.trim()===lines[decl-1].trim()||/^\s*\^+\s*$/.test(l))continue;
    throw new Error("unexpected compiler output: "+l);
  }
  requireThat(JSON.stringify(seen)===JSON.stringify(expected),"unexpected or incomplete Fast DFA diagnostic");
}

const article=process.argv[2]??'articles/dlang-strange-in-dmd2114.md';
const data=extract(readFileSync(article,'utf8'));
const compiler=process.env.DC||'dmd';
const version=spawnSync(compiler,['--version'],{encoding:'utf8'});
requireThat(version.status===0&&/\bv?2\.114\.0\b/.test(version.stdout??''),'DMD 2.114.0 required');
const root=realpathSync(tmpdir());
const dir=mkdtempSync(join(root,'strange-d-ci-'));
try {
  for(const [kind,source,flags] of [
    ['A',data.source,['-preview=tuples']],
    ['B',data.source,data.args],
    ['C',data.fixed,data.args],
  ]){
    const cwd=join(dir,kind);
    mkdirSync(cwd);
    const path=join(cwd,'users.d');
    const exe=join(cwd,process.platform==='win32'?'users.exe':'users');
    writeFileSync(path,source);
    const args=[path,'-of='+exe,...flags];
    const opts={cwd,encoding:'utf8',timeout:180000,maxBuffer:4*1024*1024,env:{...process.env,NO_COLOR:'1'}};
    const c=spawnSync(compiler,args,opts);
    console.log(kind,'compile',JSON.stringify(args),c.status,c.stdout,c.stderr);
    checkCompile(kind,c,source);
    if(kind==='B'){requireThat(!existsSync(exe),'unexpected executable');continue}
    requireThat(existsSync(exe),'missing executable');
    const r=spawnSync(exe,[],opts);
    console.log(kind,'run',r.status,r.stdout,r.stderr);
    checkProgram(kind,r,data.expected);
  }
} finally {
  const resolved=realpathSync(dir);
  requireThat(dirname(resolved)===root&&basename(resolved).startsWith('strange-d-ci-'),'unsafe fixture cleanup path');
  rmSync(resolved,{recursive:true,force:true});
}
