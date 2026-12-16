#!/usr/bin/env node
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
let canvas;
try {canvas=require('@napi-rs/canvas')}catch{
  canvas=require(path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@napi-rs/canvas'));
}
const {createCanvas,loadImage}=canvas,{Okou}=require('./compose.js');
const [source,to,formats='square',select='all']=process.argv.slice(2);
if(!source||!to){console.error('node render.cjs <brief.json> <output> [square,portrait,wide,print] [style]');process.exit(2)}
const data=JSON.parse(fs.readFileSync(source,'utf8')),dir=path.dirname(source);
const styles=Okou.keys.filter(s=>data.styles[s]&&(select==='all'||s===select));
if(!styles.length)throw Error('No matching styles');
const dest=path.resolve(to);
function write(file,buf){let p=path.join(dest,file);fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,buf)}
async function decode(file){
 const bytes=fs.readFileSync(file);
 try{return await loadImage(bytes)}catch(e){
   if(e.message!=='Invalid SVG image')throw e;
   let sharp;
   try{sharp=require('sharp')}catch{sharp=require(path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp'))}
   return loadImage(await sharp(bytes).png().toBuffer());
 }
}
async function main(){
 let reports=[];
 for(const format of formats.split(',')){
   let [W,H]=Okou.sizes[format],u=Number(process.env.OKOU_SCALE||1.44);
   let tw=Math.round(452*W/1000),th=Math.round(452*H/1000),cols=Math.min(styles.length,3),nrow=Math.ceil(styles.length/cols);
   let proof=createCanvas((tw+5)*cols-5,(th+5)*nrow-5),p=proof.getContext('2d');
   p.fillStyle='#fff';p.fillRect(0,0,proof.width,proof.height);
   for(const [j,key] of styles.entries()){
     let config=data.styles[key],file=config.artwork?.[format]||config.file||[key+'.png',key+'.jpg',key+'.webp'].find(v=>fs.existsSync(path.resolve(dir,v)));
     let img=file?await decode(path.resolve(dir,file)):null;
     let c=createCanvas(Math.round(W*u),Math.round(H*u)),result=Okou.draw(c,data,key,format,img);
     const name=format+'/'+key+(format==='square'?'.png':'.jpg');
     write(name,format==='square'?c.toBuffer('image/png'):c.toBuffer('image/jpeg',95));
     p.drawImage(c,(j%cols)*(tw+5),Math.floor(j/cols)*(th+5),tw,th);
     let summary={file:name,width:c.width,height:c.height,style:key,format,errors:result.errors,warnings:result.warnings,fields:result.text};
     reports.push(summary);
     if(result.errors.length||result.warnings.length)console.log(name,result.errors,result.warnings);
   }
   write(format+'.jpg',proof.toBuffer('image/jpeg',95));
 }
 write('layout.json',JSON.stringify(reports,null,2)+'\n');
 const failures=reports.filter(r=>r.errors.length).length;
 console.log('Output count',reports.length,'errors',failures,'warnings',reports.filter(r=>r.warnings.length).length);
 if(failures)process.exitCode=1;
}
main().catch(e=>{console.error(e);process.exitCode=1});

