// Original procedural clay-food meshes. No textures, remote assets or 3D libraries.
const TAU=Math.PI*2;
const vec=(x=0,y=0,z=0)=>[x,y,z];
const add=(a,b)=>a.map((v,i)=>v+b[i]);
const sub=(a,b)=>a.map((v,i)=>v-b[i]);
const mul=(a,s)=>a.map(v=>v*s);
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const norm=a=>mul(a,1/(Math.hypot(...a)||1));
const identity=()=>[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
function mm(a,b){const out=new Array(16).fill(0);for(let c=0;c<4;c++)for(let r=0;r<4;r++)for(let k=0;k<4;k++)out[c*4+r]+=a[k*4+r]*b[c*4+k];return out;}
function translation([x,y,z]){const m=identity();m[12]=x;m[13]=y;m[14]=z;return m;}
function scale([x,y,z]){const m=identity();m[0]=x;m[5]=y;m[10]=z;return m;}
function rx(a){const c=Math.cos(a),s=Math.sin(a);return [1,0,0,0,0,c,s,0,0,-s,c,0,0,0,0,1];}
function ry(a){const c=Math.cos(a),s=Math.sin(a);return [c,0,-s,0,0,1,0,0,s,0,c,0,0,0,0,1];}
function rz(a){const c=Math.cos(a),s=Math.sin(a);return [c,s,0,0,-s,c,0,0,0,0,1,0,0,0,0,1];}
function matrix(p=[0,0,0],r=[0,0,0],s=[1,1,1]){return mm(translation(p),mm(rz(r[2]),mm(ry(r[1]),mm(rx(r[0]),scale(s)))));}
function normalMatrix(m){const a=[m[0],m[1],m[2]],b=[m[4],m[5],m[6]],c=[m[8],m[9],m[10]],bc=cross(b,c),d=dot(a,bc)||1;return [...mul(bc,1/d),...mul(cross(c,a),1/d),...mul(cross(a,b),1/d)];}
function lookAt(eye,target){const z=norm(sub(eye,target)),x=norm(cross([0,1,0],z)),y=cross(z,x);return [x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,eye),-dot(y,eye),-dot(z,eye),1];}
function ortho(x,y,n=.1,f=40){return [1/x,0,0,0,0,1/y,0,0,0,0,-2/(f-n),0,0,0,-(f+n)/(f-n),1];}
const color=hex=>[parseInt(hex.slice(0,2),16)/255,parseInt(hex.slice(2,4),16)/255,parseInt(hex.slice(4,6),16)/255];

function surface(rows,cols,fn){const vertices=[];const put=v=>vertices.push(...v[0],...v[1]);for(let i=0;i<rows;i++)for(let j=0;j<cols;j++){const a=fn(i/rows,j/cols),b=fn((i+1)/rows,j/cols),c=fn((i+1)/rows,(j+1)/cols),d=fn(i/rows,(j+1)/cols);[a,b,c,a,c,d].forEach(put);}return new Float32Array(vertices);}
function sphere(){return surface(18,28,(u,v)=>{const p=Math.PI*u,t=TAU*v;const n=[Math.sin(p)*Math.cos(t),Math.cos(p),Math.sin(p)*Math.sin(t)];return [n,n];});}
function lathe(points,segments=40,pleats=0){return surface(points.length-1,segments,(u,v)=>{const t=u*(points.length-1),i=Math.min(points.length-2,Math.floor(t)),f=t-i;const p=points[i],q=points[i+1],a=points[Math.max(0,i-1)],b=points[Math.min(points.length-1,i+2)];const theta=v*TAU;const r=p[0]+(q[0]-p[0])*f;const y=p[1]+(q[1]-p[1])*f;const wave=pleats?1+pleats*Math.cos(theta*10)*Math.sin(Math.PI*u):1;const n=norm([(b[1]-a[1])*Math.cos(theta),-(b[0]-a[0]),(b[1]-a[1])*Math.sin(theta)]);return [[wave*r*Math.cos(theta),y,wave*r*Math.sin(theta)],n];});}
function torus(radius,thickness){return surface(40,14,(u,v)=>{const a=u*TAU,b=v*TAU;const n=[Math.cos(a)*Math.cos(b),Math.sin(b),Math.sin(a)*Math.cos(b)];return [[Math.cos(a)*radius+thickness*n[0],thickness*n[1],Math.sin(a)*radius+thickness*n[2]],n];});}
function roundedCube(){const parts=[];for(let axis=0;axis<3;axis++)for(const sign of [-1,1])parts.push(surface(7,7,(u,v)=>{const p=[0,0,0];p[axis]=sign;p[(axis+1)%3]=u*2-1;p[(axis+2)%3]=v*2-1;const inner=p.map(x=>Math.max(-.73,Math.min(.73,x)));const n=norm(sub(p,inner));return [add(inner,mul(n,.27)),n];}));return new Float32Array(parts.flatMap(p=>Array.from(p)));}
// Swept organic curve in the XY plane with circular cross-section.
function tube(path,radii){const point=t=>{const q=t*(path.length-1),i=Math.min(path.length-2,Math.floor(q)),f=q-i;return add(mul(path[i],1-f),mul(path[i+1],f));};return surface(36,16,(u,v)=>{const c=point(u),t=norm(sub(point(Math.min(1,u+.005)),point(Math.max(0,u-.005))));const n=norm([-t[1],t[0],0]),b=norm(cross(t,n));const idx=u*(radii.length-1),i=Math.min(radii.length-2,Math.floor(idx)),f=idx-i,r=radii[i]*(1-f)+radii[i+1]*f;const normal=add(mul(n,Math.cos(TAU*v)),mul(b,Math.sin(TAU*v)));return [add(c,mul(normal,r)),normal];});}
const part=(mesh,hex,p=[0,0,0],r=[0,0,0],s=[1,1,1])=>({mesh,hex,p,r,s});
const ell=(hex,p,s,r)=>part('sphere',hex,p,r,s);
const rng=(()=>{let n=32617;return ()=>((n=(n*1664525+1013904223)>>>0)/4294967296);})();

