/* The live portrait: one figure made of nothing but points of ink. avatar.js
   owns the page side (when to load, how far the scroll has come, when to run);
   this file owns the picture.

   How the drawing works. blender/avatar/scripts/points_from_master.mjs has
   thrown the points onto the detailed model and written down, for each, how much
   ink belongs there and how far it keeps from its neighbours. Here every point
   asks one question per frame: is the ink wanted at this spot, seen from this
   distance, dense enough to need me? Those that say yes are drawn, all much the
   same size. So the tone is made by how close the points stand, as a stippler
   makes it, and stays the same drawing from the whole figure to the face.

   Where a point is, is a function of three numbers from the scroll: build (dust
   to body), push (the camera comes in) and leave (body to dust again). Time adds
   only the idle clip, a slow drift in the dust and a slight tremble. */
import * as THREE from 'three';
import { GLTFLoader } from './vendor/three/GLTFLoader.js';
import { MeshoptDecoder } from './vendor/three/meshopt_decoder.module.js';

const GESTURES = ['Talk_with_Right_Hand_Open', 'Talk_with_Hands_Open', 'Listening_Gesture'];
const LOOK = [['Head', 0.56], ['neck', 0.28], ['Spine', 0.16]];
const LOOK_YAW = 0.62, LOOK_PITCH = 0.22;     // the whole chain, in radians
const FOV = 17;                               // a long lens: a portrait, not a game camera
const HOME_YAW = -0.13;                       // he stands a touch open to the text beside him
const ORBIT = 0.62;                           // the turn he makes while he is made
const DRAG = 0.0085, DRAG_MAX = 7;
const WHOLE = [-0.075, 1.035], BUST = [0.715, 1.022];   // what the camera frames, in heights of his own
const FINEST = 1.22;                          // CSS pixels between points where the ink is fullest
const TOUCHES = 7;                            // the pointer, and where it has just been

const clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
const smooth = (a, b, x) => THREE.MathUtils.smoothstep(x, a, b);
const ease = (dt, rate) => 1 - Math.exp(-dt * rate);

/* ---------------------------------------------------------------- shaders */

const COMMON = `
uniform mat4 uBones[JOINTS];
uniform float uTall, uBuild, uLeave, uFoot;
mat4 held(vec4 bone, vec4 share){ return uBones[int(bone.x)]*share.x+uBones[int(bone.y)]*share.y+uBones[int(bone.z)]*share.z+uBones[int(bone.w)]*share.w; }
float inBuild(float height, float chance){            // 0 dust, 1 in place: from the feet up, each in its own time
  float start=clamp(height*0.74+(chance-0.5)*0.30+0.06,0.0,1.0);
  return clamp((uBuild*1.42-start)/0.42,0.0,1.0);
}
float outBy(float height, float chance){              // 0 in place, 1 gone: loosened from below
  return clamp((uLeave*1.5-(chance*0.55+height*0.45))/0.5,0.0,1.0);
}
float margin(vec2 at){                                // thinned towards the sides and, close in, towards the foot: he is never cut off
  return smoothstep(0.0,0.10,0.5-abs(at.x)*0.5)*(1.0-uFoot+uFoot*smoothstep(0.0,0.30,at.y*0.5+0.5));
}
`;

