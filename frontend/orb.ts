// Recovery orb: ribbons of light in a glowing volume that beats at your resting heart rate.
// Shader ported from Pulsr (github.com/0xCodez/pulsr, docs/design/pulsr-iris.html, MIT © 0xCodez).
import { esc, fmt } from './ui';

const PAL: Record<string, string[]> = {
 high: ['#2FD4FF', '#2EF2A0', '#7B6CFF', '#FFB25B'],
 medium: ['#FFD84D', '#FF8A3D', '#FF5FA2', '#7B6CFF'],
 low: ['#FF4D6A', '#FF8A3D', '#B44BFF', '#FF2D9B'],
 none: ['#3D7BFF', '#FF4FD8', '#2FE6FF', '#FF8A1F'],
};
const SCALE = 1.8;
const VS = `attribute vec2 a;varying vec2 vUv;void main(){vUv=a*.5+.5;gl_Position=vec4(a,0.,1.);}`;
const FS=`precision highp float;
varying vec2 vUv;
uniform vec2 uRes;uniform float uTime,uBeat,uLight,uWarp,uBody,uFeather,uSpread,uFog,uRibbon,uVolume,uRim,uWidth;
uniform vec3 uC0,uC1,uC2,uC3;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);vec2 u=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1.,0.)),u.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.,1.)),u.x),u.y);}
float fbm(vec2 p){return (noise(p)*.5+noise(p*2.03+vec2(1.7,9.2))*.25)/.75;}
float band(vec2 q,float t,float amp,float fr,float sp,float ph,float th,float w){
  float x=q.x;
  float env=pow(clamp(1.-x*x*mix(1.,.85,w),0.,1.),mix(1.35,.7,w));
  float y0=env*(amp*sin(fr*x+t*sp+ph)+amp*mix(.38,.45,w)*sin(fr*mix(2.1,1.9,w)*x-t*sp*1.35+ph*1.7));
  float h=th*mix(1.,1.25,w)*(.6+.4*sin(1.3*x+t*.75+ph))*mix(env,.45+.55*env,w)+mix(.012,.02,w);
  float d=(q.y-y0)/h;
  float crest=exp(-d*d*mix(1.5,1.15,w));
  float under=q.y<y0?exp((q.y-y0)/(h*3.2+.03))*mix(.42,.32,w):exp(-(q.y-y0)/(h*1.4))*.1*w;
  return (crest+under)*mix(env,.35+.65*env,w);
}
void main(){
  vec2 p=(vUv*2.-1.)*${SCALE.toFixed(2)};
  float t=uTime;
  float r=length(p);
  vec2 q=p*(1.+.22*min(r,1.)*min(r,1.));
  vec2 wv=vec2(fbm(q*.85+vec2(t*.16,-t*.1)),fbm(q*.85+vec2(-t*.12,t*.14)+4.));
  q+=(wv-.5)*.42*uWarp;
  vec2 qb=vec2(q.x*uWidth,q.y);
  float e=.75+.3*uBeat;
  float amp=mix(.24,.26,uWarp)*e;
  vec3 L=uC0*band(qb,t,amp,2.3,.85,0.,.15,uWarp)
        +uC1*band(qb,t,amp*.85,2.9,-.7,1.9,.13,uWarp)
        +uC2*band(qb,t,amp*1.1,1.9,.52,3.7,.11,uWarp)
        +uC3*band(qb,t,amp*.65,3.4,1.05,5.2,.075,uWarp)*.7;
  L*=uRibbon;
  // drifting colour clouds
  vec3 F=vec3(0.);
  for(int k=0;k<3;k++){float fk=float(k);
    vec2 c=vec2(.42*sin(t*.29+fk*2.1),.26*cos(t*.25+fk*1.7)-.04);
    vec3 ck=k==0?uC0:(k==1?uC1:uC2);
    F+=ck*exp(-dot(q-c,q-c)*mix(2.2,1.3,step(.3,uFog)));}
  L+=F*uFog;
  float lum=dot(L,vec3(.3333));
  L+=vec3(1.)*smoothstep(1.15,2.6,lum)*.55*uRibbon;
  L*=.78+.36*uBeat;
  // soft spherical mask: no hard rim, it dissolves
  float m=1.-smoothstep(1.-uFeather*.55,1.+uFeather,r);
  vec3 tint=(uC0+uC1+uC2)*.3333;
  // the sphere exists only as light: a luminous volume and a soft coloured edge glow, no outline
  float ang=atan(p.y,p.x);
  vec3 spectral=.55+.45*cos(6.2831*(vec3(0.,.33,.67)+ang*.32+t*.03));
  float side=exp(-pow(p.y*2.2,2.));
  float vol=pow(clamp(1.-r/(1.+uFeather*.35),0.,1.),1.15)*(.75-.25*p.y);
  L+=mix(tint,vec3(1.),.15)*vol*uVolume;
  L+=mix(spectral,tint,.4)*exp(-pow((r-.96)/.11,2.))*uRim*(.35+.65*side)*(.8+.4*uBeat);
  // the glow that leaks into the screen
  float glow=exp(-pow(max(r-.15,0.)/uSpread,1.6))*(1.-smoothstep(${(SCALE*.78).toFixed(2)},${SCALE.toFixed(2)},r));
  float gA=glow*mix(.30,.22,uLight)*(.7+.5*uBeat);
  vec3 light=L*m;
  float lA=clamp(max(max(light.r,light.g),light.b),0.,1.);
  if(uLight>.5){ light*=1.05; lA=clamp(lA*1.1,0.,1.); }
  // premultiplied: light over glow
  vec3 col=light+tint*gA*(1.-lA);
  float a=lA+gA*(1.-lA);
  gl_FragColor=vec4(min(col,vec3(1.)),clamp(a,0.,1.));
}`;
const HALO = { warp: 0, feather: .35, spread: .6, fog: .08, ribbon: 1, volume: .22, rim: .38, width: 1 };
const rgb = (h: string) => { const n = parseInt(h.slice(1), 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };

/** Markup for the orb; mountOrb() fills the canvas after render. */
export function orbView(score: number | null, rhr: number | null, label: string): string {
 const zone = score == null ? 'none' : score >= 67 ? 'high' : score >= 34 ? 'medium' : 'low';
 return `<div class="orb" data-zone="${zone}" data-bpm="${Math.round(rhr || 55)}"><div class="orb-glow"></div><div class="orb-label"><strong>${score == null ? '—' : fmt(score)}<small>%</small></strong><span>${esc(label)}</span></div></div>`;
}

// One canvas + GL context for the app's lifetime: render() replaces innerHTML every refresh,
// and recreating WebGL contexts each time would hit the browser's context limit.
let canvas: HTMLCanvasElement | null = null, gl: WebGLRenderingContext | null = null, U: Record<string, WebGLUniformLocation | null> = {};
let pal = PAL.none.map(rgb), period = 60 / 55, running = false;

function init(): boolean {
 canvas = document.createElement('canvas');
 gl = canvas.getContext('webgl', { premultipliedAlpha: true, alpha: true, antialias: false });
 if (!gl) return false;
 const sh = (type: number, src: string) => { const s = gl!.createShader(type)!; gl!.shaderSource(s, src); gl!.compileShader(s); if (!gl!.getShaderParameter(s, gl!.COMPILE_STATUS)) throw new Error(gl!.getShaderInfoLog(s) || 'shader'); return s; };
 const prog = gl.createProgram()!; gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog); gl.useProgram(prog);
 gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
 const loc = gl.getAttribLocation(prog, 'a'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
 for (const n of ['uRes', 'uTime', 'uBeat', 'uLight', 'uWarp', 'uBody', 'uFeather', 'uSpread', 'uFog', 'uRibbon', 'uVolume', 'uRim', 'uWidth', 'uC0', 'uC1', 'uC2', 'uC3']) U[n] = gl.getUniformLocation(prog, n);
 return true;
}

// Lub-dub: a strong beat at 0 and a softer one 0.3 s later.
function beat(t: number) { const ph = ((t % period) + period) % period, g = (x: number, c: number, w: number) => Math.exp(-(((x - c) / w) ** 2)); return Math.min(1, g(ph, 0, .07) + g(ph, period, .07) + .55 * g(ph, .3, .08)); }

function draw(t: number) {
 if (!gl || !canvas) return;
 const w = canvas.width, b = beat(t);
 gl.viewport(0, 0, w, w); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
 gl.uniform2f(U.uRes, w, w); gl.uniform1f(U.uTime, t); gl.uniform1f(U.uBeat, b); gl.uniform1f(U.uLight, 0);
 gl.uniform1f(U.uWarp, HALO.warp); gl.uniform1f(U.uFeather, HALO.feather); gl.uniform1f(U.uSpread, HALO.spread); gl.uniform1f(U.uFog, HALO.fog);
 gl.uniform1f(U.uRibbon, HALO.ribbon); gl.uniform1f(U.uVolume, HALO.volume); gl.uniform1f(U.uRim, HALO.rim); gl.uniform1f(U.uWidth, HALO.width);
 gl.uniform3fv(U.uC0, pal[0]); gl.uniform3fv(U.uC1, pal[1]); gl.uniform3fv(U.uC2, pal[2]); gl.uniform3fv(U.uC3, pal[3]);
 gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
}

export function mountOrb(root: ParentNode) {
 const host = root.querySelector<HTMLElement>('.orb');
 if (!host || (!canvas && !init())) return; // no WebGL: the CSS glow alone stays
 pal = PAL[host.dataset.zone || 'none'].map(rgb);
 period = 60 / Math.max(35, Math.min(120, Number(host.dataset.bpm) || 55));
 const px = Math.min(800, Math.round(host.clientWidth * SCALE * Math.min(2, devicePixelRatio || 1)));
 if (canvas!.width !== px) canvas!.width = canvas!.height = px;
 host.prepend(canvas!);
 host.classList.add('gl');
 if (matchMedia('(prefers-reduced-motion: reduce)').matches) { draw(2.2); return; }
 if (running) return;
 running = true;
 let last = 0;
 const loop = (ts: number) => {
  if (!canvas!.isConnected) { running = false; return; } // left Home: stop until the next mount
  if (ts - last > 30 && !document.hidden) { last = ts; draw(ts / 1000); }
  requestAnimationFrame(loop);
 };
 requestAnimationFrame(loop);
}
