import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {installPlumes} from './plumes.js';
const $=s=>document.querySelector(s), main=$('main'),canvas=$('canvas'),track=$('#time'),speed=$('#speed'),play=$('#play'),label=$('#phase'),mode=$('#mode');
const fail=e=>{console.error(e);$('#wait').textContent='无法加载三维预览。请用支持 WebGL 2 的浏览器打开，或观看随附影片。'};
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
function lamp(x,y,z,w,c){const l=new T.DirectionalLight(c,w);l.position.set(x,y,z);scene.add(l)}
lamp(-4,15,8,1.68,0xfff1e3);lamp(-8,7,-13,2.22,0xc6e2ff);lamp(11,3,5,1.19,0xd9e6ff);lamp(2,-9,4,.67,0xebe2df);
const views=[
 ['整机', [0,4,-.3],[.8,.5,.86],36,22,96],
 ['舱盖',[0,5.26,7.6],[1,.33,.41],10.4,6,1],
 ['起落架',[0,1.6,1.5],[1,-.45,.3],31,16,48],
 ['副引擎',[9.45,4,-6.6],[.94,.33,-.72],16,10,118],
 ['背炮',[0,7.2,-4],[1,.28,.67],20,13,210],
 ['尾焰',[0,4.3,-9],[.92,.415,-.71],45.5,25.4,240]];
const phases=[[1,'舱盖'],[36,'收轮'],[96,'推力矢量'],[146,'背炮展开'],[193,'转向'],[240,'极速'],[286,'减速']];
const stops=[[1,0],[36,280],[96,1050],[132,2300],[168,3900],[204,5200],[240,6500],[255,6500],[300,1250]];
function auto(f){for(let i=1;i<stops.length;i++){const [a,x]=stops[i-1],[b,y]=stops[i];if(f<=b)return x+(y-x)*T.MathUtils.smoothstep(f,a,b)}return 1250}
let selected=5,sweep=0,running=false,manual=false,frame=240,fx,mixer,action,last=0,wasFrame=-1;
function fit(i,move=true){
 selected=i;
 const [name,pt,v,w,h,sample]=views[i];controls.target.set(...pt);
 const D=Math.max(h,w/camera.aspect)/(.555)*1.035;
 camera.position.set(...v).normalize().multiplyScalar(D).add(controls.target);
 camera.lookAt(controls.target);controls.update();
 document.querySelectorAll('nav button').forEach((el,j)=>el.setAttribute('aria-pressed',String(i===j)));
 if(move){running=false;frame=sample;setManual(false);state()}
}
function resize(){
 const r=main.getBoundingClientRect();camera.aspect=r.width/r.height;camera.updateProjectionMatrix();render.setSize(r.width,r.height,false);fit(selected,false)
}
new ResizeObserver(resize).observe(main);
function btn(container,name,fn){const b=document.createElement('button');b.textContent=name;b.onclick=fn;$(container).append(b);return b}
views.forEach((v,i)=>btn('nav',v[0],()=>fit(i)));
const chips=phases.map(([f,n],j)=>btn('.chapters',n,()=>{running=false;fit([1,2,3,4,4,5,5][j],false);frame=f;state()}));
function state(){
 const title=running?'暂停':'播放';play.setAttribute('aria-label',title);play.title=title+' · 空格键';play.innerHTML='<svg width="20" height="20" viewBox="0 0 20 20"><path fill="white" d="'+(running?'M4 3h4v14H4zM12 3h4v14h-4z':'M5 2L18 10 5 18z')+'"/></svg>'
}
function setManual(b){sweep=0;$('#sweep').textContent='变速演示';manual=b;mode.textContent=b?'手动':'自动';mode.setAttribute('aria-pressed',String(b))}
mode.onclick=()=>setManual(!manual);
$('#sweep').onclick=()=>{if(sweep){setManual(false);return}
  fit(5);frame=230;setManual(true);sweep=performance.now();$('#sweep').textContent='停止变速'
};
track.oninput=()=>{running=false;if(sweep)setManual(false);frame=+track.value;state()};
speed.oninput=()=>setManual(true);
const side=['#ff8545','#47bbff','#31d7ff','#516bff','#9863ff','#ea7cff'];
$('#curve').setAttribute('d',Array.from({length:300},(_,i)=>(i?'L':'M')+i+' '+(24-22*auto(i+1)/6500)).join(' '));
function playToggle(){if(sweep)setManual(false);if(!running&&frame>=299.9){frame=1;fit(0,false)}running=!running;state()}
play.onclick=playToggle;
$('#light').onclick=()=>{backdrop.material.uniforms.bright.value=main.classList.toggle('light')?1:0};
$('#full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen().catch(()=>{});
canvas.ondblclick=()=>fit(selected,false);
addEventListener('keydown',e=>{
 if(e.target.matches('input,button'))return;
 if(e.code==='Space'){e.preventDefault();playToggle()}
 if(e.key>='1'&&e.key<='6')fit(+e.key-1)
 if(e.key==='ArrowRight'||e.key==='ArrowLeft'){running=false;frame=T.MathUtils.clamp(frame+(e.key==='ArrowLeft'?-1:1),1,300);state()}
});
function tick(now){
 const elapsed=now/1000,dt=Math.min(.12,elapsed-last);last=elapsed;
 if(running){frame+=dt*24;if(frame>=300){frame=300;running=false;state()}}
 if(sweep){
   const u=(now-sweep)*.001;
   speed.value=Math.round(1050+5450*(.5-.5*Math.cos(Math.PI*.2*u)));
 }
 const f=Math.round(frame),kmh=manual?+speed.value:Math.round(auto(frame));
 if(frame!==wasFrame){
  action.paused=true;action.time=Math.min(action.getClip().duration,(frame-1)/24);mixer.update(0);wasFrame=frame;
  const j=phases.findLastIndex(v=>frame>=v[0]);
  chips.forEach((q,i)=>q.classList.toggle('current',i===j));
  label.textContent='飞行演示　/　'+phases[j][1];$('#frame').textContent=String(f).padStart(3,'0');
  track.value=f;track.style.setProperty('--p',((f-1)/299*100)+'%');
 }
 if(!manual)speed.value=kmh;
 $('#kmh').textContent=kmh.toLocaleString('en-US');speed.style.setProperty('--p',kmh/65+'%');
 const color=side[[260,1550,3000,4400,5700,6600].findIndex(v=>kmh<v)];
 speed.style.setProperty('--color',color);$('#kmh').style.color=color;
 $('#cursor').setAttribute('d','M'+(frame-1)+' 0v26');
 fx.update(kmh,elapsed);controls.update();render.render(scene,camera);
 requestAnimationFrame(tick);
}
async function init(){
 const el=$('#asset'),bin=atob(el.textContent.trim());el.remove();
 const a=new Uint8Array(bin.length);for(let i=0;i<a.length;i++)a[i]=bin.charCodeAt(i);
 const asset=await new GLTFLoader().parseAsync(a.buffer,'');
 asset.scene.traverse(o=>{if(o.isMesh){
  for(const v of Object.values(o.material))if(v&&v.isTexture)v.anisotropy=Math.min(8,render.capabilities.getMaxAnisotropy());
 }});
 scene.add(asset.scene);fx=installPlumes(asset.scene);
 mixer=new T.AnimationMixer(asset.scene);action=mixer.clipAction(asset.animations[0]);action.setLoop(T.LoopOnce);action.clampWhenFinished=true;action.play();
 resize();fit(5);state();tick(performance.now());$('#wait').style.display='none';
}
init().catch(fail);