const POINT_VERTEX = `
attribute vec4 _data, _bones, _weights; attribute vec3 _normal;
uniform vec3 uLow, uLight, uEye;
uniform vec2 uView;
uniform float uPen, uSpan, uNear, uFar, uLens, uFinest, uRatio, uTime, uTremble, uStageWidth;
uniform vec4 uTouch[TOUCHES];
uniform vec3 uInk, uBlue;
varying vec4 vColour; varying float vSize;
${COMMON}
uvec3 chance(uint n){ uvec3 v=uvec3(n,n*747796405u+2891336453u,n^0x9e3779b9u); v=v*1664525u+1013904223u; v.x+=v.y*v.z; v.y+=v.z*v.x; v.z+=v.x*v.y; v^=v>>16u; v.x+=v.y*v.z; v.y+=v.z*v.x; v.z+=v.x*v.y; return v; }
vec3 unit(uvec3 v){ return vec3(v>>8u)/16777216.0; }
void main(){
  vec3 r1=unit(chance(uint(gl_VertexID))), r2=unit(chance(uint(gl_VertexID)+7919u));
  vec3 rest=position*uSpan+uLow, normal0=normalize(_normal);
  float ink=_data.x/31.0, apart=uNear*pow(uFar/uNear,_data.y/255.0), pen=uNear*pow(uFar/uNear,_data.w/255.0);
  float hair=step(0.5,_data.z)*step(_data.z,1.5), ground=step(2.5,_data.z);
  mat4 m=held(_bones,_weights/63.0);
  vec3 home=(m*vec4(rest,1.0)).xyz, n=normalize(mat3(m)*normal0);
  home.y=mix(home.y,0.001,ground);

  // Where he comes from: motes in the air, most of them near where he is going to
  // stand, some anywhere on the stage, all drifting.
  float height=clamp(rest.y/uTall,0.0,1.0), q=inBuild(height,r1.x), e=q*q*q*(q*(q*6.0-15.0)+10.0);
  vec3 wide=vec3((r1.y-0.5)*uStageWidth,(r1.z*1.10-0.06)*uTall,(r2.x-0.5)*0.5*uTall);
  float spread=sqrt(-2.0*log(max(r1.y,0.0008)))*0.085*uTall;
  vec3 near=home+spread*vec3(1.15*cos(6.28*r1.z),0.9*sin(6.28*r1.z),r2.x*2.0-1.0);
  vec3 dust=mix(near,wide,step(0.66,fract(r2.z*7.0+r1.x)));
  dust+=0.022*uTall*vec3(sin(uTime*0.23+r2.y*6.28),sin(uTime*0.19+r2.z*6.28),cos(uTime*0.17+r1.x*6.28));
  float turn=(1.0-e)*(1.0-e)*(1.1+1.5*r2.y), cs=cos(turn), sn=sin(turn);
  vec3 p=mix(dust,home,e);
  float bow=sin(3.14159*e);
  p.xz=mix(p.xz,mat2(cs,-sn,sn,cs)*p.xz,bow);
  p.y+=bow*(r2.z-0.62)*0.16*uTall;

  // Where he goes: carried up and away from the text.
  float l=outBy(height,r2.x), away=l*l;
  float curl=r1.y*6.28+height*9.0+uTime*0.15;
  p+=away*uTall*(vec3(0.13,0.10,0.10)*(0.4+1.2*r1.z)+0.075*vec3(cos(curl),sin(curl*1.3),sin(curl)));

  vec4 view=viewMatrix*vec4(p,1.0);
  gl_Position=projectionMatrix*view;
  float scale=uLens/-view.z;                          // CSS pixels in a metre, here
  float facing=dot(n,normalize(uEye-p));
  float settled=e*(1.0-l);

  // The light stays with the page when he turns; the paper side stays paper.
  float lit=dot(n,uLight)-dot(normal0,uLight);
  ink=clamp(ink-lit*0.16*(1.0-0.5*hair)*(1.0-ground),0.0,1.0);
  float rim=smoothstep(0.52,0.04,facing)*(1.0-ground);
  ink=clamp(ink+rim*mix(0.10,0.05,hair)*settled,0.0,1.0);

  vec2 at=gl_Position.xy/gl_Position.w;
  vec2 px=(at*vec2(0.5,-0.5)+0.5)*uView;
  float edge=margin(at);
  ink*=mix(1.0,edge,settled);

  // Seen aslant, points crowd together; fewer are taken, or every dark edge would set solid.
  float crowd=mix(1.0,clamp(facing*1.15,0.16,1.0),0.85*(1.0-ground)*settled);
  float detail=min(1.0,pen/uPen), wanted=uFinest*detail/sqrt(max(ink*crowd,0.012)), here=apart*scale;
  float least=max(wanted,pen*scale/sqrt((ink+0.1)*crowd));    // as close as the file has them
  float seen=smoothstep(least*0.92,least*1.10,here);
  float size=mix(1.18,1.92,smoothstep(0.05,0.95,ink))*mix(1.0,0.74,(1.0-detail)*3.0)*min(1.45,least/wanted);
  float turned=mix(1.0,mix(smoothstep(-0.02-0.40*hair,0.16-0.26*hair,facing),1.0,ground),settled);   // hair behind him is behind his head already
  float alpha=seen*turned*mix(0.80,0.96,ink)*mix(0.45,1.0,edge);

  // In the air only one in several is there; the others come out on the way in.
  float mote=step(r2.y,0.12);
  alpha*=mix(mote*mix(0.26,0.66,r2.z),1.0,smoothstep(0.30,0.92,e));
  alpha*=1.0-smoothstep(0.25,1.0,l);
  alpha*=mix(1.0,smoothstep(-0.05,0.12,facing),clamp(uLeave*8.0,0.0,1.0)*(1.0-ground));   // no far side once the skin has begun to go
  alpha*=smoothstep(0.0,0.05,1.0-abs(at.y))*smoothstep(0.0,0.05,1.0-abs(at.x));
  alpha*=mix(1.0,smoothstep(0.0,0.42,1.0-abs(at.x))*smoothstep(0.0,0.30,1.0-abs(at.y)),1.0-e);
  size=mix(size,mix(1.2,2.6,r1.x*r1.x),mote*(1.0-e));

  // Slight tremble; then the pointer, which parts them and lets them close.
  px+=uTremble*vec2(sin(uTime*(1.1+r1.y)+r1.x*6.28),cos(uTime*(1.0+r1.z)+r2.x*6.28))*(0.16+0.22*(1.0-ink));
  vec2 moved=vec2(0.0);
  for(int i=0;i<TOUCHES;i++){
    vec4 t=uTouch[i]; if(abs(t.z)<0.004) continue;
    vec2 d=px-t.xy; float len=length(d)+0.001, k=max(0.0,1.0-len/t.w);
    moved+=d/len*t.z*k*k*(3.0-2.0*k)*t.w;
  }
  // No two give way alike: some hardly, some far, none quite straight.
  float yields=0.06+0.86*r2.y*r2.y+0.22*step(0.9,r1.z), veer=(r1.y-0.5)*2.2, vc=cos(veer), vs=sin(veer);
  moved=mat2(vc,-vs,vs,vc)*moved*yields;
  float far=length(moved), most=0.70*uTouch[0].w; if(far>most) moved*=most/far;
  px+=moved;
  gl_Position.xy=((px/uView-0.5)*vec2(2.0,-2.0))*gl_Position.w;
  gl_Position.z-=0.0012*gl_Position.w;                // a point is never hidden by the skin it sits on

  vec3 colour=mix(uInk,uBlue,max(smoothstep(0.05,0.5,far/most)*0.8*step(r1.z,0.30),step(r1.x,0.16)*(1.0-smoothstep(0.55,1.0,e)+smoothstep(0.0,0.4,l))));
#ifdef ACCENT
  // The few blue ones over the crown fire in passing waves, as the network's nodes do.
  float wave=sin(dot(rest,vec3(21.0,13.0,17.0))-uTime*0.9+r1.x*1.6), fire=pow(0.5+0.5*wave,5.0)*uTremble+0.35*(1.0-uTremble);
  colour=uBlue; size=mix(1.5,2.7,fire);
  alpha=smoothstep(0.12,0.55,facing)*mix(0.42,1.0,fire)*smoothstep(0.6,1.0,e)*(1.0-smoothstep(0.25,1.0,l))*smoothstep(2.6,3.6,here)*edge;
#endif
  if(alpha<0.012){ gl_Position=vec4(2.0,2.0,2.0,1.0); gl_PointSize=0.0; vColour=vec4(0.0); vSize=1.0; return; }
  vSize=size*uRatio; gl_PointSize=vSize+1.5;
  vColour=vec4(colour,alpha);
}`;

