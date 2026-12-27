import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
const $=s=>document.querySelector(s), main=$('main'),canvas=$('canvas'),track=$('#time'),play=$('#play');
const fail=e=>{console.error(e);$('#wait').style.display='grid';$('#wait').textContent='无法加载三维预览。请用支持 WebGL 2 的浏览器打开，或直接看 Preview 文件夹中的对照图。'};
window.addEventListener('error',e=>fail(e.error||e.message));
const scene=new T.Scene();
const render=new T.WebGLRenderer({canvas,antialias:true,alpha:true,powerPreference:'high-performance'});
render.toneMapping=T.ACESFilmicToneMapping;render.toneMappingExposure=1.11;
render.setPixelRatio(Math.min(devicePixelRatio,1.8));render.setClearColor(0x000000,0);
const backdrop=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
  uniforms:{bright:{value:0}},depthTest:false,depthWrite:false,
  vertexShader:'varying vec2 tex;void main(){tex=uv;gl_Position=vec4(position.xy,.999,1.);}',
  fragmentShader:`varying vec2 tex;uniform float bright;void main(){
    float v=smoothstep(0.,.78,length(tex-vec2(.5,.55)));
    vec3 dark=mix(vec3(.257,.318,.381),vec3(.041,.065,.1),v);
    vec3 white=mix(vec3(.72,.78,.83),vec3(.315,.405,.52),v);
    gl_FragColor=vec4(mix(dark,white,bright),1.);
  }`}));
backdrop.frustumCulled=false;backdrop.renderOrder=-1000;scene.add(backdrop);
const camera=new T.PerspectiveCamera(31,1,.04,520),controls=new OrbitControls(camera,canvas);
controls.enableDamping=true;controls.dampingFactor=.118;controls.minDistance=.7;controls.maxDistance=185;
const pmrem=new T.PMREMGenerator(render),env=new RoomEnvironment();
scene.environment=pmrem.fromScene(env,.04).texture;scene.environmentIntensity=.53;env.dispose();pmrem.dispose();
const lights=new T.Group();scene.add(lights);
function lamp(x,y,z,w,c){const l=new T.DirectionalLight(c,w);l.position.set(x,y,z);lights.add(l)}
lamp(-4,15,8,1.68,0xfff1e3);lamp(-8,7,-13,2.22,0xc6e2ff);lamp(11,3,5,1.19,0xd9e6ff);lamp(2,-9,4,.67,0xebe2df);

