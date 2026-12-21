async function renderMaps(mats){
 const maps=[];
 for (let mode=0;mode<3;mode++){
 const a=document.createElement('canvas');a.width=4096;a.height=2048;const q=a.getContext('2d')
 q.fillStyle=['#02050b','#000','#ff8800'][mode];q.fillRect(0,0,a.width,a.height)
 for(let [name,[index,rgb,rough,metal,em,strength]] of Object.entries(mats)){
 const srgb=x=>Math.round(255*(x<=.0031308?12.92*x:1.055*Math.pow(x,1/2.4)-.055))
 let point=mode===0?rgb.map(srgb):mode===1?em.map(x=>srgb(Math.min(1,x*strength/1.35))):[255,Math.round(rough*255),Math.round(metal*255)]
 q.fillStyle='rgb('+point.join(',')+')'
 let X=128+(index%9)*240,Y=1200+Math.floor(index/9)*255
 q.fillRect(X-115,Y-115,230,230)
 }
 for(let [n,x,y,w,h] of [[0,32,32,2400,1024],[1,2464,32,1600,640],[2,2464,704,1600,640]]){
 q.fillStyle=['#050b17','#030918','#ff5e00'][mode];q.fillRect(x-18,y-18,w+36,h+36)
 if(mode===1){let im=new Image();im.src='data:image/png;base64,'+imgs[n];await im.decode();q.drawImage(im,x,y)}
 }
 maps.push(a.toDataURL().split(',')[1])
 }
 return maps
}
