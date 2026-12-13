/* The geometry compiler has no theme IDs. Coordinates are in a 1000 x 1000 square. */
function compile(t,values=t.values,alt=0,naive=false) {
 let N=values.length, marks=[],captions=[],links=[],f=t.family;
 if (N!==t.labels.length) throw Error('类别数量不匹配');
 for(let i=0;i<N;i++){
  let v=values[i],r=v/t.max, x=500+(i-(N-1)/2)*(N===3?274:213), y=460;
  if(!Number.isFinite(v)||v<0||v>t.max|| (f==='count'&&!Number.isInteger(v))) throw Error('超出适用范围');
  let a=0,tx=x,ty=842,w=0,h=0,s=t.asset[alt],off=t.offset[alt],uid=0;
  function add(xx,yy,ww,hh){if(ww>0&&hh>0)marks.push({s,i,x:xx,y:yy,w:ww,h:hh,a,v,uid:uid++,offset:off})}
  if(f==='count'){
   const pitch=500/t.max,base=739;
   h=pitch;w=Math.min(185,2*h/t.height);
   for(let j=0;j<v;j++)add(x,base-(j+.5)*h,w,h);
  }else if(f==='diameter'){
   w=h=(N===3?258:203)*r;y=460;
   add(x,y,w,h);ty=723;
   links.push([x-w/2,636,x+w/2,636,i,'width']);
  }else if(f==='position'){
   const baseline=t.dir>0?229:753;
   const pos=baseline+t.dir*454*r;
   h=Math.min(128,(pos-204)*2/(1+off),(820-pos)*2/(1-off));w=h;
   y=pos-(naive?0:off)*h/2;
   add(x,y,w,h);ty=t.dir>0?862:883;
   links.push([x,baseline,x,pos,i,'axis']);
  }else if(f==='radial'){
   const root=47,cy=544;
   a=Math.PI*2*i/N;
   const at=(dist)=>[500+Math.sin(a)*dist,cy-Math.cos(a)*dist];
   h=r*257;w=Math.min(h*.82,29+.346*h)*(N===8?1.15:1);
   if(t.profile)for(const [fraction,halfwidth] of t.profile[alt]){
     const clearance=(root+h*fraction)*Math.tan(Math.PI/N)*.94;
     w=Math.min(w,clearance/halfwidth);
   }
   [x,y]=at(root+h/2);add(x,y,w,h);
   const R=Math.max(253,Math.min(409-52*Math.abs(Math.cos(a)),root+h+96));
   [tx,ty]=at(R);links.push([...at(root+h),...at(R-38),i,'leader']);
  }else throw Error('未知编码');
  captions.push({x:tx,y:ty,v,name:t.labels[i],text:v.toFixed(t.dec),i})
 }
 return {marks,captions,links}
}
if(typeof module!=='undefined')module.exports=compile;
