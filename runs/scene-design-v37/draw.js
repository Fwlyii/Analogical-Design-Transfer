function draw(canvas,t,images,mode='D',values=t.values,alt=0,sim=false){
 const f=t.family,rad=f==='radial',stack=f==='count',pos=f==='position',round=f==='diameter',
  use3D='BD'.includes(mode), usePlate='CD'.includes(mode), dark=t.ink.startsWith('#ff'),
  ground=dark?'#102436':'#fff5da',gold='#d9a24b',white=t.paper,ink=t.ink,accent=t.accent,
  bg=dark?'#0d2031':'#ffeed4',fg=dark?white:'#24232c', c=canvas.getContext('2d'),U=canvas.width/1000;
 const scene=compile(t,values,alt),tags=[],issues=[];
 const col=['#c83135','#198274','#dd921d','#215da4'];
 c.setTransform(U,0,0,U,0,0);
 function segment(x,y,z,h,color,width=1){c.lineWidth=width;c.strokeStyle=color;c.beginPath();c.moveTo(x,y);c.lineTo(z,h);c.stroke()}
 function rect(x,y,w,h,r,color,border='',lw=1){
  c.fillStyle=color;c.beginPath();c.roundRect(x-w/2,y-h/2,w,h,r);c.fill();
  if(border){c.strokeStyle=border;c.lineWidth=lw;c.stroke()}
 }
 function disc(x,y,r,color,edge='',lw=1){if(r<=0)return;c.fillStyle=color;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill();if(edge){c.strokeStyle=edge;c.lineWidth=lw;c.stroke()}}
 function poly(coords,color){c.fillStyle=color;c.beginPath();for(const [x,y] of coords)c.lineTo(x,y);c.closePath();c.fill()}
 function text(q,x,y,h,color,max,shadow=false){
  c.save();c.font=h+'px Info,"Noto Serif CJK SC","SimSun",serif';c.textAlign='center';c.textBaseline='alphabetic';
  const m=c.measureText(String(q)),width=Math.min(m.width,max),a=m.actualBoundingBoxAscent,b=m.actualBoundingBoxDescent;
  tags.push([x-width/2,y-(a+b)/2,x+width/2,y+(a+b)/2,q]);
  if(shadow){c.shadowBlur=5*U;c.shadowOffsetY=3*U;c.shadowColor=dark?'#000915ab':'#fffdf3cc'}
  c.fillStyle=color;c.fillText(String(q),x,y+(a-b)/2,max);c.restore()
 }
 function shadow(blur,dy,color='#2c100944'){c.shadowBlur=blur*U;c.shadowOffsetY=dy*U;c.shadowColor=color}
 function badge(x,y,w,h,r,paper,edge){c.save();shadow(6,3);rect(x,y,w,h,r,paper,edge,1.5);c.restore();rect(x,y,w-8,h-8,Math.max(r-3,2),'transparent',edge,.56)}
 function star(x,y,r,cl){poly(Array.from({length:8},(_,i)=>[x+Math.sin(i*Math.PI/4)*r*(i%2?.23:1),y+Math.cos(i*Math.PI/4)*r*(i%2?.23:1)]),cl)}
 if(usePlate)c.drawImage(images.plate,0,0,1000,1000);
 else{
   const gr=c.createLinearGradient(0,0,0,1000);gr.addColorStop(0,ground);gr.addColorStop(1,dark?'#061018':'#f1d7b5');c.fillStyle=gr;c.fillRect(0,0,1000,1000);
   rect(500,500,958,958,6,'transparent',gold,1.7);rect(500,500,947,947,6,'transparent',gold,.67)
 }
 let ty=rad?62:91,sy=rad?120:174;
 text(t.title,500,ty,rad?64:78,ink,627,true);
 let title=t.metric+'（'+t.unit+'）';
 badge(500,sy,Math.min(614,Math.max(375,title.length*24+72)),rad?38:49,rad?14:18,dark?'#081c2cdd':'#fffae9eb',gold);
 text(title,500,sy,rad?19:23,ink,561)
 if(stack){
   for(const q of scene.captions){
    const W=t.labels.length===3?221:200;
    c.save();shadow(11,8);rect(q.x,753,W,22,10,accent);c.restore();
    rect(q.x,744,W,11,5,white,gold,1.5);
    if(q.v===0)text('0',q.x,708,25,ink,80)
   }
 }
 if(pos){
  let z=t.dir>0?229:753;
  segment(76,z,924,z,ground,4.7);segment(76,z,924,z,ink,2.3)
 }
 for(const [x,y,X,Y,i,role] of scene.links){
  if(role==='width'){
   segment(x,y,X,Y,ink,1.5);segment(x,y-6,x,y+6,ink,2);segment(X,Y-6,X,Y+6,ink,2);
  }else if(role==='axis'){
   segment(x,y,X,Y,ground,4);segment(x,y,X,Y,accent,2.3);
   disc(x,y,6,white,accent,2);
   if(t.dir>0){disc(x,y-4,11,'#ef6328',ground,1.5);segment(x-14,y,x+14,y,ground,2)}
  }else{segment(x,y,X,Y,ink,1.1);disc(X,Y,2.25,ink)}
 }
 for(const m of scene.marks){
  const {i,x,y,w,h,a,s}=m;
  c.save();c.translate(x,y);c.rotate(a);
  if(use3D){
   let tile=images[s+i]||images[s+0],H=stack?h*2/t.height:h;
   shadow(stack?7:13,stack?3:8,dark?'#010710aa':'#441f1d50');
   c.drawImage(tile,-w*.58,-H*.58,w*1.16,H*1.16);
  }else{
   let color=rad?accent:col[i%4];
   if(stack){rect(0,0,w*.96,h*.94,h*.19,color,ground,1.3);rect(0,0,w*.96,h*.113,2,white);rect(-w*.091,-h*.278,w*.603,h*.055,1,'#ffffff66')}
   if(round){disc(0,0,w/2,color);disc(0,0,w*.44,'transparent',ground,1.2);disc(0,0,w*.064,white)}
   if(pos){disc(0,m.offset*h/2,24,color,ground,3);disc(0,m.offset*h/2,6,ground)}
   if(rad){poly([[0,-h/2],[w*.354,-h*.106],[0,h/2],[-w*.354,-h*.106]],color);segment(0,-h*.43,0,h*.43,white,1)}
  }
  c.restore()
 }
 if(rad){
  disc(500,544,47,'#b4771b','#ffe8a9',2);disc(500,544,41,dark?'#132636':'#fff0af',gold,2)
  for(let j=0;j<16;j++)disc(500+Math.sin(j*Math.PI/8)*33,544+Math.cos(j*Math.PI/8)*33,1.9,gold)
  star(500,544,29,gold);disc(500,544,9,accent,gold,2)
 }
 for(let q of scene.captions){
  let {x,y,name,text:val,i}=q;
  if(rad){
   badge(x,y,96,59,16,bg+ 'fa',gold);text(name,x,y-13,15,fg,80);text(val,x,y+10,22,fg,79);
  }else{
   let w=t.labels.length===4?172:202;
   badge(x,y,w,105,13,bg+'fa',gold);
   text(name,x,y-26,22,fg,w-22);segment(x-w*.35,y-5,x+w*.35,y-5,gold,.86);text(val,x,y+21,36,dark?'#ffd586':ink,w-16)
  }
 }
 const source=(sim?'模拟换数':t.src)+'   /   '+t.note;
 const w=Math.min(740,Math.max(470,source.length*14+52));
 rect(500,962,w,31,14,dark?'#0b1827ed':'#fff7e6ef',gold,.7);
 text(source,500,961,13.5,fg,w-22)
 for(let j=0;j<tags.length;j++){
  let [x,y,X,Y,q]=tags[j];if(Math.min(x,y)<0||Math.max(X,Y)>1000)issues.push([q,'edge']);
  for(const [l,u,r,b,n] of tags.slice(0,j))if(x<r&&X>l&&y<b&&Y>u)issues.push([q,n])
 }
 return {scene,tags,issues}
}
