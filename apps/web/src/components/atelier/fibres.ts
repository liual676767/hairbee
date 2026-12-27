import {
  BufferGeometry,
  Float32BufferAttribute,
  LineSegments,
  PerspectiveCamera,
  Scene,
  ShaderMaterial,
  WebGLRenderer,
} from "three";

// Hair ribbons follow the still photograph in normalized coordinates. z varies per strand.
export function createFibres(canvas: HTMLCanvasElement) {
  const context = canvas.getContext("webgl2", { alpha: true, antialias: true, powerPreference: "low-power" });
  if (!context) return;
  const renderer = new WebGLRenderer({ canvas, context, alpha: true });
  const camera = new PerspectiveCamera(53.13, 1, 0.1, 10);
  camera.position.z = 2;
  const scene = new Scene(),
    geometry = new BufferGeometry();
  const vertices: number[] = [];
  for (let j = 0; j < 32; j++) {
    for (let i = 0; i < 100; i++)
      for (let end = 0; end < 2; end++)
        vertices.push((i + end) / 100, j / 31, Math.sin(j * 43) * 0.12);
  }
  geometry.setAttribute("position", new Float32BufferAttribute(vertices, 3));
  const clock = { value: 0 };
  const material = new ShaderMaterial({
    uniforms: { t: clock },
    transparent: true,
    depthWrite: false,
    vertexShader: `
   uniform float t;
   varying vec2 uvHair;
   void main(){
    float x=position.x, f=position.y;
    float wave=sin(t*.54+f*3.+x*6.);
    float z=position.z+.04*wave;
    float y=.66+.07*sin(x*10.-1.4)-.58*smoothstep(.34+f*.08,.74+f*.03,x)
        +f*.18+.024*wave+.009*sin(f*123.);
    vec3 p=vec3((x-.5)*(2.-position.z),(.5-y)*(2.-position.z),z);
    gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
    uvHair=position.xy;
   }`,
    fragmentShader: `
   uniform float t;
   varying vec2 uvHair;
   void main(){
    float light=pow(max(0.,cos(uvHair.x*6.28-t*.68+uvHair.y*.6)),16.);
    gl_FragColor=vec4(mix(vec3(.86,.58,.29),vec3(1.,.93,.64),light),
      (.13+.58*light)*sin(uvHair.x*3.14159));
   }`,
  });
  const hair = new LineSegments(geometry, material);
  hair.frustumCulled = false;
  scene.add(hair);
  const size = new ResizeObserver(() => {
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    renderer.setSize(canvas.clientWidth, canvas.clientHeight, false);
  });
  size.observe(canvas);
  let frame = 0;
  let lastDraw = -Infinity;
  const draw = (ms: number) => {
    // Slow decorative highlights do not need a full refresh on 120/144 Hz screens.
    if (ms - lastDraw >= 1000 / 30 - 1) {
      clock.value = ms / 1000;
      renderer.render(scene, camera);
      lastDraw = ms;
    }
    frame = requestAnimationFrame(draw);
  };
  let inView = false;
  const sync = () => {
    cancelAnimationFrame(frame);
    if (inView && !document.hidden) frame = requestAnimationFrame(draw);
  };
  document.addEventListener("visibilitychange", sync);
  const visible = new IntersectionObserver(([entry]) => {
    inView = entry.isIntersecting;
    sync();
  });
  visible.observe(canvas);
  return () => {
    document.removeEventListener("visibilitychange", sync);
    visible.disconnect();
    size.disconnect();
    cancelAnimationFrame(frame);
    geometry.dispose();
    material.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
  };
}