const POINT_FRAGMENT = `
varying vec4 vColour; varying float vSize;
void main(){
  float d=length(gl_PointCoord-0.5)*(vSize+1.5);
  float a=clamp(vSize*0.5-d+0.5,0.0,1.0);
  if(a<=0.0) discard;
  gl_FragColor=vec4(vColour.rgb,vColour.a*a);
}`;

/* His own skin, a few millimetres in. First to depth alone: it hides the arm
   behind the chest and the far side of his hair. Then as a breath of the page's
   paper, so that the sketch behind him does not run across his face. It is there
   where he is, and only while he is. */
const SKIN_VERTEX = `
attribute vec4 skinIndex, skinWeight; varying float vThere;
${COMMON}
void main(){
  float height=clamp(position.y/uTall,0.0,1.0);
  vThere=min(smoothstep(0.62,1.0,inBuild(height,0.62)),1.0-smoothstep(0.0,0.75,outBy(height,0.30)));
  gl_Position=projectionMatrix*viewMatrix*vec4((held(skinIndex,skinWeight)*vec4(position,1.0)).xyz,1.0);
#ifdef FILL
  vThere*=margin(gl_Position.xy/gl_Position.w);
#endif
}`;
const SKIN_FRAGMENT = `
varying float vThere; uniform vec3 uPaper;
void main(){
#ifdef FILL
  gl_FragColor=vec4(uPaper,0.86*vThere);
#else
  if(vThere<0.30) discard; gl_FragColor=vec4(0.0);
#endif
}`;

/* ------------------------------------------------------------------ scene */

