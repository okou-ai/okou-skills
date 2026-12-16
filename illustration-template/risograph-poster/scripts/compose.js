/* Okou poster composition, shared by Node and the offline editor. Coordinates are in design units. */
(function(root) {
'use strict';
const keys=['swiss-modernism','bauhaus','brutalist-design','risograph','art-deco','mid-century-modern'];
const sizes={square:[1000,1000],portrait:[1000,1250],wide:[1500,1000],print:[1000,1500]};
const cjk=/[\u3000-\u9fff\uff00-\uffef]/u;
const ink=['#11100e','#121110','#0a0908','#163cab','#f4d28c','#292118'];
const faces=['Helvetica Neue','Poppins','Impact','Poppins','Bodoni 72','Gill Sans'];
const weights=[500,800,400,900,400,700];
function motif(c,id,palette){
 const paper='#f6e8c8', blue=palette.blue||'#113f9f', red=palette.red||'#df360e',gold=palette.yellow||'#f5bd00',black='#14130f',P=Math.PI;
 function circle(x,y,r,col,a=0,b=2*P){c.fillStyle=col;c.beginPath();c.arc(x,y,r,a,b);c.closePath();c.fill()}
 function shape(points,col){c.beginPath();c.fillStyle=col;for(let i=0;i<points.length;i+=2)c.lineTo(points[i],points[i+1]);c.closePath();c.fill()}
 function rect(x,y,w,h,col){c.fillStyle=col;c.fillRect(x,y,w,h)}
 c.save();
 if(id==='cup'){
   c.save();c.translate(562,396);c.rotate(-P*.24);rect(0,-145,348,145,blue);circle(174,-140,174,blue,0,P);circle(254,-144,82,red);c.restore();
   shape([557,383,580,383,486,671,464,671],black);
   circle(650,649,285,gold,0,P);
   rect(345,628,610,25,black);
   circle(760,518,110,red);
 } else if(id==='beam'){
   shape([620,356,997,883,247,883],gold);rect(610,305,24,558,black);
   circle(622,357,295,blue,P,2*P);
   rect(322,351,600,27,black);circle(622,74,46,red);
   c.beginPath();c.ellipse(622,878,299,68,0,0,2*P);c.fillStyle=red;c.fill();
 } else {
   c.translate(0,85);
   circle(704,220,254,blue);
   for(const r of [198,186,174,162]){c.strokeStyle='#f7eaca';c.lineWidth=2;c.beginPath();c.arc(704,220,r,P*.12,P*.59);c.stroke()}
   circle(704,220,78,black);circle(704,220,19,paper);
   c.save();c.translate(704,220);c.rotate(-.24);rect(-525,254,780,27,black);
   circle(-125,281,300,red,0,P);circle(-125,281,207,paper,0,P);circle(-125,281,170,gold,0,P);circle(-125,281,78,black,0,P);
   c.restore();
 }
 c.restore();
}
function grain(c,x,y,w,h,amount,seed=281){
 const im=c.getImageData(x,y,w,h),d=im.data;
 for(let i=0;i<d.length;i+=4){seed=(Math.imul(seed,1664525)+1013904223)>>>0;const v=amount*(seed/4294967296-.5);for(let k=0;k<3;k++)d[i+k]+=v}
 c.putImageData(im,x,y);
}
function art(c,img,W,H,i,conf){
 const L=W-1000,T=H-1000;
 if(i===1 && !img){
   c.fillStyle='#f6e8c8';c.fillRect(0,0,W,H);
   c.save();c.translate(L,T);motif(c,conf.motif||'disc',conf.palette||{});c.restore();
   grain(c,0,0,c.canvas.width,c.canvas.height,14);
   return;
 }
 if(!img)throw Error('Missing artwork: '+keys[i]);
 const aw=img.width, ah=img.height;
 if(Math.abs(aw/ah-W/H)<.01){c.drawImage(img,0,0,W,H);return}
 if(Math.abs(aw/ah-1)>.015)throw Error('Use a square master or artwork matching this format.');
 const part=(x,y,w,h,X,Y,A,B)=>c.drawImage(img,x*aw/1000,y*ah/1000,w*aw/1000,h*ah/1000,X,Y,A,B);
 if(i===4){
   if(T){
     part(0,0,1000,120,0,0,1000,120);
     part(0,119,1000,13,0,119,1000,14+T);
     part(0,131,1000,869,0,131+T,1000,869);
   }else{
     c.fillStyle='#030302';c.fillRect(0,0,W,H);
     part(40,55,920,889,290,55,920,889);
     // A single enclosing border, with a fan joining the two margins to the stage.
     for(let j=0;j<2;j++){
       c.save();if(j){c.translate(W,0);c.scale(-1,1)}
       let fade=c.createLinearGradient(287,0,395,0);fade.addColorStop(0,'#030302');fade.addColorStop(1,'rgba(3,3,2,0)');c.fillStyle=fade;c.fillRect(287,0,110,H);
       for(let k=0;k<8;k++){c.strokeStyle=k%3?'#785525':'#d9a85e';c.lineWidth=2;c.beginPath();c.moveTo(368,862);c.lineTo(64+27*k,733-75*k);c.stroke()}
       c.restore()
     }
     for(const m of [19,30]){
       c.strokeStyle='#d6a659';c.lineWidth=m===19?4:1.6;
       c.beginPath();let v=28;
       for(const [x,y] of [[m+v,m],[W-m-v,m],[W-m-v,m+v],[W-m,m+v],[W-m,H-m-v],[W-m-v,H-m-v],[W-m-v,H-m],[m+v,H-m],[m+v,H-m-v],[m,H-m-v],[m,m+v],[m+v,m+v]])c.lineTo(x,y);
       c.closePath();c.stroke();
     }
   }
   return;
 }
 if(L){
   c.fillStyle=['#f2eadd','#f6e8c8','#101010','#173da6','#090804','#f8dfa9'][i];c.fillRect(0,0,L,H);
   c.drawImage(img,L,0,1000,1000);
   if(i===0){
     const a=c.canvas.width/W,swatch=c.getImageData(Math.ceil((L+12)*a),Math.round(70*a),42,54).data;
     let rgb=[0,0,0];
     for(let p=0;p<swatch.length;p+=4)for(let n=0;n<3;n++)rgb[n]+=swatch[p+n];
     c.fillStyle='rgb('+rgb.map(x=>Math.round(x*4/swatch.length)).join(',')+')';
     c.fillRect(0,0,L,H);grain(c,0,0,Math.floor(a*L),c.canvas.height,9);
   }
   return;
 }
 // Use a continuous patch of empty paper or a deliberate contrasting title field.
 c.drawImage(img,0,T,1000,1000);
 if(i===5){
   // Carry the painted top edge into the extra paper using one smooth contour.
   const a=c.canvas.width/W,n=Math.round(a*T),w=c.canvas.width;
   const src=c.getImageData(0,n,w,Math.max(3,Math.round(20*a)));
   const dst=c.createImageData(w,n),col=new Float32Array(w*3);
   for(let x=0;x<w;x++){
      for(let j=0;j<src.height;j++)for(let k=0;k<3;k++)col[3*x+k]+=src.data[(j*w+x)*4+k]/src.height;
   }
   let seed=49;
   for(let y=0;y<n;y++){
      let v=(n-y)/n,shift=Math.round(a*(145*v*v-45*Math.sin(v*Math.PI)));
      for(let x=0;x<w;x++){
        let from=Math.min(w-1,Math.max(0,x-shift)),at=(y*w+x)*4;
        seed=(Math.imul(seed,1664525)+1013904223)>>>0;
        let g=13*(seed/4294967296-.5);
        for(let k=0;k<3;k++)dst.data[at+k]=col[from*3+k]+g;
        dst.data[at+3]=255;
      }
   }
   c.putImageData(dst,0,0);
   return;
 }
 if(i===2){
   c.fillStyle=conf.reverse?'#141310':'#fff000';c.fillRect(0,0,W,T);return;
 }
 let a=c.canvas.width/1000;
 const swatch=c.getImageData(Math.round(a*342),Math.round(a*(T+19)),Math.round(a*70),Math.round(a*24)).data;
 let rgb=[0,0,0];
 for(let j=0;j<swatch.length;j+=4)for(let n=0;n<3;n++)rgb[n]+=swatch[j+n];
 let paper='rgb('+rgb.map(x=>Math.round(x*4/swatch.length)).join(',')+')';
 c.fillStyle=paper;c.fillRect(0,0,W,T+.5);
 const wash=c.createLinearGradient(0,T,0,T+(i===5?145:60));
 wash.addColorStop(0,paper);wash.addColorStop(1,paper.replace('rgb(','rgba(').replace(')',',0)'));
 c.fillStyle=wash;c.fillRect(0,T,W,150);grain(c,0,0,c.canvas.width,Math.floor(T*a),i===3?21:9);

}
function wrap(s,limit,measure) {
 if(measure(s)<=limit)return [s];
 let buf='',lines=[];
 const units=(s.match(/[\u3000-\u9fff\uff00-\uffef]|[^\u3000-\u9fff\uff00-\uffef\s]+\s*|\s+/gu)||[s]);
 for(const unit of units){if(buf.trim()&&measure(buf+unit)>limit){lines.push(buf.trimEnd());buf=''}buf+=unit}
 if(buf.trim())lines.push(buf.trimEnd());
 return lines.length?lines:[s];
}
// Consume only spaces at an actual line break. Spaces inside a line are protected.
function matches(lines,source){
 let at=0;
 for(const [idx,line] of lines.entries()){
   if(idx)while(at<source.length && /\s/u.test(source[at]) && !source.startsWith(line,at))at++;
   if(!line.length||!source.startsWith(line,at))return false;
   at+=line.length;
 }
 return at===source.length;
}
function draw(canvas,brief,key,format,img,opts={}){
 const conf=brief.styles[key],i=keys.indexOf(key),[W,H]=sizes[format],L=W-1000,T=H-1000;
 if(i<0||!conf)throw Error('Unknown style '+key);
 const c=canvas.getContext('2d'),scale=canvas.width/W;
 const cp=brief.copy_blocks; const text=[],errors=[],warnings=[];
 c.save();c.scale(scale,scale);c.imageSmoothingQuality='high';art(c,img,W,H,i,conf);
 let background=opts.saveBackground?canvas.toDataURL('image/jpeg',0.97):null;
 let title=cp.headline||'', en=!cjk.test(title), col=conf.ink||ink[i];

 const wide=L>0;
 const override=conf.zones?.[format]||{};
 
 function block(role,box,style={}){
   if(!cp[role])return null;
   const isTitle=role==='headline',src=cp[role],cn=cjk.test(src);
   let [x,y,w,h]=override[role]||box;
   let face=style.face||(isTitle?faces[i]:i===2?'Impact':'Helvetica Neue');
   if(cn)face=style.cjk||(isTitle&&[4,5].includes(i)?'Noto Serif SC':'Noto Sans SC');
   let wt=cn?(isTitle?600:style.wt||600):style.wt||(isTitle?weights[i]:i===2?400:500);
   let max=style.max||40, track=(cn?style.cnTrack:style.track)??(isTitle?(cn?.005:[-.052,-.041,-.012,-.036,.045,-.029][i]):0);
   let sx=style.sx||1, gap=style.gap??(isTitle?(cn?.075:[.065,.065,.045,.045,.13,.085][i]):.255);
   let lines=(isTitle&&conf.customLines)||style.lines||((isTitle&&conf.lines&&matches(conf.lines,src))?conf.lines:null);
   let align=style.align||'left'; let color=style.color||col;
   const font=n=>{c.font=wt+' '+n+'px "'+face+'", "Noto Sans SC", "PingFang SC", sans-serif';c.letterSpacing=(track*n)+'px'};
   font(max);
   if(!lines || !matches(lines,src)){
     lines=wrap(src,w/sx,t=>c.measureText(t).width);
     if(!isTitle && c.measureText(src).width*sx<=w*1.27)lines=[src];
     if(!isTitle && cn && lines.length>1 && lines.at(-1).length===1){
       let prev=lines[lines.length-2];if(prev.length>=3){lines[lines.length-2]=prev.slice(0,-1);lines[lines.length-1]=prev.slice(-1)+lines.at(-1)}
     }
   }
   if(conf.breaks?.[role]&&matches(conf.breaks[role],src))lines=conf.breaks[role];
   function metrics(n){
     font(n);let rows=lines.map(s=>{const m=c.measureText(s);return {s,l:m.actualBoundingBoxLeft,r:m.actualBoundingBoxRight,a:m.actualBoundingBoxAscent,b:m.actualBoundingBoxDescent}});
     let total=rows.reduce((v,m)=>v+m.a+m.b,0)+n*gap*(rows.length-1);
     return {rows,total,span:Math.max(...rows.map(m=>m.l+m.r))*sx}
   }
   let n=max,mt=metrics(n);
   for(let k=0;k<4;k++){let f=Math.min(w/mt.span,h/mt.total,1);if(f>=.999)break;n=Math.max(1,n*f*.999);mt=metrics(n)}
   if(n<(isTitle?65:21))warnings.push(role+' small: '+n.toFixed(1));
   let top=y+({bottom:1,center:.5}[style.valign]||0)*(h-mt.total);
   let bounds=[];
   for(const r of mt.rows){
     let width=(r.l+r.r)*sx, left=x+({center:.5,right:1}[align]||0)*(w-width),base=top+r.a;
     c.save();c.translate(left+r.l*sx,base);c.scale(sx,1);c.fillStyle=color;
     if(i===4&&isTitle){
       let g=c.createLinearGradient(0,-r.a,width*.34,r.b);
       for(const [v,t] of [[0,'#f6d894'],[.25,'#d29a4a'],[.52,'#ffe9af'],[.87,'#d29b47'],[1,'#f7da9e']])g.addColorStop(v,t);c.fillStyle=g;
     }
     if(i===3&&isTitle){c.save();c.fillStyle='#f13b78';c.globalAlpha=.69;c.fillText(r.s,n*.015,n*.012);c.restore()}
     const stroke=style.stroke||(isTitle&&cn?[0,.017,.029,.025,0,0][i]:0)||0;
     if(stroke){c.strokeStyle=color;c.lineWidth=n*stroke;c.lineJoin='round';c.strokeText(r.s,0,0)}
     c.fillText(r.s,0,0);c.restore();
     let q={role,value:r.s,x:left+r.l*sx,y:base,left,top,right:left+width,bottom:base+r.b,font:face,weight:wt,size:n,spacing:track*n,sx,color,stroke:stroke*n};
     text.push(q);bounds.push(q);top+=r.a+r.b+n*gap;
   }
   return bounds;
 }
 const head=(box,options={})=>block('headline',box,{max:320,...options});
 const sub=(box,options={})=>block('subheadline',box,{max:45,...options});
 const sm=(name,box,options={})=>block(name,box,{max:30,...options});
 const meta=(x,y,w,h,options={},roles=['date','location','brand_name'])=>{
    let present=roles.filter(k=>cp[k]);let d=present.length;
    if(!d)return;let step=Math.min(h/d,(options.max||30)*1.23);
    present.forEach((k,j)=>sm(k,[x,y+j*step,w,step*.86],options));
 };
 const manual=conf.wrap?.[format]||conf.lines;
 const hLines=manual&&matches(manual,title)?manual:null;
 const slim=cp.body_copy&&!cp.date;
 if(wide && [2,3,5].includes(i)){
   const dark=i===2,retro=i===5;
   col=dark?'#ffef00':retro?'#302512':'#ffe8e0';
   let l=40,w=420;
   head([l,59,w,420],{max:dark?255:188,lines:hLines,sx:dark&&!en?.88:1});
   sub([l,533,w,121],{max:dark?50:43,color:dark?'#fff':col,wt:600});
   meta(l,761,w,182,{max:34,wt:600,color:dark?'#fff':col},['body_copy','date','location','brand_name']);
 }else if(i===0){
   let mx=51;
   sm('brand_name',[mx,49,276,72],{max:27,wt:600});
   sm('location',[400+L*.55,49,245,72],{max:27});
   sm('date',[663+L,49,286,72],{max:27,align:'right'});
   c.fillStyle=col;if(cp.brand_name||cp.location||cp.date)c.fillRect(mx,127,slim&&!T&&!L?490:W-mx*2,1.4);
   head([mx,169,(slim&&!T&&!L?370:458)+L,421+T*.71],{lines:hLines,max:en?202:204});
   let sy=(slim?605:en?663:579)+T*.83;
   sub([mx,sy,wide?560:slim?336:en?169:281,cp.body_copy?97:153],{max:wide?48:en?36:34,track:-.026,wt:500});
   sm('body_copy',[mx,sy+118,318,84],{max:29});
   if(!cp.body_copy&&cp.subheadline)c.fillRect(mx,(en?865:846)+T,54,7);
 }else if(i===1){
   let beam=conf.motif==='beam', cup=conf.motif==='cup';
   head([54,65,(beam?276:cup?436:369)+L+(T?94:0),353+T*.85],{max:en?184:189,lines:hLines});
   const by=beam?420:cup?512:472;
   sub([55,by+T,beam?310:cup?336:wide?460:253,141],{max:42,wt:700,track:-.022});
   sm('body_copy',[55,by+T+149,336,92],{max:29});
   meta(55,(beam?758:815)+T,beam?248:327,145,{max:30,wt:600,track:-.012});
 }else if(i===2){
   if(conf.reverse)col='#fff9e6';
   if(T){
      head([44,32,910,T-64],{lines:conf.wrap?.[format]||[title],max:390,sx:en?1:.9});
      if(conf.reverse){c.fillStyle='#161512';c.fillRect(0,T-1,455,405)}
      sub([43,T+56,388,121],{max:58});
      meta(44,T+230,383,198,{max:36,wt:600},['body_copy','date','location','brand_name']);
   }else if(conf.reverse){
      head([48,44,554,514],{max:366,lines:hLines});
      c.fillStyle='#ffec00';c.fillRect(0,611,429,208);
      sub([48,643,357,57],{max:42,color:'#090907'});
      meta(49,710,369,105,{max:31,color:'#090907'},['body_copy','date','location','brand_name']);
   }else{
      head([45,43,650,556],{max:395,lines:hLines,sx:en?1:.83});
      let m=729;
      sub([m,53,230,157],{max:39,gap:.18});
      meta(m,245,228,195,{max:31,gap:.15},['body_copy','date','location','brand_name']);
   }
 }else if(i===3){
   let color='#a41251';
   head([55,54,606,306+T*.85],{max:en?210:204,lines:hLines});
   sub([706,63,249,136],{max:39,wt:600,color,track:-.024});
   sm('body_copy',[706,212,247,95],{max:27,color});
   meta(56,838+T,330,135,{max:32,wt:700,track:-.02});
 }else if(i===4){
   let mid={align:'center',track:.09,cnTrack:.13};
   sm('brand_name',[W/2-320,79,640,44],{...mid,max:28,track:.16});
   head([W/2-388,126,776,186+T*.83],{lines:hLines,max:187,align:'center',valign:'center',cnTrack:.10});
   sub([W/2-320,(slim?312:334)+T*.90,640,48],{...mid,max:34});
   const labels=['date','location','body_copy'].filter(r=>cp[r]);
   let colW=709/labels.length;
   labels.forEach((k,j)=>sm(k,[W/2-354.5+j*colW,898+T,colW,50],{...mid,max:27,valign:'center'}));
 }else {
   head([64,69,518+(T?57:0),267+T*.83],{max:205,lines:hLines,gap:.105});
   sub([65,382+T*.83,368,105],{max:41,wt:500,face:'Gill Sans'});
   meta(66,(slim?491:512)+T*.83,315,175,{max:29,face:'Gill Sans',wt:500},['body_copy','date','location','brand_name']);
 }
 if(i===3||i===4)grain(c,0,0,canvas.width,canvas.height,i===3?16:7);
 c.restore();
 for(const k of Object.keys(cp))if(cp[k]&&!matches(text.filter(t=>t.role===k).map(r=>r.value),cp[k]))errors.push('Copy mismatch: '+k);
 for(let a=0;a<text.length;a++){
   const q=text[a]; if(q.left<0||q.top<0||q.right>W||q.bottom>H)errors.push('Outside: '+q.role);
   for(let b=0;b<a;b++){let r=text[b];if(Math.min(r.right,q.right)-Math.max(r.left,q.left)>1&&Math.min(r.bottom,q.bottom)-Math.max(r.top,q.top)>1)errors.push('Collision: '+q.role+' / '+r.role)}
 }
 return {text,errors,warnings,background,W,H};
}
root.Okou={keys,sizes,draw};
})(typeof module==='object'?module.exports:window);

