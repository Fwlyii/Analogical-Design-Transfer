const TAU=2*Math.PI;
function renderPoster(canvas,s,d,pictures,{alt=false,flat=false,plain=false,sim=false}={}){
 const c=canvas.getContext('2d'), U=canvas.width/1000;
 c.setTransform(U,0,0,U,0,0);
 const layout=plan(s,d,alt),boxes=[], gold='#f8c36c',cream='#fff1c9',navy='#0a203a';
 const radial=s.encoding==='radial',sphere=s.encoding==='diameter',down=s.dir===1,up=s.dir===-1;
 const line=(a,b,x,y,ink,w=1)=>{c.beginPath();c.moveTo(a,b);c.lineTo(x,y);c.strokeStyle=ink;c.lineWidth=w;c.stroke()};
 function dot(x,y,r,col){if(r<=0)return;c.fillStyle=col;c.beginPath();c.arc(x,y,r,0,TAU);c.fill()}
 function fade(x,y,r,col,fade){const gr=c.createRadialGradient(x,y,0,x,y,r);gr.addColorStop(0,col);gr.addColorStop(1,fade);dot(x,y,r,gr)}
 function plaque(x,y,w,h,r,col,edge){
  c.save();c.beginPath();c.roundRect(x-w/2,y-h/2,w,h,r);c.fillStyle=col;c.shadowColor='#040e2440';c.shadowBlur=5*U;c.shadowOffsetY=3*U;c.fill();c.shadowColor='transparent';
  if(edge){c.strokeStyle=edge;c.lineWidth=1.4;c.stroke();c.beginPath();c.roundRect(x-w/2+4,y-h/2+4,w-8,h-8,Math.max(r-3,1));c.lineWidth=.5;c.stroke()}
  c.restore()
 }
 function txt(string,x,y,size,col,mw,shadow=false){
  c.save();c.font=size+'px Poster, "Noto Serif CJK SC","Songti SC","SimSun",serif';c.textAlign='center';c.textBaseline='alphabetic';
  const m=c.measureText(string), width=Math.min(m.width,mw),dy=(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2;
  boxes.push([x-width/2,y+dy-m.actualBoundingBoxAscent,x+width/2,y+dy+m.actualBoundingBoxDescent,string]);
  if(shadow){c.shadowColor='#160c1cb0';c.shadowBlur=5*U;c.shadowOffsetY=3*U}
  c.fillStyle=col;c.fillText(string,x,y+dy,mw);c.restore()
 }
 function ornament(x,y,r){
  c.save();c.translate(x,y);for(let i=0;i<8;i++){c.rotate(TAU/8);c.fillStyle=i%2?'#d7903b':'#ffe4a7';c.beginPath();c.moveTo(-.14*r,0);c.lineTo(0,-(i%2?1:.64)*r);c.lineTo(.14*r,0);c.fill()}dot(0,0,r*.175,cream);c.restore()
 }
 if(plain){c.fillStyle=radial?'#f8efda':down?'#0f496c':sphere?'#101932':'#ac4e36';c.fillRect(0,0,1000,1000)}
 else c.drawImage(pictures.plate,0,0,1000,1000)
 if(down) {fade(500,80,397,'#ffffff73','#ffffff00');plaque(500,s.sy,479,43,19,'#fff5dc','#bc8e55')}
 if(up)plaque(500,s.sy,529,43,20,'#ffe2ab','#7f341d')
 const titlecolor=plain&&down?cream:s.ink;
 txt(d.title,500,s.ty,s.ts,titlecolor,sphere?570:radial?501:686,sphere||up);
 txt(d.sub,500,s.sy,down?24:sphere?21:22,up?s.dark:s.ink,radial?515:down?436:sphere?535:478,sphere)
 if(up){line(54,s.baseline,946,s.baseline,'#4f2118',5);line(54,s.baseline,946,s.baseline,'#fadd8b',2)}
 if(plain&&down)line(30,s.baseline,970,s.baseline,cream,2)
 if(plain&&sphere){for(let i=0;i<999;i++)line(i,s.baseline+.000206*(i-500)**2,i+1,s.baseline+.000206*(i+1-500)**2,gold,3)}
 for (const m of layout) {
  let {line:L,w,h,x,y,tx,ty,asset,a,i,v}=m;
  if(radial){line(...L,'#273c59',.92);dot(L[2],L[3],2.3,navy);line(L[2],L[3],tx,ty,'#37446775',.7)}
  if(sphere){
   if(v>0){line(...L,'#87501d',3.8);line(...L,'#ffdc8c',1.45);
    for(let t=L[1]+21;t<L[3]-11;t+=10)dot(x,t,2.25,gold);
    line(x,y+h/2,x,ty-54,gold,1.2)}
   dot(x,L[1],13,'#bb712c');dot(x,L[1],11,s.dark);ornament(x,L[1],14);ornament(x,ty-53,13)
  }
  if(down){
   if(flat)L=[...L.slice(0,3),y];
   if(v>0){line(...L,'#032f43a0',3.9);line(...L,'#f1ffee',1.58)}
   if(v>=1280||v===0){
    line(x,182,x,221,'#652f12',2.1);c.fillStyle='#eb4912';c.beginPath();c.moveTo(x,181);c.lineTo(x+24,186);c.lineTo(x,193);c.fill();
    dot(x,213,12,'#ed5512');dot(x-3,209,5,'#ffa52f');line(x-15,216,x+15,216,'#ffdc83',3)}
   if(v>0&&v<1280)dot(x,216,2.5,cream)
   if(!flat&&v>0&& !alt){
    for(const sign of [-1,1]){
     const a=x+sign*w*.354,b=y;
     let glow=c.createRadialGradient(a,b,0,a,b,w*.665);glow.addColorStop(0,'#fff4aeae');glow.addColorStop(1,'#fff0b600');
     c.fillStyle=glow;c.beginPath();c.moveTo(a,b);c.lineTo(a+sign*.66*w,b+.32*w);c.lineTo(a+sign*.14*w,b+.62*w);c.closePath();c.fill()
    }
   }
   if(!flat&&v>0)fade(x,y,h*.94,'#ffee8c6b','#f8dd6300')
  }
  if(up){line(...L,'#7b2a14',3.8);line(...L,'#ffdb85',2.25);dot(x,L[1],7,s.dark);dot(x,L[1],4,cream);dot(x,L[3],3.1,cream)}
  if(w&&h&&!(down&&v===0)){
   c.save();c.translate(x,y);c.rotate(a)
   if(flat){
    if(radial){c.fillStyle='#516baf';c.fillRect(-Math.min(16,w/2),-h/2,Math.min(32,w),h)}
    else if(up){dot(0,h/2,14,'#7b201d');dot(0,h/2,5,'#fff4db')}
    else dot(0,0,sphere?w/2:20,sphere?gold:'#ffb814')
   } else{
    c.shadowColor=radial?'#2a194866':sphere?'#f0983452':'#220e2854';c.shadowBlur=(radial?8:13)*U;c.shadowOffsetY=(radial?7:4)*U;c.shadowOffsetX=(radial?4:0)*U;
    c.drawImage(pictures[asset],-.6*w,-.6*h,1.2*w,1.2*h)
   }
   c.restore()
  }
 }
 for(const m of layout){
  let {name,value,tx:x,ty:y,v}=m;
  if(sphere){
   plaque(x,y,180,101,16,'#120d16f5',gold);line(x-72,y-7,x+72,y-7,'#ddac69',.8);
   txt(name,x,y-28,23,'#ffeaca',142);txt(value,x,y+19,37,gold,154)
  }else if(radial){
   const ink=alt?'#732c36':s.ink;
   plaque(x,y,98,64,17,'#fff5e5ef','#cfb58d');
   txt(name,x,y-14,16,ink,75);txt(value,x,y+11,23,ink,82)
  }else if(down){
   plaque(x,y-2,143,80,15,'#04223cdb','#a9e4db');
   txt(name,x,y-20,21,'#c6fffc',114);txt(value,x,y+13,32,cream,130)
  }else{
   plaque(x,y,188,56,15,'#ffe7be','#722416');txt(name,x-43,y,23,s.dark,72);txt(value,x+39,y,29,s.dark,77)
  }
 }
 if(radial){
  dot(500,s.center,35,'#bd6a25');dot(500,s.center,32,'#e59a27');
  for(let i=0;i<83;i++)dot(500+3.35*Math.sqrt(i)*Math.cos(i*2.4),s.center+3.35*Math.sqrt(i)*Math.sin(i*2.4),2.9,['#fff5a1','#ffd751','#9b5416'][i%3])
 }
 const caption=(sim?'模拟换数 · 仅供编辑测试':d.source)+'　 /　'+s.note;
 if(!radial)plaque(500,965,sphere?630:568,34,14,'#0b1e30df',sphere?'#cba264':null)
 else plaque(500,966,492,35,15,'#fff4deda')
 txt(caption,500,965,14.1,radial?s.ink:'#fff2da',radial?463:sphere?600:537)
 const issues=[];
 for (let i=0;i<boxes.length;i++){
  const [l,t,r,b,name]=boxes[i];
  if(Math.min(l,t)<0||Math.max(r,b)>1000)issues.push(name+' overflow');
  for(const [x,y,X,Y,z] of boxes.slice(0,i))if(x<r&&X>l&&y<b&&Y>t)issues.push([name,z])
 }
 return {layout,boxes,issues}
}