function makeModels(){
  const tomato=[ell('e65036',[0,0,0],[.70,.60,.69])];
  for(let i=0;i<6;i++){const a=i*TAU/6;tomato.push(ell('437743',[Math.cos(a)*.19,.55,Math.sin(a)*.19],[.33,.065,.105],[0,-a,.13]));}
  tomato.push(ell('638a40',[0,.67,0],[.074,.17,.075],[0,0,-.25]));
  const broccoli=[ell('72a34c',[0,-.18,0],[.22,.63,.22],[0,0,-.13]),ell('679643',[-.19,.12,0],[.16,.42,.15],[0,0,.6]),ell('80a94d',[.16,.14,0],[.16,.40,.16],[0,0,-.65])];
  const greens=['39743a','458942','4e9844','639b48','2e6b3c'];
  for(let i=0;i<13;i++){let a=i*2.39996;const rad=i===0?0:.38;broccoli.push(ell(greens[i%greens.length],[Math.cos(a)*rad,.34+.18*rng(),Math.sin(a)*rad],[.28+.04*rng(),.29+.05*rng(),.28+.04*rng()]));}
  const lemon=[ell('f6c948',[0,0,0],[.72,.47,.47]),ell('efb940',[.67,0,0],[.11,.13,.13]),ell('efb940',[-.67,0,0],[.11,.13,.13]),ell('5b8f40',[-.51,.34,.03],[.34,.055,.14],[0,-.4,.67])];
  const chilli=[part('chilli','dd3a27'),part('stem','5d8638',[-.69,.59,0])];
  const paneer=[part('cube','f4dca1',[0,0,0],[.12,.2,.05],[.46,.45,.43]),part('cube','f8ebc9',[.47,-.35,-.19],[-.1,-.2,-.2],[.34,.32,.34])];
  const momo=[part('momo','f3d5aa'),ell('d5a174',[0,.62,0],[.10,.08,.10])];
  const bowl=[part('bowl','356c4b',[0,-1.57,0]),part('foot','254b38',[0,-2.20,0]),part('rim','92ad75',[0,-.83,0]),ell('e7ad48',[0,-.80,0],[1.63,.38,1.59])];
  // The rice is represented as small irregular warm-toned grains surrounding paneer and herbs.
  for(let i=0;i<53;i++){const a=i*2.399963, r=Math.sqrt((i+.5)/53)*1.48;const x=r*Math.cos(a),z=r*Math.sin(a);const y=-.69+.31*Math.sqrt(Math.max(0,1-r*r/2.6));bowl.push(ell(['f8df9b','f7e9bd','eac16f','fff0cb','e7af55'][i%5],[x,y,z],[.16+.02*rng(),.07,.092],[.15,rng()*TAU,.1]));}
  for(let i=0;i<6;i++){const a=i*TAU/6+.3,r=.78+.22*(i%2);bowl.push(part('cube',i%2?'d99345':'e5a957',[r*Math.cos(a),-.36-.12*(i%2),r*Math.sin(a)],[.12,a,.13],[.24,.19,.25]));}
  for(let i=0;i<9;i++){const a=i*2.1;const r=.35+(i%3)*.31;bowl.push(ell(i%2?'4d8b46':'83ac4f',[r*Math.cos(a),-.30-.08*(i%3),r*Math.sin(a)],[.17,.044,.07],[0,a,.12]));}
  return {tomato,broccoli,lemon,chilli,paneer,momo,bowl};
}

