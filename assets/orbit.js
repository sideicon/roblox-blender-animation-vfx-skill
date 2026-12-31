// Local three-dimensional replay. Uses the film element as its only transport clock.
(()=>{
 const viewport=by('stage3d'),entry=by('orbit'),note=by('orbitNote');
 let draw3d,action=false,effects=true,trail=true,look='follow';
 let turn=0,tilt=0,zoom=1;
 const orbitData=D.orbit;
 if(!orbitData||orbitData.version!==1)return;
 entry.hidden=false;
 by('orbitKey').hidden=false;
 const choices=new Map();
 function choice(key,label,anchor){
   const b=document.createElement('button');
   b.dataset.view=key;b.textContent=label;b.setAttribute('aria-pressed',key===look);
   by('views').appendChild(b);choices.set(key,anchor);
 }
 choice('follow','Follow',f=>orbitData.action[f]);
 orbitData.cast.forEach((name,i)=>choice('actor'+i,name,f=>orbitData.actors[i][f]));
 orbitData.targets.forEach(([label,point],i)=>choice('point'+i,label,()=>point));
 choice('wide','Full scene',()=>orbitData.wide);
 const groups=Object.keys(orbitData.frames);
 const stage=by('stageSwitch');
 let setVisible=true;
 for(const [label,prefix] of [['fx','fx-'],['trails','paths-'],['stageSwitch','stage-']]){
   by(label).hidden=!groups.some(g=>g.startsWith(prefix));
 }
 stage.onclick=()=>{setVisible=!setVisible;stage.setAttribute('aria-pressed',setVisible);renderFrame()};
 if(orbitData.limited)note.textContent+=' Some geometry was omitted to limit the size of this replay.';
 const scale=Math.min(1,1600/Math.max(C.width,C.height));
 viewport.width=Math.round(C.width*scale);
 viewport.height=Math.round(C.height*scale);
 const renderFrame=(f=here)=>{if(action)draw3d(f)};
 const limit=(x,a,b)=>Math.min(b,Math.max(a,x));
 const baseYaw=()=>look==='wide'?1.28:2.7;
 const basePitch=()=>look==='wide'?0.42:0.19;
 const reset=()=>{turn=tilt=0;zoom=1;renderFrame()};
 // World-aligned inspection views preserve the focus and the current zoom.
 by('sideView').onclick=()=>{turn=Math.PI/2-baseYaw();tilt=-basePitch();renderFrame()};
 by('topView').onclick=()=>{turn=Math.PI-baseYaw();tilt=1.55-basePitch();renderFrame()};
 window.orbitDraw=renderFrame;
 const modeButtons=[...document.querySelectorAll('[data-view]')];
 for(const el of modeButtons)el.onclick=()=>{look=el.dataset.view;modeButtons.forEach(b=>b.setAttribute('aria-pressed',el===b));reset()};
 by('home').onclick=reset;
 by('fx').onclick=()=>{effects=!effects;by('fx').setAttribute('aria-pressed',effects);renderFrame()};
 by('trails').onclick=()=>{trail=!trail;by('trails').setAttribute('aria-pressed',trail);renderFrame()};
 window.exitOrbit=()=>{if(action)entry.click()};
 viewport.addEventListener('webglcontextlost',e=>{
   e.preventDefault();
   window.exitOrbit();
   draw3d=null;
   entry.disabled=true;
   note.textContent='3D paused because the graphics context was lost. The film still works.';
   note.hidden=false;
 });
 viewport.addEventListener('webglcontextrestored',()=>{entry.disabled=false;note.hidden=true});
 entry.onclick=()=>{
  if(old||resume)return;
  if(split)setSplit(false);
  if(!draw3d){
   try{draw3d=viewer(viewport)}
   catch(e){note.textContent='This browser could not start WebGL 2. You can still watch, loop and step the film.';note.hidden=false;entry.disabled=true;console.warn(e.message);return}
  }
  action=!action;
  entry.setAttribute('aria-pressed',action);
  if(!action)fingers.clear();
  viewport.hidden=by('orbitTitle').hidden=by('orbitTools').hidden=note.hidden=!action;
  by('track').hidden=action;
  by('cast').hidden=action;
  entry.textContent=action?'Back to film':'3D orbit';
  renderFrame();
 };
 document.addEventListener('keydown',e=>{if(e.key.toLowerCase()==='o'&&!e.altKey&&!e.ctrlKey&&!e.metaKey&&!e.repeat&&e.target.tagName!=='SELECT')entry.click()});
 const fingers=new Map();
 const separation=()=>{const [[x,y],[u,v]]=fingers.values();return Math.hypot(u-x,v-y)+1};
 viewport.onpointerdown=e=>{viewport.setPointerCapture(e.pointerId);fingers.set(e.pointerId,[e.clientX,e.clientY])};
 viewport.onpointermove=e=>{
  const prior=fingers.get(e.pointerId);if(!prior)return;
  const dist=fingers.size===2?separation():0;
  fingers.set(e.pointerId,[e.clientX,e.clientY]);
  if(dist)zoom=limit(zoom*dist/separation(),.29,2.95);
  else{
   turn-=(e.clientX-prior[0])*5.8/viewport.clientWidth;
   tilt=limit(tilt+(e.clientY-prior[1])*3.1/viewport.clientHeight,-1.55-basePitch(),1.55-basePitch());
  }
  renderFrame();
 };
 viewport.onlostpointercapture=viewport.onpointercancel=viewport.onpointerup=e=>fingers.delete(e.pointerId);
 viewport.onwheel=e=>{e.preventDefault();zoom=limit(zoom*Math.exp(e.deltaY*.0012),.29,2.95);renderFrame()};
 viewport.ondblclick=reset;

 function viewer(el){
  const gl=el.getContext('webgl2',{antialias:true,alpha:false,preserveDrawingBuffer:true});
  if(!gl)throw Error('WebGL2 unavailable');
  const vertex=`#version 300 es
  precision highp float;
  layout(location=0) in vec3 p;
  layout(location=1) in vec3 n;
  layout(location=2) in vec4 r0;
  layout(location=3) in vec4 r1;
  layout(location=4) in vec4 r2;
  layout(location=5) in vec4 ink;
  uniform vec3 eye,center;
  uniform float aspect;
  out vec3 N,W;
  out vec4 color;
  void main(){
    vec4 q=vec4(p,1.);
    W=vec3(dot(q,r0),dot(q,r1),dot(q,r2));
    mat3 m=transpose(mat3(r0.xyz,r1.xyz,r2.xyz));
    N=normalize(transpose(inverse(m))*n);
    color=ink;
    vec3 d=normalize(center-eye),right=normalize(cross(d,vec3(0.,1.,0.))),up=cross(right,d);
    vec3 t=W-eye;
    float depth=dot(t,d);
    gl_Position=vec4((2.61/aspect)*dot(t,right),2.61*dot(t,up),depth*1.00010-.20001,depth);
  }`;
  const fragment=`#version 300 es
  precision highp float;
  in vec3 N,W;
  in vec4 color;
  uniform vec3 eye;

  out vec4 rgb;
  void main(){
    vec3 n=normalize(N),view=normalize(eye-W),albedo=color.rgb;
    float facing=abs(dot(view,n));
    float light=max(0.,dot(n,normalize(vec3(5.,10.,-5.))));
    float back=max(0.,dot(n,normalize(vec3(-1.,1.,1.))));
    float dist=length(eye-W);
    vec3 shine=mix(vec3(1.,.14,.38),vec3(.1,.87,1.),smoothstep(-.4,.4,W.x));
    vec3 outColor=albedo*(vec3(.58,.58,.77)+vec3(.57,.47,.36)*light+vec3(.11,.3,.48)*back);
    outColor+=pow(1.-facing,4.2)*shine*.32;
    outColor+=color.w*albedo*.51+vec3(.057)*max(0.,color.w-1.);
    float fog=1.-exp(-.00016*dist*dist);
    rgb=vec4(mix(outColor,vec3(.23,.17,.36),.34*fog),1.);
  }`;
  function link(vs,fs){
   const prog=gl.createProgram();
   for(const [kind,code] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
    const shader=gl.createShader(kind);gl.shaderSource(shader,code);gl.compileShader(shader);
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(prog,shader);gl.deleteShader(shader);
   }
   gl.linkProgram(prog);
   if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));
   return prog;
  }
  const program=link(vertex,fragment);
  const sky=link(`#version 300 es
    out vec2 uv;
    void main(){
     uv=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));gl_Position=vec4(uv*2.-1.,1.,1.);
    }`,`#version 300 es
    precision highp float;
    in vec2 uv;
    uniform float phase;
    out vec4 rgb;
    void main(){
      vec2 cell=(uv+vec2(phase,0.))*vec2(136.,58.);
      float noise=fract(sin(dot(floor(cell),vec2(61.18,137.05)))*7789.65);
      float star=smoothstep(.936,1.,noise)*(1.-smoothstep(.01,.101,length(fract(cell)-.5)));
      vec3 col=mix(vec3(.032,.04,.1),vec3(.26,.15,.32),exp(-pow(abs(uv.y-.34)*4.,2.)));
      rgb=vec4(col+star*vec3(.62,.53,.46),1.);
    }`);
  const uniforms=['eye','center'].map(n=>gl.getUniformLocation(program,n));
  const phase=gl.getUniformLocation(sky,'phase');
  const aspect=el.width/el.height;
  gl.useProgram(program);
  gl.uniform1f(gl.getUniformLocation(program,'aspect'),aspect);
  const raw=atob(orbitData.buffer);
  const bytes=new Uint8Array(raw.length);
  for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
  const instances=gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER,instances);
  gl.bufferData(gl.ARRAY_BUFFER,bytes,gl.STATIC_DRAW);
  const {cos,sin,PI}=Math;
  const tau=2*PI;
  const forms=new Map();
  function model(key){
   if(forms.has(key))return forms.get(key);
   const vertices=[];
   const sub=(a,b)=>a.map((x,i)=>x-b[i]);
   const tri=(p,q,r)=>{
    const a=sub(q,p),b=sub(r,p);
    let n=a.map((_,i)=>a[(i+1)%3]*b[(i+2)%3]-a[(i+2)%3]*b[(i+1)%3]);
    const d=Math.hypot(...n);
    if(d<1e-8)return;
    n=n.map(x=>x/d);
    for(const pt of [p,q,r])vertices.push(...pt,...n);
   };
   const quad=(a,b,c,d)=>{tri(a,b,c);tri(a,c,d)};
   if(key==='box'){
    for(let i=0;i<3;i++)for(const k of [-.5,.5]){
     const v=(x,y)=>{const p=[0,0,0];p[i]=k;p[(i+1)%3]=x;p[(i+2)%3]=y;return p};
     const side=Math.sign(k)*.5;
     quad(v(-.5,-side),v(.5,-side),v(.5,side),v(-.5,side));
    }
   }else if(key==='hoop'||key==='arc'||key==='spiral'){
    const sweep=key==='hoop'?1:key==='spiral'?2.125:.68;
    for(let j=0;j<64;j++){
     const p=(i,w)=>[w*cos(tau*i/64*sweep),w*sin(tau*i/64*sweep),key==='spiral'?i/64-.5:0];
     quad(p(j,.489),p(j,.5),p(j+1,.5),p(j+1,.489));
    }
   }else{
    const ring=(a,r,h)=>key==='needle'?[h,r*cos(a),r*sin(a)]:[r*cos(a),r*sin(a),h];
    const ball=key==='ball'||key==='fume',steps=ball?24:key==='shaft'?16:6;
    let profile=key==='shaft'?[[0,-.5],[.5,-.5],[.5,.5],[0,.5]]:key==='dart'?[[0,-.5],[.5,.36],[0,.5]]:[[0,-.5],[.5,0],[0,.5]];
    if(key==='needle')profile=[[0,-.5],[.022,-.5],[.5,.5],[0,.5]];
    if(key==='crag')profile=[[0,-.5],[.62,-.5],[.29,.5],[0,.5]];
    if(ball)profile=Array.from({length:15},(_,i)=>[.5*sin(i*PI/14),-.5*cos(i*PI/14)]);
    for(let j=0;j<steps;j++)for(let i=1;i<profile.length;i++){
     const a=j*tau/steps,b=(j+1)*tau/steps;
     quad(ring(a,...profile[i-1]),ring(b,...profile[i-1]),ring(b,...profile[i]),ring(a,...profile[i]));
    }
   }
   const vao=gl.createVertexArray();gl.bindVertexArray(vao);
   const buff=gl.createBuffer();
   gl.bindBuffer(gl.ARRAY_BUFFER,buff);
   gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STATIC_DRAW);
   for(const i of [0,1]){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,gl.FLOAT,false,24,i*12)}
   for(let i=2;i<=5;i++){gl.enableVertexAttribArray(i);gl.vertexAttribDivisor(i,1)}
   const form=[vao,vertices.length/6];
   forms.set(key,form);
   return form;
  }
  const batches=Object.entries(orbitData.frames).map(([key,range])=>{
   const [group,type]=key.split('-');return [group,...model(type),range]
  });
  gl.bindVertexArray(null);
  return f=>{
   // Center on the action independently of the keyed film camera.
   const focus=choices.get(look);
   const [cx,cy,cz,radius]=focus(f);
   const yaw=baseYaw()+turn;
   const pitch=basePitch()+tilt;
   const lens=2.61/Math.min(1,aspect);
   const dist=(radius+.32)*Math.hypot(lens,1)*zoom;
   const eye=[cx+dist*cos(pitch)*sin(yaw),cy+dist*sin(pitch),cz+dist*cos(pitch)*cos(yaw)];
   gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
   gl.disable(gl.DEPTH_TEST);gl.bindVertexArray(null);gl.useProgram(sky);
   gl.uniform1f(phase,-yaw*.37+f*.00008);gl.drawArrays(gl.TRIANGLES,0,3);
   gl.enable(gl.DEPTH_TEST);gl.useProgram(program);
   gl.uniform3fv(uniforms[0],eye);gl.uniform3f(uniforms[1],cx,cy,cz);
   gl.bindBuffer(gl.ARRAY_BUFFER,instances);
   for(const [group,vao,n,range] of batches){
    if(!range[f]||(!setVisible&&group==='stage')||(!effects&&group==='fx')||(!trail&&group==='paths'))continue;
    const [offset,count]=range[f];
    gl.bindVertexArray(vao);
    for(let i=0;i<4;i++)gl.vertexAttribPointer(i+2,4,gl.FLOAT,false,64,offset*64+i*16);
    gl.drawArraysInstanced(gl.TRIANGLES,0,n,count);
   }
  };
 }
})();
