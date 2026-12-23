import {
  CanvasTexture,
  LinearFilter,
  Mesh,
  OrthographicCamera,
  PlaneGeometry,
  Scene,
  ShaderMaterial,
  Vector2,
  WebGLRenderer,
} from "three";

const VERT = /* glsl */ `
  varying vec2 vUv;
  void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

/** Photo "cover" crop + depth parallax (the car, low in the frame, is nearer) + speed smear on scroll. */
const FRAG = /* glsl */ `
  uniform sampler2D uMap;
  uniform vec2 uRes, uImg, uMouse;
  uniform float uIntro, uScroll, uVel, uFocusY;
  varying vec2 vUv;

  float hash(float n) { return fract(sin(n * 91.345) * 47453.545); }

  void main() {
    float screen = uRes.x / uRes.y;
    float photo = uImg.x / uImg.y;
    vec2 size = screen > photo ? vec2(1.0, photo / screen) : vec2(screen / photo, 1.0);
    float near = smoothstep(0.75, 0.1, vUv.y);
    float zoom = 0.94 - uIntro * 0.12 - uScroll * 0.1;
    vec2 uv = (vUv - 0.5) * zoom + 0.5;
    uv = uv * size + (1.0 - size) * vec2(0.5, uFocusY);
    uv -= uMouse * vec2(0.012, 0.007) * mix(0.25, 1.0, near);

    // slats slide into place on arrival
    float slat = floor(vUv.y * 22.0);
    uv.x += (hash(slat) - 0.5) * uIntro * uIntro * 0.5;

    float smear = (abs(uVel) * 0.03 + uIntro * 0.05) * near;
    vec3 col = vec3(0.0);
    for (int i = 0; i < 8; i++) {
      float t = float(i) / 7.0 - 0.5;
      vec2 o = vec2(t * smear, 0.0);
      col.r += texture2D(uMap, uv + o * 1.25).r;
      col.g += texture2D(uMap, uv + o).g;
      col.b += texture2D(uMap, uv + o * 0.75).b;
    }
    gl_FragColor = vec4(col / 8.0, 1.0);
  }`;

export function startHero(canvas: HTMLCanvasElement, img: HTMLImageElement) {
  const renderer = new WebGLRenderer({ canvas, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));

  // copied to a canvas at its real size: an <img> in the page reports its displayed size to WebGL
  const photo = document.createElement("canvas");
  photo.width = img.naturalWidth;
  photo.height = img.naturalHeight;
  photo.getContext("2d")!.drawImage(img, 0, 0, photo.width, photo.height);
  const map = new CanvasTexture(photo);
  map.minFilter = LinearFilter;
  map.generateMipmaps = false;

  const uniforms = {
    uMap: { value: map },
    uRes: { value: new Vector2(1, 1) },
    uImg: { value: new Vector2(photo.width, photo.height) },
    uMouse: { value: new Vector2() },
    uIntro: { value: 1 },
    uScroll: { value: 0 },
    uVel: { value: 0 },
    // same framing as the CSS object-position (measured from the top there, from the bottom here)
    uFocusY: { value: 1 - 0.42 },
  };
  const geometry = new PlaneGeometry(2, 2);
  const material = new ShaderMaterial({ uniforms, vertexShader: VERT, fragmentShader: FRAG, depthTest: false });
  const scene = new Scene();
  scene.add(new Mesh(geometry, material));
  const camera = new OrthographicCamera();

  const resize = () => {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    uniforms.uRes.value.set(w, h);
  };
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();

  const mouse = new Vector2();
  const onMove = (e: PointerEvent) => mouse.set((e.clientX / innerWidth) * 2 - 1, 1 - (e.clientY / innerHeight) * 2);
  addEventListener("pointermove", onMove, { passive: true });

  let raf = 0;
  let last = performance.now();
  let lastY = scrollY;
  const frame = (now: number) => {
    raf = requestAnimationFrame(frame);
    const dt = Math.min((now - last) / 1000, 0.05);
    last = now;
    const vel = (scrollY - lastY) / innerHeight / Math.max(dt, 0.008);
    lastY = scrollY;
    uniforms.uVel.value += (Math.max(-3, Math.min(3, vel)) - uniforms.uVel.value) * (1 - Math.exp(-dt * 8));
    uniforms.uScroll.value = Math.min(scrollY / innerHeight, 1);
    uniforms.uIntro.value *= Math.exp(-dt * 3.2);
    uniforms.uMouse.value.lerp(mouse, 1 - Math.exp(-dt * 3));
    renderer.render(scene, camera);
    canvas.classList.add("is-on"); // only once there is a picture to show
  };

  // draw only while the hero is on screen
  const io = new IntersectionObserver(([entry]) => {
    cancelAnimationFrame(raf);
    if (!entry.isIntersecting) return;
    last = performance.now();
    lastY = scrollY;
    raf = requestAnimationFrame(frame);
  });
  io.observe(canvas);

  return () => {
    cancelAnimationFrame(raf);
    io.disconnect();
    observer.disconnect();
    removeEventListener("pointermove", onMove);
    geometry.dispose();
    material.dispose();
    map.dispose();
    renderer.dispose();
  };
}
