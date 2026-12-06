// The 3D scene of the home page: product cards around a wire sphere.
// Loaded on demand only (HeroStage), so no other page downloads three.js.
import {
  BackSide,
  BufferAttribute,
  BufferGeometry,
  CanvasTexture,
  Clock,
  DoubleSide,
  Group,
  IcosahedronGeometry,
  Mesh,
  MeshBasicMaterial,
  PerspectiveCamera,
  PlaneGeometry,
  Points,
  PointsMaterial,
  Quaternion,
  Raycaster,
  Scene,
  SRGBColorSpace,
  TorusGeometry,
  Vector2,
  Vector3,
  WebGLRenderer,
} from "three";

import { drawShape, EXAMPLES, PALETTES, roundRect } from "../../lib/art.ts";

export interface SceneOptions {
  host: HTMLElement;
  tip: HTMLElement;
  // "Mug · 1 450 DA", in the language of the page.
  label: (product: number) => string;
  price: (product: number) => string;
  onSelect: (product: number | null) => void;
  reduced: boolean;
  small: boolean;
}

export interface SceneHandle {
  clear: () => void;
  dispose: () => void;
}

interface Card {
  group: Group;
  front: Mesh<PlaneGeometry, MeshBasicMaterial>;
  back: MeshBasicMaterial;
  glow: MeshBasicMaterial;
  product: number;
  home: Vector3;
  homeTurn: Quaternion;
  scale: number;
  opacity: number;
  ping: number;
}

const RADIUS = 4.2;