const cam=CAMERAS,buttons=Array.from(document.querySelectorAll('button[data-frame]'));
let f=16,speed=1,playing=false,view='follow',dirty=true,gray=false,mixer,action,last=0;
const models=[];
const views={
 boot:[242,86,3,[2.2,-1.55,.25],10.6],shoulder:[242,-15,22,[3.66,-1.2,22.3],5],neck:[242,35,-9,[-1.63,-2.11,22.26],5.65],rail:[16,-63,49,[1,1.53,18.03],5.8],port:[16,-56,45,[.3,-6.92,18],6.55],head:[16,-36,51,[0,-1.53,18.52],3.68],
 top:[16,0,89.8,[0,-1.45,18.7],3.82],
 tail:[16,-139,53,[0,7.96,17.79],5.48],
 finL:[16,-95,-12,[4.39,14.96,19.05],3.75],
 finR:[16,95,-12,[-4.39,14.96,19.05],3.75],
 fists:[16,180,-6,[0,10.65,15.05],4.6],
 face:[242,26,12,[-1.59,-1.95,23.3],4.5]
};
function move(){
 const k=Math.min(cam.length-2,Math.floor(f-1)),t=f-1-k;
 const [x,y,z,u,v,w,lens]=cam[k].map((a,i)=>a*(1-t)+cam[k+1][i]*t);
 if(view==='follow'){
  controls.target.set(x,y,z);
  camera.position.set(u,v,w).normalize().multiplyScalar(70).add(controls.target);
  camera.fov=360/Math.PI*Math.atan(18/lens/Math.min(1.6,camera.aspect)*(camera.aspect<.95?1.17:1.06));
 }else if(views[view]){
  const [,az,el,pt,w]=views[view],a=az*Math.PI/180,e=el*Math.PI/180;
  controls.target.set(pt[0],pt[2],-pt[1]);
  camera.position.set(-Math.sin(a)*Math.cos(e),Math.sin(e),Math.cos(a)*Math.cos(e)).multiplyScalar(w*1.85).add(controls.target);
  camera.fov=360/Math.PI*Math.atan(.5/(1.85*Math.min(1,camera.aspect)));
 }else if(view!=='free'){
  controls.target.set(0,13,0);
  camera.position.set(0,19,view==='front'?75:-75);
  camera.fov=360/Math.PI*Math.atan(Math.max(20,27/camera.aspect)/75);
 }
 camera.updateProjectionMatrix();controls.update();dirty=true;
}
function size(){
 const {clientWidth:w,clientHeight:h}=main;render.setSize(w,h,false);
 camera.aspect=w/Math.max(1,h);move();
}
function select(v){
 controls.enableDamping=false;controls.update();controls.enableDamping=true;view=v;
 for (const b of document.querySelectorAll('[data-part]'))b.classList.toggle('active',v===b.dataset.part);
 for(const id of ['front','back','follow'])$('#'+id).classList.toggle('active',view===id);
 move();
}
const clips=CLIPS, labels=['三形态变形','背部双炮','侧倾悬停','腿部弹舱','转身追瞄','腿部弹舱','头部转向','主翼后掠','脚掌与后跟'];
const notes=['','抬升支架 · 伸出炮管 · 转向','机体滚转 · 双腿配平','上下分离 · 各自转向 · 开盖','上身带动双臂与枪身','上下分离 · 各自转向 · 开盖','偏航与俯仰','两侧主翼同步改变后掠角','踝关节 · 前掌 · 后跟'];
const secs=[...document.querySelectorAll('section')],tabs=[...document.querySelectorAll('[data-tab]')],choices=[...document.querySelectorAll('[data-clip]')];
let tab=0,clip=0,lo=1,hi=264,loop=false,dir=1,spin=false,part='';
function page(n){
 tab=n;secs.forEach((s,i)=>s.hidden=n!==i);tabs.forEach((s,i)=>s.classList.toggle('active',n===i));
}
function range(id){
 clip=id;[,lo,hi]=clips[id];dir=1;playing=false;
 track.min=lo;track.max=hi;
 choices.forEach(b=>b.classList.toggle('active',+b.dataset.clip===id));
 track.setAttribute('aria-label',labels[clip]+(tab===2?'开度':'进度'));
}
function update(){
 action.time=(f-1)/24;mixer.update(0);
 const k=f<=31?0:f<103?1:f<=150?2:f<210?3:4;
 const form=clip?[0,0,1,1,2,2,2,0,2][clip]:k/2;
 const title=['战机','展开','半人形','折叠','人形'][k];
 const pct=Math.round(100*(f-lo)/(hi-lo));
 $('#sub').textContent='YF-29   /   '+(tab===3?'DETAIL':clip?clips[clip][0]:['FIGHTER','F → G','GERWALK','G → B','BATTROID'][k]);
 $('#phase').textContent=tab===3?document.querySelector('[data-part="'+part+'"]').textContent:(clip?'FGB'[form]+'  ·  '+labels[clip]:title);
 $('#desc').textContent=tab===3?'双击表面放大   ·   R 复位':clip?notes[clip]:'F   →   G   →   B';
 buttons.forEach((b,i)=>b.classList.toggle('active',i<3?form===i:Math.abs(f-Number(b.dataset.frame))<.5));
 track.value=Math.round(f);$('output').textContent=clip?pct+'%':String(Math.round(f)).padStart(3,'0');
 play.textContent=playing?'暂停':tab===2&&f>=hi?'收回':f>=hi?'重播':'播放';
 if(view==='follow')move();dirty=true;
}
function seek(n){playing=false;f=Math.max(lo,Math.min(hi,n));dir=f>=hi&&tab===2?-1:1;update()}
function tick(now){
 const dt=Math.min(.12,(now-last)/1000);
 if(playing){
  f+=dir*24*speed*dt;
  if(f>=hi||f<=lo){
   f=dir>0?hi:lo;
   if(tab===2)dir*=-1;
   else if(loop)f=lo;
   if(!loop)playing=false;
  }
  update()
 }
 if(spin){lights.rotation.y+=dt*.86;dirty=true}
 last=now;controls.update();
 if(dirty){render.render(scene,camera);dirty=false}
 requestAnimationFrame(tick)
}
function choose(i,auto=true){
 page(!i?0:[2,4,6].includes(i)?1:2);range(i);f=lo;select('follow');playing=auto;update();
}
async function init(){
 const el=$('#src'),raw=atob(el.textContent.trim()),bytes=new Uint8Array(raw.length);el.remove();
 for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
 const glb=await new GLTFLoader().parseAsync(bytes.buffer,'');
 let count=0;
 glb.scene.traverse(o=>{
  if(!o.isMesh)return;
  const m=o.material;
  count+=(o.geometry.index?.count||o.geometry.attributes.position.count)/3;
  for(const t of Object.values(m))if(t?.isTexture)t.anisotropy=Math.min(16,render.capabilities.getMaxAnisotropy());
  const flat=new T.MeshStandardMaterial({color:0x82919e,roughness:.41,metalness:.39,normalMap:m.normalMap,normalScale:m.normalScale,side:m.side,alphaMap:m.transparent?m.map:null,transparent:m.transparent});
  models.push([o,m,flat])
 });
 if(count!==194598)throw Error(count);
 scene.add(glb.scene);mixer=new T.AnimationMixer(glb.scene);
 action=mixer.clipAction(glb.animations[0]);action.setLoop(T.LoopOnce);action.clampWhenFinished=true;action.play();action.paused=true;
 for(const id of ['front','back','follow'])$('#'+id).onclick=()=>select(id);
 for(const b of document.querySelectorAll('[data-part]'))b.onclick=()=>{part=b.dataset.part;page(3);range(0);seek(views[part][0]);select(part)};
 for(const b of buttons)b.onclick=()=>{choose(0,false);seek(+b.dataset.frame)};
 for(const b of choices)b.onclick=()=>choose(+b.dataset.clip);
 tabs.forEach((b,i)=>b.onclick=()=>{if(i===3)$('[data-part="head"]').click();else choose([0,2,1][i])});
 $('#speed').onclick=e=>{speed=speed===1?.5:speed===.5?.25:1;e.target.textContent=speed===1?'1.0×':speed+'×'};
 $('#gray').onclick=e=>{gray=!gray;for(const [o,m,clay]of models)o.material=gray?clay:m;e.target.classList.toggle('active',gray);dirty=true};
 $('#light').onclick=e=>{spin=!spin;e.target.classList.toggle('active',spin);dirty=true};
 $('#bg').onclick=e=>{backdrop.material.uniforms.bright.value=+e.target.classList.toggle('active');dirty=true};
 $('#loop').onclick=e=>{loop=!loop;e.target.classList.toggle('active',loop)};
 controls.addEventListener('change',()=>dirty=true);
 controls.addEventListener('start',()=>{select('free')});
 canvas.ondblclick=e=>{
  const r=canvas.getBoundingClientRect(),ray=new T.Raycaster();
  ray.setFromCamera(new T.Vector2((e.clientX-r.left)*2/r.width-1,1-(e.clientY-r.top)*2/r.height),camera);
  const hit=ray.intersectObject(glb.scene,true)[0];if(!hit)return;
  select('free');const v=camera.position.clone().sub(hit.point);
  controls.target.copy(hit.point); camera.position.copy(hit.point).addScaledVector(v,.53);controls.update();dirty=true;
 };
 play.onclick=()=>{
  if(tab===3){choose(0);return}
  if(f>=hi&&tab!==2)f=lo;
  if(!clip&&view==='free'&&controls.getDistance()<28)select('follow');
  playing=!playing;update()
 };
 track.oninput=()=>{if(tab===3){page(0);select('follow')}seek(+track.value)};
 window.addEventListener('keydown',e=>{
  if(e.code==='Space'){e.preventDefault();if(!e.repeat)play.click()}
  if(e.code==='ArrowRight'||e.code==='ArrowLeft'){e.preventDefault();seek(Math.round(f)+(e.code==='ArrowRight'?1:-1))}
  if(e.code==='KeyR')select(tab===3?part:'follow');
 });
 new ResizeObserver(size).observe(main);size();choose(0,false);seek(16);$('#wait').style.display='none';tick(performance.now());
}
init().catch(fail);