export function createFoodScene(canvas,container){
  const gl=canvas.getContext('webgl',{alpha:true,antialias:true,premultipliedAlpha:false});
  if(!gl)throw new Error('WebGL is unavailable');
  let disposed=false,frame=0,paused=false,visible=true,lastTime=null,elapsed=0,origin=0,mouseX=0,mouseY=0,smoothX=0,smoothY=0;
  const compile=(type,source)=>{const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){const log=gl.getShaderInfoLog(s);gl.deleteShader(s);throw new Error(log);}return s;};
  const vs=compile(gl.VERTEX_SHADER,`attribute vec3 aPosition; attribute vec3 aNormal; uniform mat4 uModel; uniform mat4 uVP; uniform mat3 uNormal; varying vec3 vNormal; varying vec3 vWorld; void main(){vec4 w=uModel*vec4(aPosition,1.0);vWorld=w.xyz;vNormal=normalize(uNormal*aNormal);gl_Position=uVP*w;}`);
  const fs=compile(gl.FRAGMENT_SHADER,`precision mediump float; varying vec3 vNormal; varying vec3 vWorld; uniform vec3 uColor; uniform vec3 uEye; void main(){vec3 n=normalize(vNormal);vec3 l=normalize(vec3(-3.4,6.0,4.8));vec3 fill=normalize(vec3(3.0,2.0,-2.0));vec3 v=normalize(uEye-vWorld);float d=max(dot(n,l),0.0);float f=max(dot(n,fill),0.0);float spec=pow(max(dot(n,normalize(l+v)),0.0),25.0)*0.21;float rim=pow(1.0-max(dot(n,v),0.0),2.5)*0.09;vec3 c=uColor*(0.54+0.47*d+0.13*f)+vec3(spec+rim);gl_FragColor=vec4(c,1.0);}`);
  const program=gl.createProgram();gl.attachShader(program,vs);gl.attachShader(program,fs);gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));gl.useProgram(program);
  const loc={};for(const n of ['uModel','uVP','uNormal','uColor','uEye'])loc[n]=gl.getUniformLocation(program,n);for(const n of ['aPosition','aNormal'])loc[n]=gl.getAttribLocation(program,n);
  gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.clearColor(0,0,0,0);
  const geometries={sphere:sphere(),cube:roundedCube(),bowl:lathe([[.60,-.58],[.84,-.56],[1.05,-.49],[1.32,-.31],[1.53,-.02],[1.72,.34],[1.79,.62],[1.79,.72],[1.69,.73],[1.57,.44],[1.40,.14],[1.12,-.16],[.79,-.31],[.35,-.34],[0,-.34]]),rim:torus(1.75,.075),foot:torus(.67,.10),momo:lathe([[0,-.29],[.34,-.29],[.56,-.24],[.64,-.1],[.61,.13],[.49,.31],[.31,.48],[.13,.60],[0,.63]],44,.105),chilli:tube([[-.70,.55,0],[-.55,.25,0],[-.26,-.02,0],[.06,-.16,0],[.38,-.2,0],[.65,-.10,0],[.83,.08,0]],[.22,.28,.27,.22,.16,.085,.005]),stem:tube([[0,0,0],[-.05,.22,0],[-.19,.35,.04]],[.085,.065,.025])};
  const meshes={};for(const [name,data] of Object.entries(geometries)){const buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);meshes[name]={buffer,count:data.length/6};}
  const model=makeModels();
  const objects=[
    {name:'tomato',p:[-2.12,.22,.4],r:[.12,-.18,-.19],s:.97,phase:.8,delay:.16},
    {name:'broccoli',p:[-1.47,1.90,-.20],r:[.10,-.40,-.22],s:.91,phase:1.8,delay:.30},
    {name:'lemon',p:[.63,2.06,-.28],r:[.18,.36,-.38],s:.88,phase:2.6,delay:.45},
    {name:'chilli',p:[2.08,1.27,.14],r:[.22,.10,-.40],s:1.0,phase:3.3,delay:.60},
    {name:'paneer',p:[2.26,-.32,.22],r:[.18,-.21,.25],s:.87,phase:4.0,delay:.74},
    {name:'momo',p:[-.15,.63,.65],r:[.12,-.20,.08],s:.94,phase:4.9,delay:.88},
  ];
  const cachedParts=Object.fromEntries(Object.entries(model).map(([name,list])=>[name,list.map(p=>({...p,local:matrix(p.p,p.r,p.s),rgb:color(p.hex)}))]));
  function draw(name,parent){for(const p of cachedParts[name]){const mesh=meshes[p.mesh],m=mm(parent,p.local);gl.bindBuffer(gl.ARRAY_BUFFER,mesh.buffer);gl.enableVertexAttribArray(loc.aPosition);gl.enableVertexAttribArray(loc.aNormal);gl.vertexAttribPointer(loc.aPosition,3,gl.FLOAT,false,24,0);gl.vertexAttribPointer(loc.aNormal,3,gl.FLOAT,false,24,12);gl.uniformMatrix4fv(loc.uModel,false,m);gl.uniformMatrix3fv(loc.uNormal,false,normalMatrix(m));gl.uniform3fv(loc.uColor,p.rgb);gl.drawArrays(gl.TRIANGLES,0,mesh.count);}}
  const bounce=t=>{if(t<0)return 3.4;if(t<.7){const u=t/.7;return 3.4*(1-u*u);}if(t<1.35){const u=(t-.7)/.65;return .49*Math.abs(Math.sin(u*Math.PI*2.1))*(1-u);}return 0;};
  function render(){if(disposed||gl.isContextLost())return;gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);const aspect=canvas.width/Math.max(1,canvas.height);const halfY=Math.max(3.12,3.52/aspect),halfX=halfY*aspect;const eye=[smoothX*.75,2.65+smoothY*.48,10];gl.uniform3fv(loc.uEye,eye);gl.uniformMatrix4fv(loc.uVP,false,mm(ortho(halfX,halfY),lookAt(eye,[0,-.13,0])));const t=elapsed-origin;draw('bowl',matrix([0,0,0],[0,smoothX*.08,0]));for(const o of objects){const d=paused?10:t-o.delay;const bob=paused?0:.13*Math.sin(elapsed*1.65+o.phase);const p=add(o.p,[0,bounce(d)+bob,0]);const r=[o.r[0]+.12*Math.sin(elapsed*.8+o.phase),o.r[1]+.36*Math.sin(elapsed*.65+o.phase),o.r[2]+.13*Math.sin(elapsed*1.2+o.phase)];draw(o.name,matrix(p,r,[o.s,o.s,o.s]));}}
  function tick(now){if(disposed)return;if(lastTime!==null&&!paused&&visible)elapsed+=Math.min(.05,(now-lastTime)/1000);lastTime=now;smoothX+=(mouseX-smoothX)*.055;smoothY+=(mouseY-smoothY)*.055;render();frame=0;if(!paused&&visible)frame=requestAnimationFrame(tick);}
  function schedule(){if(!frame&&!disposed&&visible){lastTime=null;frame=requestAnimationFrame(tick);}}
  function size(){const rect=canvas.getBoundingClientRect(),dpr=Math.min(window.devicePixelRatio||1,1.75);canvas.width=Math.max(1,Math.round(rect.width*dpr));canvas.height=Math.max(1,Math.round(rect.height*dpr));gl.viewport(0,0,canvas.width,canvas.height);render();}
  const resize=new ResizeObserver(size);resize.observe(canvas);const io=new IntersectionObserver(entries=>{visible=entries[0]?.isIntersecting??true;if(visible)schedule();else if(frame){cancelAnimationFrame(frame);frame=0;}},{threshold:.01});io.observe(container);size();schedule();
  return {setPaused(value){paused=value;if(paused){if(frame)cancelAnimationFrame(frame);frame=0;render();}else schedule();},pointer(x,y){if(paused)return;const rect=container.getBoundingClientRect();mouseX=x==null?0:Math.max(-1,Math.min(1,(x-rect.left)/rect.width*2-1));mouseY=y==null?0:Math.max(-1,Math.min(1,(y-rect.top)/rect.height*2-1));},replay(){origin=elapsed;schedule();},dispose(){disposed=true;if(frame)cancelAnimationFrame(frame);resize.disconnect();io.disconnect();for(const mesh of Object.values(meshes))gl.deleteBuffer(mesh.buffer);gl.deleteProgram(program);gl.deleteShader(vs);gl.deleteShader(fs);}};
}