function cardTexture(product: number, palette: number, index: number, price: string) {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 320;
  const c = canvas.getContext("2d")!;
  const [background, ink] = PALETTES[palette];
  roundRect(c, 0, 0, 256, 320, 22);
  c.fillStyle = background;
  c.fill();
  c.fillStyle = ink;
  // Left to right, or the groups of a number swap places.
  c.direction = "ltr";
  c.font = '500 13px "DM Mono", monospace';
  c.textAlign = "left";
  c.fillText(`DZ-${String(index + 1).padStart(2, "0")}`, 18, 29);
  drawShape(c, product, palette, 128, 138, 1);
  roundRect(c, 16, 258, 224, 46, 14);
  c.fillStyle = ink;
  c.fill();
  c.fillStyle = background;
  c.font = '600 24px "Readex Pro", sans-serif';
  c.textAlign = "center";
  c.textBaseline = "middle";
  c.fillText(price, 128, 282);
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

// Throws when the phone has no WebGL: the CSS cards stay.
export function createScene(options: SceneOptions): SceneHandle {
  const { host, tip, reduced, small } = options;
  const renderer = new WebGLRenderer({ antialias: !small, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, small ? 1.5 : 1.75));
  renderer.setClearColor(0x000000, 0);
  const canvas = renderer.domElement;
  canvas.setAttribute("aria-hidden", "true");
  host.appendChild(canvas);

  const scene = new Scene();
  const camera = new PerspectiveCamera(45, 1, 0.1, 100);
  const root = new Group();
  const tilt = new Group();
  const spin = new Group();
  scene.add(root);
  root.add(tilt);
  tilt.add(spin);

  const core = new Mesh(
    new IcosahedronGeometry(1.7, 1),
    new MeshBasicMaterial({ color: 0xffd84a, wireframe: true, transparent: true, opacity: 0.55 }),
  );
  const ringGeometry = new TorusGeometry(2.5, 0.014, 8, 120);
  const ringA = new Mesh(
    ringGeometry,
    new MeshBasicMaterial({ color: 0xf5f2e9, transparent: true, opacity: 0.7 }),
  );
  ringA.rotation.x = 1.2;
  const ringB = new Mesh(
    ringGeometry,
    new MeshBasicMaterial({ color: 0xff5a36, transparent: true, opacity: 0.75 }),
  );
  ringB.scale.setScalar(1.18);
  ringB.rotation.set(0.5, 0, 1);
  root.add(core, ringA, ringB);

  const dots = small ? 140 : 360;
  const positions = new Float32Array(dots * 3);
  for (let i = 0; i < dots; i++) {
    const r = 6 + Math.random() * 6;
    const a = Math.random() * Math.PI * 2;
    const b = Math.acos(2 * Math.random() - 1);
    positions.set(
      [r * Math.sin(b) * Math.cos(a), r * Math.cos(b), r * Math.sin(b) * Math.sin(a)],
      i * 3,
    );
  }
  const dustGeometry = new BufferGeometry();
  dustGeometry.setAttribute("position", new BufferAttribute(positions, 3));
  const dust = new Points(
    dustGeometry,
    new PointsMaterial({ color: 0xf5f2e9, size: 0.05, transparent: true, opacity: 0.55 }),
  );
  tilt.add(dust);

  const cards: Card[] = [];
  const fronts: Mesh[] = [];
  const geometry = new PlaneGeometry(1.5, 1.875);
  const glowGeometry = new PlaneGeometry(1.64, 2.02);
  const count = small ? 11 : 16;
  for (let i = 0; i < count; i++) {
    const product = i % EXAMPLES.length;
    const y = 1 - (2 * (i + 0.5)) / count;
    const r = Math.sqrt(1 - y * y);
    const angle = i * 2.39996;
    const home = new Vector3(Math.cos(angle) * r, y, Math.sin(angle) * r).multiplyScalar(RADIUS);
    const group = new Group();
    const palette = (i * 2 + Math.floor(i / 5)) % PALETTES.length;
    const front = new Mesh(
      geometry,
      new MeshBasicMaterial({
        map: cardTexture(product, palette, i, options.price(product)),
        transparent: true,
      }),
    );
    const back = new MeshBasicMaterial({ color: 0x0e1473, transparent: true, side: BackSide });
    const glow = new MeshBasicMaterial({
      color: 0xffd84a,
      transparent: true,
      opacity: 0,
      depthWrite: false,
      side: DoubleSide,
    });
    const halo = new Mesh(glowGeometry, glow);
    halo.position.z = -0.01;
    group.add(halo, new Mesh(geometry, back), front);
    group.position.copy(home);
    group.lookAt(home.clone().multiplyScalar(2));
    front.userData.index = i;
    cards.push({
      group,
      front,
      back,
      glow,
      product,
      home,
      homeTurn: group.quaternion.clone(),
      scale: 1,
      opacity: 1,
      ping: 0,
    });
    fronts.push(front);
    spin.add(group);
  }

  const pointer = new Vector2(9, 9);
  const raycaster = new Raycaster();
  const inverse = new Quaternion();
  const center = new Vector3();
  const clock = new Clock();
  let hover: Card | null = null;
  let chosen: Card | null = null;
  let running = false;
  let visible = true;
  let frameId = 0;
  let lastPing = 0;
  let baseScale = 1;

  // k = 1 jumps straight to the end: used when motion is reduced.
  function place(k: number, dt: number) {
    spin.updateMatrixWorld(true);
    spin.getWorldQuaternion(inverse);
    inverse.invert();
    for (const card of cards) {
      const selected = card === chosen;
      let position = card.home;
      let turn = card.homeTurn;
      let scale = 1;
      if (selected) {
        position = spin.worldToLocal(center.set(0, 0, 3.5));
        turn = inverse;
        scale = 1.6 / baseScale;
      } else if (card === hover) {
        scale = 1.12;
      }
      card.group.position.lerp(position, k);
      card.group.quaternion.slerp(turn, k);
      card.scale += (scale - card.scale) * k;
      card.group.scale.setScalar(card.scale);
      card.opacity += ((chosen && !selected ? 0.3 : 1) - card.opacity) * k;
      card.front.material.opacity = card.opacity;
      card.back.opacity = card.opacity;
      card.ping = Math.max(0, card.ping - dt * 0.9);
      const lit = card === hover || selected ? 1 : 0;
      card.glow.opacity = Math.max(lit, card.ping * 0.8) * card.opacity;
    }
  }

  const render = () => renderer.render(scene, camera);

  function still() {
    place(1, 0);
    render();
  }

  function frame() {
    if (!running) return;
    frameId = requestAnimationFrame(frame);
    const dt = Math.min(clock.getDelta(), 0.05);
    const t = clock.elapsedTime;
    const k = 1 - Math.exp(-dt * 6);
    const inside = pointer.x < 2;
    tilt.rotation.y += ((inside ? pointer.x * 0.45 : 0) - tilt.rotation.y) * k * 0.6;
    tilt.rotation.x += ((inside ? -pointer.y * 0.25 : 0) - tilt.rotation.x) * k * 0.6;
    spin.rotation.y += dt * (chosen ? 0.03 : 0.12);
    core.rotation.y += dt * 0.35;
    core.rotation.x += dt * 0.12;
    core.scale.setScalar(1 + Math.sin(t * 2) * 0.015);
    ringA.rotation.z += dt * 0.5;
    ringB.rotation.z -= dt * 0.4;
    dust.rotation.y += dt * 0.02;
    if (t - lastPing > 2.2) {
      lastPing = t;
      cards[Math.floor(Math.random() * cards.length)].ping = 1;
    }
    place(k, dt);
    render();
  }

  function start() {
    if (running || reduced || !visible || document.hidden) return;
    running = true;
    clock.getDelta();
    frame();
  }

  function stop() {
    running = false;
    cancelAnimationFrame(frameId);
  }

  function layout() {
    const w = host.clientWidth;
    const h = host.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    // The whole sphere of cards fits in the narrow side of the box.
    const half = Math.tan((camera.fov * Math.PI) / 360);
    camera.position.z = Math.max(12, (RADIUS + 0.9) / (half * Math.min(camera.aspect, 1)));
    baseScale = 1;
    if (!running) still();
  }

  function pick(event: PointerEvent | MouseEvent) {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    pointer.set((x / rect.width) * 2 - 1, -(y / rect.height) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    const hit = raycaster.intersectObjects(fronts)[0];
    hover = hit ? cards[hit.object.userData.index as number] : null;
    canvas.style.cursor = hover ? "pointer" : "";
    return { x, y };
  }

  function move(event: PointerEvent) {
    const { x, y } = pick(event);
    if (hover && event.pointerType === "mouse") {
      tip.textContent = options.label(hover.product);
      tip.style.left = `${x}px`;
      tip.style.top = `${y}px`;
      tip.classList.add("on");
    } else {
      tip.classList.remove("on");
    }
    if (!running) still();
  }

  function leave() {
    pointer.set(9, 9);
    hover = null;
    tip.classList.remove("on");
    if (!running) still();
  }

  function click(event: MouseEvent) {
    pick(event);
    chosen = hover && hover !== chosen ? hover : null;
    options.onSelect(chosen ? chosen.product : null);
    if (!running) still();
  }

  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerleave", leave);
  canvas.addEventListener("click", click);
  const resize = new ResizeObserver(layout);
  resize.observe(host);
  // Nothing moves while the scene is off screen or the tab is hidden.
  const seen = new IntersectionObserver((entries) => {
    visible = entries[0].isIntersecting;
    if (visible) start();
    else stop();
  });
  seen.observe(host);
  const visibility = () => (document.hidden ? stop() : start());
  document.addEventListener("visibilitychange", visibility);

  layout();
  still();
  start();

  return {
    clear() {
      chosen = null;
      if (!running) still();
    },
    dispose() {
      stop();
      resize.disconnect();
      seen.disconnect();
      document.removeEventListener("visibilitychange", visibility);
      scene.traverse((object) => {
        if (object instanceof Mesh || object instanceof Points) {
          object.geometry.dispose();
          const material = object.material as MeshBasicMaterial;
          material.map?.dispose();
          material.dispose();
        }
      });
      renderer.dispose();
      // Frees the context at once: the page can be opened again many times.
      renderer.forceContextLoss();
      canvas.remove();
    },
  };
}
