/* Shared by the live page and Blender scene builder. Coordinates in a 1000-unit square. */
function plan(s,d,alt=false) {
 const n=d.values.length, p=s.encoding, result=[];
 if(n!==d.labels.length || n<2 || n>12) throw Error('检查类别数量');
 for(let i=0;i<n;i++){
  const v=d.values[i], ratio=v/s.max, len=ratio*s.scale;
  if(!Number.isFinite(v)||v<s.min||v>s.max)throw Error('数值超出量程');
  let a=0, x=s.x?.[i]??500, y=s.center, w, h, line, tx, ty, t=0;
  let asset=s.shape[i%s.shape.length];
  if(p==='diameter'){
    w=h=len;tx=x;ty=600;
    const anchor=s.baseline+.000206*(x-500)**2;
    line=[x,anchor,x,y-h/2];
  }else if(p==='position'){
    t=s.baseline+s.dir*len;
    w=h=s.dir>0?Math.min(s.h,len*1.22):s.h;y=t+s.offset*h;
    line=[x,s.baseline,x,y+(s.dir>0?(-.48):s.join/2)*h];
    tx=x;ty=s.dir===1?y+h/2+53:s.baseline+52;
  }else if(p==='radial'){
    a=2*Math.PI*i/n;
    const at=(r)=>[500+r*Math.sin(a),s.center-r*Math.cos(a)];
    [x,y]=at(s.root+len/2);
    const u=Math.abs(Math.cos(a)), goal=Math.max(234,Math.min(404-u*44,s.root+len+89));
    line=[...at(s.root+len),...at(goal-45)];
    h=len;w=Math.min(len*.81,27+len*.364);
    [tx,ty]=at(goal);
    asset=s.shape[Math.min(s.shape.length-1,Math.floor(ratio*s.shape.length))];
  }else throw Error(p);
  if(alt)asset=s.alt;
  result.push({asset,x,y,w,h,a,line,tx,ty,i,v,name:d.labels[i],value:v.toFixed(s.dec||0)})
 }
 return result;
}
if(typeof module!=='undefined')module.exports=plan;
