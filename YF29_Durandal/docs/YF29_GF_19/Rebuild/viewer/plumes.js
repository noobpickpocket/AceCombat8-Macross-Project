import * as T from 'three';
const vertexShader=`
varying vec3 eye;
varying vec3 hit;
void main(){
 eye=(inverse(modelViewMatrix)*vec4(0.,0.,0.,1.)).xyz;
 hit=position;
 gl_Position=projectionMatrix*modelViewMatrix*vec4(hit,1.);
}`;
const fragmentShader=`
varying vec3 eye;
varying vec3 hit;
uniform float power;
uniform float thrust;
uniform float clock;
uniform float mainJet;
uniform vec3 tint;
uniform float seed;
float hash(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float turb(vec3 p){
 vec3 f=fract(p);f=f*f*(3.-2.*f);vec3 q=floor(p);
 return mix(mix(mix(hash(q),hash(q+vec3(1,0,0)),f.x),mix(hash(q+vec3(0,1,0)),hash(q+vec3(1,1,0)),f.x),f.y),mix(mix(hash(q+vec3(0,0,1)),hash(q+vec3(1,0,1)),f.x),mix(hash(q+vec3(0,1,1)),hash(q+vec3(1)),f.x),f.y),f.z);
}
void main(){
 float L=mix(.47+1.38*thrust+5.65*power,1.57+2.8*thrust+12.85*power,mainJet);
 vec3 ray=normalize(hit-eye);
 vec3 inv=sign(ray)/max(abs(ray),vec3(.00001));
 vec3 t0=(vec3(-1.42,-1.42,0.)-eye)*inv, t1=(vec3(1.42,1.42,L)-eye)*inv;
 vec3 a=min(t0,t1), b=max(t0,t1);
 float start=max(max(max(a.x,a.y),a.z),0.),end=min(min(b.x,b.y),b.z);
 if(end<=start) discard;
 float stepZ=(end-start)/32.;
 vec3 acc=vec3(0.);
 for(int i=0;i<32;i++){
  vec3 p=eye+ray*(start+(float(i)+.5)*stepZ);
  float u=p.z/L;
  float w=cos(p.z*mix(3.86,2.36,mainJet)-1.41*power-clock*.24);
  float r=length(p.xy)/max(.035,mix(.517,.679,mainJet)*(1.-.8*u*u)*(1.+.20*(1.-u)*w));
  if(r>3.4)continue;
  float noise=turb(vec3(p.xy*4.3,p.z*1.32-clock*5.-seed))-.5;
  noise+=.51*(turb(vec3(p.xy*9.,p.z*3.4-clock*8.-seed))-.5);
  float q=r+noise*(.115+.79*u);
  float shell=1.-smoothstep(.49,1.19,q), plume=1.-smoothstep(.25,1.,u);
  float core=(1.-smoothstep(.09,.69,q))*(1.-smoothstep(.09,.71,u));
  float shock=max(0.,1.-1.02*r-.5*abs(1.+w));shock*=shock*(1.-smoothstep(.36,.88,u));
  vec3 rgb=mix(tint,vec3(.79,.88,1.),min(.965,.19*core+.98*shock));
  float energy=(.84*shell+.22*exp(-1.34*r*r)+1.85*core+6.4*shock+.045*exp(-.45*r*r));
  acc+=rgb*energy*plume*(1.+noise*.51);
 }
 vec3 linear=acc*(stepZ*(.086+thrust*.53+power*.72));
 gl_FragColor=vec4(pow(1.-exp(-linear),vec3(.70)),1.);
}`;
const stops=[[0,1,.085,.014],[460,.12,.28,1],[1050,.025,.275,1],[2300,.009,.67,1],[3900,.106,.055,1],[5200,.44,.039,1],[6500,.69,.016,1]];
export function installPlumes(model){
 const jets=[];
 for(const side of ['l','r'])for(const big of [true,false]){
  const n=model.getObjectByName('gf290_'+side+'_'+(big?'asi':'hane_02'));
  if(!n)throw Error('Missing outlet');
  const D=big?18.1:7.94,sg=side==='l'?1:-1;
  const uniforms={power:{value:0},thrust:{value:0},clock:{value:0},mainJet:{value:+big},tint:{value:new T.Color()},seed:{value:jets.length*19.3}};
  const m=new T.ShaderMaterial({vertexShader,fragmentShader,uniforms,blending:T.AdditiveBlending,depthWrite:false,transparent:true,toneMapped:false});
  const g=new T.BoxGeometry(2.84,2.84,D);g.translate(0,0,D/2);
  const o=new T.Mesh(g,m);o.rotation.x=Math.PI/2;
  if(big)o.position.set(sg*.019,-1.60,.399);else o.position.set(sg*1.1017,-4.47,-.0157);
  n.add(o);o.renderOrder=5;
  const light=new T.PointLight(0x8485ff,0,big?4.4:2.3,2);
  o.add(light);light.position.z=big?2.1:.37;
  jets.push({uniforms,big,light})
 }
 return {update(kmh,t){
  const i=Math.max(1,stops.findIndex(x=>x[0]>=kmh));
  const a=stops[i-1],b=stops[i],p=kmh/6500;
  const k=T.MathUtils.smoothstep(kmh,a[0],b[0]);
  for(const {uniforms:u,big,light} of jets){
   u.power.value=p;u.thrust.value=T.MathUtils.smoothstep(kmh,20,980);u.clock.value=t;
   u.tint.value.setRGB(...[1,2,3].map(j=>a[j]+(b[j]-a[j])*k));
   light.color.copy(u.tint.value);light.intensity=(big?7:1.8)*(.035+p);
  }
 }}
}