export async function createAvatar(stage, options) {
  const { url, onLost, calm = false } = options;
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: false, powerPreference: 'high-performance' });
  const canvas = renderer.domElement;
  canvas.className = 'avatar-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  const cleanup = [];
  let disposed = false, active = false, raf = 0;
  const listen = (target, type, fn, opts) => { target.addEventListener(type, fn, opts); cleanup.push(() => target.removeEventListener(type, fn, opts)); };
  const trash = [];

  function dispose() {
    if (disposed) return;
    disposed = true; active = false;
    cancelAnimationFrame(raf);
    cleanup.forEach(f => f());
    trash.forEach(t => t.dispose());
    const gone = renderer.getContext().isContextLost();
    renderer.dispose(); if (!gone) renderer.forceContextLoss();   // hand the context back now, not at the next collection
    canvas.remove();
  }

  try {
    renderer.setClearColor(0x000000, 0);
    const css = getComputedStyle(stage);
    const token = (name, fallback) => new THREE.Color().setStyle(css.getPropertyValue(name).trim() || fallback, THREE.LinearSRGBColorSpace); // display values, written as they are

    const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(url);
    if (disposed) throw Error('Disposed while loading');

    /* The figure stands on a turntable: floor at y 0, hips over the axis. */
    const scene = new THREE.Scene(), table = new THREE.Group(), model = gltf.scene;
    scene.add(table); table.add(model);
    const bones = {}; let cloud = null, skin = null;
    model.traverse(o => { if (o.isBone) bones[o.name] = o; if (o.isPoints) cloud = o; if (o.isSkinnedMesh) skin = o; });
    const facts = cloud?.userData;
    if (!bones.Head || !bones.Hips || !skin || !facts?.spacing) throw Error('The model does not follow the avatar contract');
    const tall = facts.tall;

    const mixer = new THREE.AnimationMixer(model);
    const clip = name => THREE.AnimationClip.findByName(gltf.animations, name);
    const idle = clip('Idle') && mixer.clipAction(clip('Idle'));
    if (idle) idle.play();
    mixer.update(0);
    model.updateMatrixWorld(true);
    skin.skeleton.update();
    let sole = Infinity;
    { const v = new THREE.Vector3(); for (let i = 0; i < skin.geometry.attributes.position.count; i++) sole = Math.min(sole, skin.getVertexPosition(i, v).applyMatrix4(skin.matrixWorld).y); }
    const hips = bones.Hips.getWorldPosition(new THREE.Vector3());
    model.position.y -= sole - 0.002; model.position.x -= hips.x; model.position.z -= hips.z;
    model.updateMatrixWorld(true);
    if (idle) { const at = stance(clip('Idle')); for (const name of GESTURES) if (clip(name)) settleClip(clip(name), at); mixer.update(0); }

    /* Motion-capture clips do not all stand on the same spot: one of these is
       recorded half a metre to the side and turned away. Each gesture is moved
       to where the idle stands before it is ever played, so a cross-fade changes
       the pose and never the place. */
    function stance(c) {
      const probe = new THREE.AnimationMixer(model), a = new THREE.Vector3(), b = new THREE.Vector3(), sum = { x: 0, z: 0, s: 0, c: 0 }, N = 24;
      probe.clipAction(c).play();
      for (let i = 0; i < N; i++) {
        probe.setTime(c.duration * (i + 0.5) / N); model.updateMatrixWorld(true);
        bones.Hips.getWorldPosition(a); sum.x += a.x / N; sum.z += a.z / N;
        if (bones.LeftUpLeg && bones.RightUpLeg) { bones.LeftUpLeg.getWorldPosition(a).sub(bones.RightUpLeg.getWorldPosition(b)); const y = Math.atan2(-a.z, a.x); sum.s += Math.sin(y); sum.c += Math.cos(y); }
      }
      probe.stopAllAction(); probe.uncacheRoot(model);
      return { x: sum.x, z: sum.z, yaw: Math.atan2(sum.s, sum.c) };
    }
    function settleClip(c, home) {
      const at = stance(c), off = at.yaw - home.yaw, turnBy = Math.abs(off) > 0.2 ? -off : 0;
      if (!turnBy && Math.hypot(at.x - home.x, at.z - home.z) < 0.02 * tall) return;
      const parent = bones.Hips.parent, world = parent.matrixWorld, back = world.clone().invert();
      const pq = parent.getWorldQuaternion(new THREE.Quaternion()), ry = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), turnBy);
      const local = pq.clone().invert().multiply(ry).multiply(pq), v = new THREE.Vector3(), q = new THREE.Quaternion();
      for (const track of c.tracks) {
        if (track.name === 'Hips.position') for (let i = 0; i < track.values.length; i += 3) {
          v.fromArray(track.values, i).applyMatrix4(world);
          v.x -= at.x; v.z -= at.z; v.applyQuaternion(ry); v.x += home.x; v.z += home.z;
          v.applyMatrix4(back).toArray(track.values, i);
        }
        if (track.name === 'Hips.quaternion') for (let i = 0; i < track.values.length; i += 4) q.fromArray(track.values, i).premultiply(local).toArray(track.values, i);
      }
    }

    /* ---------------------------------------------------------- the points */
    const skeleton = skin.skeleton, data = cloud.geometry.attributes._data, total = data.count;
    const { lo: near, hi: far } = facts.spacing;
    // The file runs from coarse to fine, so "no finer than this" is a prefix of it.
    const level = spacing => 255 * Math.log(spacing / near) / Math.log(far / near), pen = Math.round(level(facts.fine.head)), upTo = new Uint32Array(513);
    for (let i = 0; i < total; i++) upTo[data.getY(i) + Math.max(0, pen - data.getW(i))]++;
    for (let l = 511; l >= 0; l--) upTo[l] += upTo[l + 1];
    const count = spacing => upTo[clamp(Math.floor(level(spacing)), 0, 511)];
    const uniforms = {
      uBones: { value: skeleton.boneMatrices }, uTall: { value: tall }, uBuild: { value: 0 }, uLeave: { value: 0 },
      uLow: { value: cloud.position.clone() }, uSpan: { value: cloud.scale.x }, uPen: { value: facts.fine.head }, uNear: { value: near }, uFar: { value: far },
      uLight: { value: new THREE.Vector3(-0.52, 0.60, 0.61).normalize() }, uEye: { value: new THREE.Vector3() }, uView: { value: new THREE.Vector2(1, 1) },
      uLens: { value: 1 }, uFinest: { value: FINEST }, uRatio: { value: 1 }, uTime: { value: 0 }, uFoot: { value: 0 }, uTremble: { value: calm ? 0 : 1 }, uStageWidth: { value: 1 },
      uTouch: { value: Array.from({ length: TOUCHES }, () => new THREE.Vector4(0, 0, 0, 1)) },
      uPaper: { value: token('--board', '#f8faf6') }, uInk: { value: token('--chalk', '#20363e') }, uBlue: { value: token('--chalk-blue', '#285ec7') },
    };
    const defines = { JOINTS: skeleton.bones.length, TOUCHES };
    const material = extra => { const m = new THREE.ShaderMaterial({ uniforms, defines: { ...defines, ...extra }, vertexShader: POINT_VERTEX, fragmentShader: POINT_FRAGMENT, transparent: true, depthWrite: false }); trash.push(m); return m; };
    const points = new THREE.Points(cloud.geometry, material());
    points.renderOrder = 2; trash.push(cloud.geometry);

    const chosen = [], where = cloud.geometry.attributes.position, up0 = facts.head.centre, high = facts.head.crown - up0[1];
    for (let i = 0; i < total; i++) {
      if (data.getZ(i) !== 1 || near * Math.pow(far / near, data.getY(i) / 255) < 0.0034 || (i * 2654435761 >>> 0) % 3) continue;
      const y = where.getY(i) * cloud.scale.x + cloud.position.y - up0[1];
      if (y > high * 0.5) chosen.push(i);
    }
    const crown = new THREE.BufferGeometry(); for (const [k, a] of Object.entries(cloud.geometry.attributes)) crown.setAttribute(k, a);
    crown.setIndex(chosen); trash.push(crown);
    const accents = new THREE.Points(crown, material({ ACCENT: 1 })); accents.renderOrder = 3;

    const veil = new THREE.ShaderMaterial({ uniforms, defines, vertexShader: SKIN_VERTEX, fragmentShader: SKIN_FRAGMENT, colorWrite: false, side: THREE.DoubleSide });
    const inside = new THREE.Mesh(skin.geometry, veil); inside.renderOrder = 0; trash.push(veil, skin.geometry);
    const paper = new THREE.ShaderMaterial({ uniforms, defines: { ...defines, FILL: 1 }, vertexShader: SKIN_VERTEX, fragmentShader: SKIN_FRAGMENT, transparent: true, depthWrite: false, side: THREE.DoubleSide });
    const fill = new THREE.Mesh(skin.geometry, paper); fill.renderOrder = 1; trash.push(paper);
    for (const o of [points, accents, inside, fill]) { o.frustumCulled = false; o.matrixAutoUpdate = false; scene.add(o); }
    cloud.removeFromParent(); skin.removeFromParent();

    /* ------------------------------------------------------------ camera */
    const camera = new THREE.PerspectiveCamera(FOV, 1, tall * 0.5, tall * 12);
    const view = { w: 1, h: 1 };
    let sharpest = 2, coarser = 1, slow = 0, counted = 0;   // what this device may spend; one that cannot keep up gets less
    let push = 0, build = 0, leave = 0, wantBuild = 0, wantPush = 0, wantLeave = 0, slip = 0;
    const HALF = Math.tan(THREE.MathUtils.degToRad(FOV / 2));
    function frame() {
      const p = push * push * (3 - 2 * push);
      const low = lerp(WHOLE[0], BUST[0], p), high = lerp(WHOLE[1], BUST[1], p);
      const need = Math.max((high - low) * tall, lerp(0.56, 0.26, p) * tall / camera.aspect);
      const distance = need / 2 / HALF, middle = (low + high) / 2 * tall;
      const lift = lerp(0.115, 0.03, p) * distance;    // a standing photographer, slightly above the belt; at his eyes for the face
      camera.position.set(0, middle + lift, Math.sqrt(distance * distance - lift * lift));
      camera.lookAt(0, middle, 0);
      camera.updateMatrixWorld();
      uniforms.uEye.value.copy(camera.position);
      uniforms.uLens.value = view.h / 2 / HALF;
      uniforms.uFoot.value = smooth(0.1, 0.8, push);
      uniforms.uStageWidth.value = (WHOLE[1] - WHOLE[0]) * tall * camera.aspect * 1.04;
      uniforms.uFinest.value = FINEST * coarser;
      points.geometry.setDrawRange(0, count(FINEST * coarser * 0.92 * (distance - 0.16 * tall) / uniforms.uLens.value));
    }

    /* ------------------------------------------------------------ motion */
    let time = 0, last = 0, frames = 0;
    let turn = 0, spin = 0, released = 0, gesture = null;
    const look = { x: 0, y: 0, tx: 0, ty: 0, amount: 0, want: 0 };
    let current = null, returning = false, queue = 0, plays = 0;
    const chain = LOOK.filter(([n]) => bones[n]).map(([n, w]) => ({ bone: bones[n], weight: w, base: bones[n].quaternion.clone() }));
    const pq = new THREE.Quaternion(), dq = new THREE.Quaternion(), rq = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), side = new THREE.Vector3(), from = new THREE.Vector3(), to = new THREE.Vector3();

    function play() {
      if (disposed) return null;
      const names = GESTURES.filter(clip);
      if (!names.length) return null;
      const name = names[queue++ % names.length];
      const next = mixer.clipAction(clip(name));
      next.reset(); next.setLoop(THREE.LoopOnce, 1); next.clampWhenFinished = true; next.enabled = true;
      const from = current || idle;
      next.play();
      if (from && from !== next) { next.setEffectiveWeight(1); from.crossFadeTo(next, 0.45, false); } else next.fadeIn(0.3);
      current = next; returning = false; plays++;
      wake();
      return name;
    }
    function settle() {                          // hand the last half second of a gesture back to the idle
      if (!current || returning) return;
      const left = current.getClip().duration - current.time;
      if (left > 0.6) return;
      returning = true;
      if (idle) { idle.enabled = true; idle.setEffectiveWeight(1); idle.play(); current.crossFadeTo(idle, 0.6, false); }
      const done = current; setTimeout(() => { if (current === done) { current = null; returning = false; } }, 650);
    }

    function lookAround(dt) {
      const facing = Math.cos(table.rotation.y - HOME_YAW);
      look.amount += (look.want * (current && !returning ? 0.5 : 1) - look.amount) * ease(dt, 3.2);
      look.x += (look.tx - look.x) * ease(dt, 6.5); look.y += (look.ty - look.y) * ease(dt, 6.5);
      // Where the clip has his head now; most of that is given up to meet the visitor's eye, or the pointer.
      let away = table.rotation.y, tilt = 0;
      if (bones.headfront) { bones.Head.getWorldPosition(from); bones.headfront.getWorldPosition(to).sub(from); away = Math.atan2(to.x, to.z); tilt = Math.atan2(to.y, Math.hypot(to.x, to.z)); }
      const seen = smooth(0.05, 0.7, facing);
      const yaw = clamp(look.x * LOOK_YAW * look.amount - away * 0.72, -LOOK_YAW, LOOK_YAW) * seen, pitch = (look.y * LOOK_PITCH * look.amount + clamp(tilt + 0.03, -0.45, 0.3) * 0.65) * seen;
      side.set(1, 0, 0).applyAxisAngle(up, table.rotation.y);
      for (const link of chain) {
        link.base.copy(link.bone.quaternion);
        link.bone.parent.getWorldQuaternion(pq);
        dq.setFromAxisAngle(up, yaw * link.weight).multiply(rq.setFromAxisAngle(side, pitch * link.weight));
        link.bone.quaternion.premultiply(pq).premultiply(dq).premultiply(pq.invert());
      }
    }

    /* The pointer among the points. Touch 0 is the pointer itself; the rest are
       places it has just left, each a small spring closing on its own. A pointer
       that rests lets him close again. */
    const finger = { x: 0, y: 0, tx: 0, ty: 0, on: false, still: 9, dropX: 0, dropY: 0 };
    const springs = Array.from({ length: TOUCHES }, () => ({ x: 0, y: 0, s: 0, v: 0 }));
    let nextDrop = 1;
    function stir(x, y) {                        // client pixels, or nothing when it has gone
      if (x === undefined || calm) { finger.on = false; return; }   // reduced motion: he stays whole
      const r = canvas.getBoundingClientRect(), px = x - r.left, py = y - r.top;
      const inside = px > 0 && py > 0 && px < r.width && py < r.height;
      if (!inside) { finger.on = false; return; }
      if (!finger.on) { finger.x = finger.dropX = px; finger.y = finger.dropY = py; }
      finger.on = true; finger.tx = px; finger.ty = py; finger.still = 0; wake();
    }
    function touch(dt) {
      const reach = clamp(Math.min(view.w, view.h) * 0.15, 48, 92), lead = springs[0];
      finger.still += dt;
      const k = ease(dt, 20), fx = finger.x, fy = finger.y;
      finger.x += (finger.tx - finger.x) * k; finger.y += (finger.ty - finger.y) * k;
      const pace = Math.hypot(finger.x - fx, finger.y - fy) / Math.max(dt, 0.001);
      const want = finger.on ? (0.30 + 0.70 * smooth(20, 420, pace)) * (gesture?.moved ? 0.25 : 1) * (1 - smooth(0.25, 1.1, finger.still)) : 0;
      lead.x = finger.x; lead.y = finger.y;
      if (finger.on && Math.hypot(finger.x - finger.dropX, finger.y - finger.dropY) > reach * 0.42) {
        const d = springs[nextDrop]; nextDrop = nextDrop % (TOUCHES - 1) + 1;
        d.x = finger.x; d.y = finger.y; d.s = lead.s * 0.8; d.v = 0; finger.dropX = finger.x; finger.dropY = finger.y;
      }
      const steps = Math.max(1, Math.ceil(dt / 0.012)), h = dt / steps;
      springs.forEach((s, i) => {
        const goal = i ? 0 : want, stiff = i ? 24 : goal > s.s ? 220 : 30, drag = i ? 4.9 : goal > s.s ? 24 : 6;
        for (let n = 0; n < steps; n++) { s.v += ((goal - s.s) * stiff - s.v * drag) * h; s.s += s.v * h; }
        if (!i && !want && Math.abs(s.s) + Math.abs(s.v) < 0.004) s.s = s.v = 0;
        uniforms.uTouch.value[i].set(s.x, s.y, s.s, reach);
      });
    }
    const stirred = () => springs.some(s => Math.abs(s.s) + Math.abs(s.v) * 0.2 > 0.004);

    function step(dt) {
      time += dt;
      const glide = (at, to, rate) => { const v = at + (to - at) * ease(dt, rate); return Math.abs(to - v) < 0.0004 ? to : v; };
      build = glide(build, wantBuild, 9); push = glide(push, wantPush, 6); leave = glide(leave, wantLeave, 12);
      uniforms.uBuild.value = clamp(build, 0, 1); uniforms.uLeave.value = clamp(leave, 0, 1);
      uniforms.uTime.value = calm ? 0 : time;

      // He turns on release for a while, then comes back to face the visitor.
      if (!gesture) {
        turn += spin * dt; spin *= Math.exp(-dt * 2.6);
        released += dt;
        if (released > 1.5) {
          const home = Math.round(turn / (Math.PI * 2)) * Math.PI * 2;
          slip += (1 - slip) * ease(dt, 1.6);
          turn += (home - turn) * ease(dt, 2.6 * slip);
          if (Math.abs(home - turn) < 0.0005) turn = 0;
        } else slip = 0;
      }
      table.rotation.y = HOME_YAW + ORBIT * (1 - smooth(0, 1, build)) + turn;

      for (const link of chain) link.bone.quaternion.copy(link.base);
      if (idle) idle.timeScale = calm ? 0 : lerp(0.35, 1, smooth(0.7, 1, build));
      mixer.update(dt);
      settle();
      lookAround(dt);
      touch(dt);
      frame();
      table.updateMatrixWorld(true);
      skeleton.update();
      renderer.render(scene, camera);
      frames++;
    }

    function tick(now) {
      raf = 0;
      if (!active || disposed) return;
      const dt = Math.min(Math.max((now - last) / 1000, 0.001), 0.05); last = now;
      slow += dt; counted++;
      if (counted === 45) {
        if (slow / counted > 0.028) { if (renderer.getPixelRatio() > 1.25) { sharpest = Math.max(1, renderer.getPixelRatio() - 0.5); resize(); } else coarser = Math.min(1.5, coarser + 0.12); }
        slow = counted = 0;
      }
      step(dt);
      if (!calm || busy()) raf = requestAnimationFrame(tick);
    }
    // With reduced motion nothing runs by itself: frames are drawn only to answer the visitor.
    let awake = 0;
    function busy() { return gesture || current || Math.abs(turn) > 0.001 || Math.abs(spin) > 0.001 || time < awake; }
    function wake() { awake = time + 1.6; if (active && !raf && !disposed) { last = performance.now(); raf = requestAnimationFrame(tick); } }

    /* ------------------------------------------------------------- input */
    listen(stage, 'pointerdown', e => {
      if (!active || e.button !== 0) return;
      gesture = { id: e.pointerId, x: e.clientX, x0: e.clientX, y0: e.clientY, t: e.timeStamp, moved: false };
      spin = 0; released = 0; wake();
      if (e.pointerType !== 'touch') stage.setPointerCapture(e.pointerId); else stir(e.clientX, e.clientY);
    });
    listen(stage, 'pointermove', e => {
      if (!gesture || gesture.id !== e.pointerId) return;
      if (e.pointerType === 'touch') stir(e.clientX, e.clientY);
      if (!gesture.moved && Math.abs(e.clientX - gesture.x0) > 6) { gesture.moved = true; gesture.x = e.clientX; stage.classList.add('is-turning'); try { stage.setPointerCapture(e.pointerId); } catch { /* already gone */ } }
      if (!gesture.moved) return;
      const dx = e.clientX - gesture.x, dt = Math.max(0.006, (e.timeStamp - gesture.t) / 1000);
      turn += dx * DRAG;
      spin = lerp(spin, clamp(dx * DRAG / dt, -DRAG_MAX, DRAG_MAX), 0.45);
      gesture.x = e.clientX; gesture.t = e.timeStamp; wake();
    }, { passive: true });
    const drop = e => {
      if (e.pointerType === 'touch') stir();
      if (!gesture || gesture.id !== e.pointerId) return;
      const held = gesture; gesture = null; released = 0;
      stage.classList.remove('is-turning');
      if (e.timeStamp - held.t > 90) spin = 0;    // held still before letting go
      if (e.type === 'pointerup' && !held.moved && Math.abs(e.clientY - held.y0) < 10) play();
      wake();
    };
    listen(stage, 'pointerup', drop); listen(stage, 'pointercancel', drop);
    listen(stage, 'keydown', e => {
      if (!active) return;
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { spin = clamp(spin + (e.key === 'ArrowLeft' ? -1 : 1) * 1.5, -DRAG_MAX, DRAG_MAX); released = 0; }
      else if ((e.key === 'Enter' || e.key === ' ') && !e.repeat) play();
      else if (e.key !== ' ') return;
      e.preventDefault(); wake();
    });
    listen(canvas, 'webglcontextlost', e => { e.preventDefault(); if (disposed) return; setActive(false); onLost?.(); });

    /* ------------------------------------------------------------ page API */
    const head = new THREE.Vector3();
    function gaze(x, y) {                        // pointer in client pixels, or nothing when it has left
      if (x === undefined) { look.want = 0; stir(); wake(); return; }
      stir(x, y);
      const r = canvas.getBoundingClientRect();
      bones.Head.getWorldPosition(head).project(camera);
      const hx = r.left + (head.x + 1) / 2 * r.width, hy = r.top + (1 - head.y) / 2 * r.height;
      const reach = Math.max(260, innerWidth * 0.34);
      look.tx = Math.tanh((x - hx) / reach * 1.15); look.ty = Math.tanh((y - hy) / reach * 1.1);
      look.want = 1; wake();
    }
    function fit(w, h, ratio) {                  // CSS pixels, and how many of the canvas's go into one
      view.w = w; view.h = h;
      renderer.setPixelRatio(ratio); renderer.setSize(w, h, false);
      uniforms.uView.value.set(w, h); uniforms.uRatio.value = ratio;
      camera.aspect = w / h; camera.updateProjectionMatrix();
    }
    function resize() {
      const w = Math.max(1, canvas.clientWidth), h = Math.max(1, canvas.clientHeight);
      const ratio = Math.min(devicePixelRatio || 1, sharpest);
      if (w === view.w && h === view.h && renderer.getPixelRatio() === ratio) return;
      fit(w, h, ratio);
      if (!disposed) step(0.0001);
    }
    function setProgress(b, p, l, now) {
      wantBuild = clamp(b, 0, 1); wantPush = clamp(p, 0, 1); wantLeave = clamp(l || 0, 0, 1);
      if (now) { build = wantBuild; push = wantPush; leave = wantLeave; }
      wake();
    }
    function setActive(value) {
      if (disposed || value === active) return;
      active = value;
      if (value) { last = performance.now(); if (!raf) raf = requestAnimationFrame(tick); } else { cancelAnimationFrame(raf); raf = 0; gesture = null; finger.on = false; stage.classList.remove('is-turning'); }
    }
    /* One still of a given state (blender/avatar/verification/make_poster.mjs):
       w x h pixels, drawn as it would stand on the page `wide` CSS pixels across. */
    function still(b, p, w, h, { wide = w / 2, leave: l = 0, yaw = 0, type = 'image/png', quality } = {}) {
      const was = [build, push, leave, wantBuild, wantPush, wantLeave];
      fit(wide, h * wide / w, w / wide);
      build = wantBuild = b; push = wantPush = p; leave = wantLeave = l; look.amount = look.want = 0; turn = yaw; released = 0; spin = 0;
      step(0.0001);
      const image = canvas.toDataURL(type, quality);
      [build, push, leave, wantBuild, wantPush, wantLeave] = was; turn = 0; view.w = 0; resize();
      return image;
    }

    stage.append(canvas);
    resize();
    await renderer.compileAsync(scene, camera);
    if (disposed) throw Error('Disposed while compiling');
    step(0.0001);
    const probe = () => ({
      active, frames, build, push, leave, want: [wantBuild, wantPush, wantLeave], turn, spin, yaw: table.rotation.y, look: [look.x * look.amount, look.y * look.amount], plays, playing: current?.getClip().name || null,
      tall, points: total, drawn: Math.min(total, points.geometry.drawRange.count), accents: chosen.length, stir: Math.max(...springs.map(s => Math.abs(s.s))), coarser,
      calls: renderer.info.render.calls, size: [canvas.width, canvas.height], ratio: renderer.getPixelRatio(), bones: Object.keys(bones).length, lost: renderer.getContext().isContextLost(),
    });
    return { canvas, setProgress, setActive, resize, gaze, play, still, dispose, probe, uniforms };
  } catch (error) {
    dispose();
    throw error;
  }
}
