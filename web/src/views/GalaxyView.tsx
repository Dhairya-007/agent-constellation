import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import type { Agent, SessionData } from "../lib/types";
import type { Warp } from "../lib/warp";
import { SLOT_HEX } from "../lib/palette";
import { fmtClock, fmtDur } from "../lib/format";
import { REDUCED, sweep } from "../lib/signal";

/* The session as a tower of light. Angle and height both follow time, so one
   turn of the helix is the whole session; the main thread is the spine, and
   each subagent climbs its own orbit beside the ones that ran with it. */

type Props = {
  data: SessionData;
  agents: Agent[];
  warp: Warp;
  selected: string | null;
  hover: string | null;
  autoRotate: boolean;
  onAutoRotate: (on: boolean) => void;
  onHover: (a: Agent | null, e?: { clientX: number; clientY: number }) => void;
  onSelect: (id: string | null) => void;
  resetKey: number;
};

const HEIGHT = 1.5;
const TURN = Math.PI * 2 * 0.985;
const HOME = new THREE.Vector3(2.1, 1.15, 2.35);

function helix(r: number, u: number) {
  const a = -Math.PI / 2 + u * TURN;
  return new THREE.Vector3(r * Math.cos(a), (u - 0.5) * HEIGHT, r * Math.sin(a));
}

function glowTexture(inner = 0.18) {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d")!;
  const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, "rgba(255,255,255,1)");
  grd.addColorStop(inner, "rgba(255,255,255,.85)");
  grd.addColorStop(0.45, "rgba(255,255,255,.18)");
  grd.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function ringTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 64;
  const g = c.getContext("2d")!;
  g.strokeStyle = "#fff";
  g.lineWidth = 6;
  g.beginPath();
  g.arc(32, 32, 22, 0, Math.PI * 2);
  g.stroke();
  return new THREE.CanvasTexture(c);
}

type Item = {
  a: Agent; u0: number; u1: number; start: THREE.Vector3;
  tube: THREE.Mesh; hit: THREE.Mesh; star: THREE.Sprite; core: THREE.Sprite; ret: THREE.Sprite; thread: THREE.Line;
  segments: number; radial: number;
};

export function GalaxyView(props: Props) {
  const host = useRef<HTMLDivElement>(null);
  const labels = useRef<HTMLDivElement>(null);
  const live = useRef(props);
  live.current = props;
  const api = useRef<{ setFocus: () => void; flyTo: (id: string) => void; reset: () => void; setAuto: (on: boolean) => void } | null>(null);

  useEffect(() => {
    const el = host.current!, labelLayer = labels.current!;
    const { data, agents, warp } = live.current;
    const S = data.session;
    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
    renderer.setClearColor("#04050b");
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 0.95;
    el.prepend(renderer.domElement);

    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2("#04050b", 0.09);
    const camera = new THREE.PerspectiveCamera(42, 1, 0.01, 60);
    camera.position.copy(HOME);
    const yaw = new URLSearchParams(location.search).get("yaw");
    if (yaw) camera.position.applyAxisAngle(new THREE.Vector3(0, 1, 0), Number(yaw));
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.06;
    controls.rotateSpeed = 0.7;
    controls.zoomSpeed = 0.8;
    controls.minDistance = 0.9;
    controls.maxDistance = 9;
    controls.enablePan = true;
    controls.autoRotate = live.current.autoRotate && !REDUCED;
    controls.autoRotateSpeed = 0.45;
    controls.addEventListener("start", () => live.current.onAutoRotate(false));

    const composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    const bloom = new UnrealBloomPass(new THREE.Vector2(512, 512), 0.5, 0.35, 0.42);
    composer.addPass(bloom);
    composer.addPass(new OutputPass());

    const disposables: { dispose: () => void }[] = [];
    const keep = <T extends { dispose: () => void }>(x: T) => (disposables.push(x), x);
    const glow = keep(glowTexture()), softGlow = keep(glowTexture(0.04)), ringTex = keep(ringTexture());

    // dust: a sphere of faint stars for parallax
    {
      const n = 1400, pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) {
        const u = Math.random() * 2 - 1, th = Math.random() * Math.PI * 2, r = 3 + Math.random() * 12, q = Math.sqrt(1 - u * u);
        pos.set([r * q * Math.cos(th), r * u, r * q * Math.sin(th)], i * 3);
        const warm = Math.random() < 0.15;
        col.set(warm ? [1, 0.93, 0.8] : [0.78, 0.82, 1], i * 3);
      }
      const g = keep(new THREE.BufferGeometry());
      g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      g.setAttribute("color", new THREE.BufferAttribute(col, 3));
      const m = keep(new THREE.PointsMaterial({ size: 0.028, map: softGlow, vertexColors: true, transparent: true, opacity: 0.55, depthWrite: false, blending: THREE.AdditiveBlending }));
      scene.add(new THREE.Points(g, m));
    }

    // time levels and the clock path
    const levelMat = keep(new THREE.LineBasicMaterial({ color: "#8a90c8", transparent: true, opacity: 0.1 }));
    const baseMat = keep(new THREE.LineBasicMaterial({ color: "#8a90c8", transparent: true, opacity: 0.22 }));
    for (let i = 0; i <= 6; i++) {
      const y = (i / 6 - 0.5) * HEIGHT;
      const pts = Array.from({ length: 97 }, (_, k) => { const a = (k / 96) * Math.PI * 2; return new THREE.Vector3(1.1 * Math.cos(a), y, 1.1 * Math.sin(a)); });
      scene.add(new THREE.Line(keep(new THREE.BufferGeometry().setFromPoints(pts)), i === 0 ? baseMat : levelMat));
    }
    {
      const pts = Array.from({ length: 361 }, (_, k) => helix(1.1, k / 360));
      const g = keep(new THREE.BufferGeometry().setFromPoints(pts));
      const line = new THREE.Line(g, keep(new THREE.LineDashedMaterial({ color: "#c9ceff", dashSize: 0.02, gapSize: 0.035, transparent: true, opacity: 0.28 })));
      line.computeLineDistances();
      scene.add(line);
    }
    // a faint floor grid of concentric rings
    for (let k = 1; k <= 4; k++) {
      const r = k * 0.55, y = -HEIGHT / 2 - 0.001;
      const pts = Array.from({ length: 129 }, (_, i) => { const a = (i / 128) * Math.PI * 2; return new THREE.Vector3(r * Math.cos(a), y, r * Math.sin(a)); });
      scene.add(new THREE.Line(keep(new THREE.BufferGeometry().setFromPoints(pts)), keep(new THREE.LineBasicMaterial({ color: "#5e6ad2", transparent: true, opacity: 0.05 + 0.03 * (4 - k) }))));
    }

    // spine: the main thread
    const spine = new THREE.Mesh(
      keep(new THREE.CylinderGeometry(0.0055, 0.0055, HEIGHT, 12)),
      keep(new THREE.MeshBasicMaterial({ color: new THREE.Color("#aab1f5"), toneMapped: false })),
    );
    scene.add(spine);
    const coreMat = keep(new THREE.SpriteMaterial({ map: glow, color: "#8f97e6", blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, transparent: true }));
    const core = new THREE.Sprite(coreMat);
    core.scale.setScalar(0.2);
    scene.add(core);
    const topStar = new THREE.Sprite(coreMat);
    topStar.scale.setScalar(0.14);
    topStar.position.set(0, HEIGHT / 2, 0);
    scene.add(topStar);

    // the replay disc
    const disc = new THREE.Mesh(
      keep(new THREE.RingGeometry(0.0, 1.1, 96, 1)),
      keep(new THREE.MeshBasicMaterial({ color: "#5e6ad2", transparent: true, opacity: 0.07, side: THREE.DoubleSide, depthWrite: false })),
    );
    disc.rotation.x = -Math.PI / 2;
    const discEdge = new THREE.Line(
      keep(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 129 }, (_, i) => { const a = (i / 128) * Math.PI * 2; return new THREE.Vector3(1.1 * Math.cos(a), 0, 1.1 * Math.sin(a)); }))),
      keep(new THREE.LineBasicMaterial({ color: "#c9ceff", transparent: true, opacity: 0.6 })),
    );
    scene.add(disc, discEdge);

    // agents
    const depths = [...new Set(data.agents.map((a) => a.depth))].sort((x, y) => x - y);
    const lanesAt: Record<number, number> = {};
    for (const a of data.agents) lanesAt[a.depth] = Math.max(lanesAt[a.depth] ?? 0, a.lane + 1);
    let off = 0;
    const base: Record<number, number> = {};
    for (const d of depths) { base[d] = off; off += lanesAt[d] + 0.8; }
    const total = Math.max(off - 0.8, 1);
    const radius = (a: Agent) => (total <= 1 ? 0.62 : 0.34 + ((base[a.depth] + a.lane) / (total - 1)) * 0.68);
    const byId = Object.fromEntries(data.agents.map((a) => [a.id, a]));
    const hitMat = keep(new THREE.MeshBasicMaterial({ visible: false }));
    const items: Item[] = agents.map((a) => {
      const u0 = warp.f(a.start), u1 = Math.max(warp.f(a.end ?? a.start), u0 + 0.004), r = radius(a);
      const n = Math.max(8, Math.ceil((u1 - u0) * 300));
      const pts = Array.from({ length: n + 1 }, (_, i) => helix(r, u0 + ((u1 - u0) * i) / n));
      const curve = new THREE.CatmullRomCurve3(pts);
      const radial = 8;
      const color = new THREE.Color(SLOT_HEX[a.slot]);
      const tube = new THREE.Mesh(
        keep(new THREE.TubeGeometry(curve, n * 2, 0.0095, radial, false)),
        keep(new THREE.MeshBasicMaterial({ color: color.clone().multiplyScalar(1.25), toneMapped: false, transparent: true })),
      );
      const hit = new THREE.Mesh(keep(new THREE.TubeGeometry(curve, Math.max(4, n), 0.05, 5, false)), hitMat);
      hit.userData.id = a.id;
      const size = Math.max(0.07, Math.min(0.2, 0.05 + Math.sqrt(a.tokens.total) / 9000));
      const starMat = keep(new THREE.SpriteMaterial({ map: glow, color: color.clone().multiplyScalar(0.9), blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, transparent: true }));
      const star = new THREE.Sprite(starMat);
      star.position.copy(pts[0]);
      star.scale.setScalar(size * 1.6);
      star.userData.id = a.id;
      const coreS = new THREE.Sprite(keep(new THREE.SpriteMaterial({ map: glow, color: "#ffffff", blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, transparent: true })));
      coreS.position.copy(pts[0]);
      coreS.scale.setScalar(size * 0.38);
      const ret = new THREE.Sprite(keep(new THREE.SpriteMaterial({ map: ringTex, color, depthWrite: false, transparent: true })));
      ret.position.copy(pts[pts.length - 1]);
      ret.scale.setScalar(0.045);
      const par = a.parent === "main" ? null : byId[a.parent];
      const from = par ? helix(radius(par), u0) : new THREE.Vector3(0, (u0 - 0.5) * HEIGHT, 0);
      const thread = new THREE.Line(
        keep(new THREE.BufferGeometry().setFromPoints([from, pts[0]])),
        keep(new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.35 })),
      );
      scene.add(tube, hit, star, coreS, ret, thread);
      return { a, u0, u1, start: pts[0], tube, hit, star, core: coreS, ret, thread, segments: n * 2, radial };
    });
    const byItem = Object.fromEntries(items.map((it) => [it.a.id, it]));

    function applySweep(u: number) {
      for (const it of items) {
        const on = u >= it.u0;
        const p = it.u1 > it.u0 ? Math.min(1, Math.max(0, (u - it.u0) / (it.u1 - it.u0))) : on ? 1 : 0;
        const segs = Math.max(on ? 1 : 0, Math.round(it.segments * p));
        it.tube.geometry.setDrawRange(0, segs * it.radial * 6);
        it.star.visible = it.core.visible = it.thread.visible = on;
        it.ret.visible = p >= 1;
      }
      const y = (Math.min(u, 1) - 0.5) * HEIGHT;
      core.position.set(0, y, 0);
      disc.position.y = discEdge.position.y = y;
      disc.visible = discEdge.visible = u < 1;
    }
    applySweep(sweep.get());
    const unsub = sweep.subscribe(applySweep);

    function setFocus() {
      const { hover, selected } = live.current;
      const focus = hover || selected;
      for (const it of items) {
        const dim = !!focus && focus !== it.a.id;
        (it.tube.material as THREE.MeshBasicMaterial).opacity = dim ? 0.12 : 1;
        (it.star.material as THREE.SpriteMaterial).opacity = dim ? 0.15 : 1;
        (it.core.material as THREE.SpriteMaterial).opacity = dim ? 0.1 : 1;
        (it.thread.material as THREE.LineBasicMaterial).opacity = dim ? 0.05 : focus === it.a.id ? 0.8 : 0.35;
        (it.ret.material as THREE.SpriteMaterial).opacity = dim ? 0.15 : 1;
        const big = focus === it.a.id ? 1.5 : 1;
        it.star.scale.setScalar((it.star.userData.base ??= it.star.scale.x) * big);
      }
    }
    setFocus();

    // camera flights
    let flight: { from: THREE.Vector3; to: THREE.Vector3; tFrom: THREE.Vector3; tTo: THREE.Vector3; t0: number; dur: number } | null = null;
    function flyTo(id: string) {
      const it = byItem[id];
      if (!it) return;
      const p = it.start, dir = new THREE.Vector3(p.x, 0, p.z).normalize();
      if (!isFinite(dir.x)) dir.set(1, 0, 0);
      const to = new THREE.Vector3(dir.x * 2.3, p.y + 0.55, dir.z * 2.3);
      flight = { from: camera.position.clone(), to, tFrom: controls.target.clone(), tTo: new THREE.Vector3(p.x * 0.45, p.y, p.z * 0.45), t0: performance.now(), dur: REDUCED ? 1 : 1100 };
      controls.autoRotate = false;
      live.current.onAutoRotate(false);
    }
    function reset() {
      flight = { from: camera.position.clone(), to: HOME.clone(), tFrom: controls.target.clone(), tTo: new THREE.Vector3(), t0: performance.now(), dur: REDUCED ? 1 : 1000 };
    }
    api.current = { setFocus, flyTo, reset, setAuto: (on) => { controls.autoRotate = on && !REDUCED; } };

    // labels
    const tickEls = Array.from({ length: 7 }, (_, i) => {
      const d = document.createElement("div");
      d.className = "label3d tick";
      d.textContent = i === 0 ? "start " + fmtClock(S.start) : "+" + fmtDur(warp.inv(i / 6) - S.start);
      labelLayer.appendChild(d);
      return { d, p: helix(1.24, i / 6) };
    });
    const coreEl = document.createElement("div");
    coreEl.className = "label3d core";
    coreEl.textContent = "Main thread";
    labelLayer.appendChild(coreEl);
    const agentEls = items.map((it) => {
      const d = document.createElement("div");
      d.className = "label3d";
      d.textContent = it.a.description.length > 34 ? it.a.description.slice(0, 33) + "…" : it.a.description;
      labelLayer.appendChild(d);
      return { d, it, w: 0 };
    });
    const v = new THREE.Vector3();
    function place(d: HTMLElement, p: THREE.Vector3, dx = 0, dy = 0) {
      v.copy(p).project(camera);
      const w = el.clientWidth, h = el.clientHeight;
      if (v.z > 1 || v.z < -1) { d.style.opacity = "0"; return null; }
      const x = (v.x * 0.5 + 0.5) * w + dx, y = (-v.y * 0.5 + 0.5) * h + dy;
      d.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
      return [x, y] as const;
    }
    function updateLabels() {
      const { hover, selected } = live.current;
      const focus = hover || selected, u = sweep.get();
      for (const t of tickEls) { const r = place(t.d, t.p, -18, -7); if (r) t.d.style.opacity = "1"; }
      const r = place(coreEl, new THREE.Vector3(0, HEIGHT / 2 + 0.12, 0), -38, -8);
      if (r) coreEl.style.opacity = "1";
      const boxes: number[][] = [];
      const ordered = [...agentEls].sort((p, q) => Number(q.it.a.id === focus) - Number(p.it.a.id === focus));
      for (const L of ordered) {
        const show = u >= L.it.u0 && (L.it.a.id === focus || (!focus && items.length <= 16));
        if (!show) { L.d.style.opacity = "0"; continue; }
        const pos = place(L.d, L.it.start, 12, -8);
        if (!pos) continue;
        L.w ||= L.d.offsetWidth;
        const b = [pos[0], pos[1], pos[0] + L.w, pos[1] + 16];
        if (L.it.a.id !== focus && boxes.some((o) => b[0] < o[2] && o[0] < b[2] && b[1] < o[3] && o[1] < b[3])) { L.d.style.opacity = "0"; continue; }
        boxes.push(b);
        L.d.style.opacity = "1";
        L.d.classList.toggle("focus", L.it.a.id === focus);
      }
    }

    // picking
    const ray = new THREE.Raycaster();
    ray.params.Line = { threshold: 0.02 };
    const ndc = new THREE.Vector2();
    const targets = items.flatMap((it) => [it.hit, it.star]);
    function pick(e: PointerEvent | MouseEvent): Agent | null {
      const rect = renderer.domElement.getBoundingClientRect();
      ndc.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
      ray.setFromCamera(ndc, camera);
      const u = sweep.get();
      const hit = ray.intersectObjects(targets, false).find((h: THREE.Intersection) => u >= (byItem[h.object.userData.id]?.u0 ?? 2));
      return hit ? byItem[hit.object.userData.id].a : null;
    }
    let down: { x: number; y: number } | null = null;
    const onMove = (e: PointerEvent) => {
      if (down) return;
      const a = pick(e);
      renderer.domElement.style.cursor = a ? "pointer" : "grab";
      live.current.onHover(a, e);
    };
    const onDown = (e: PointerEvent) => { down = { x: e.clientX, y: e.clientY }; live.current.onHover(null); renderer.domElement.style.cursor = "grabbing"; };
    const onUp = (e: PointerEvent) => {
      if (down && Math.abs(e.clientX - down.x) + Math.abs(e.clientY - down.y) < 5) {
        const a = pick(e);
        live.current.onSelect(a ? a.id : null);
      }
      down = null;
      renderer.domElement.style.cursor = "grab";
    };
    const onLeave = () => live.current.onHover(null);
    const onDbl = () => reset();
    const cv = renderer.domElement;
    cv.style.cursor = "grab";
    cv.addEventListener("pointermove", onMove);
    cv.addEventListener("pointerdown", onDown);
    cv.addEventListener("pointerup", onUp);
    cv.addEventListener("pointerleave", onLeave);
    cv.addEventListener("dblclick", onDbl);

    const resize = () => {
      const w = el.clientWidth, h = el.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = w + "px";
      renderer.domElement.style.height = h + "px";
      composer.setSize(w, h);
      bloom.setSize(w, h);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    resize();

    let raf = 0;
    const tick = (t: number) => {
      if (flight) {
        const k = Math.min(1, (t - flight.t0) / flight.dur), e = 1 - Math.pow(1 - k, 3);
        camera.position.lerpVectors(flight.from, flight.to, e);
        controls.target.lerpVectors(flight.tFrom, flight.tTo, e);
        if (k >= 1) flight = null;
      }
      controls.update();
      const pulse = 0.19 + Math.sin(t / 600) * 0.012;
      core.scale.setScalar(pulse);
      composer.render();
      updateLabels();
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(raf);
      unsub();
      ro.disconnect();
      controls.dispose();
      cv.removeEventListener("pointermove", onMove);
      cv.removeEventListener("pointerdown", onDown);
      cv.removeEventListener("pointerup", onUp);
      cv.removeEventListener("pointerleave", onLeave);
      cv.removeEventListener("dblclick", onDbl);
      disposables.forEach((d) => d.dispose());
      composer.dispose();
      renderer.dispose();
      cv.remove();
      labelLayer.innerHTML = "";
      api.current = null;
    };
  }, [props.data, props.agents, props.warp]);

  useEffect(() => { api.current?.setFocus(); }, [props.hover, props.selected]);
  useEffect(() => { if (props.selected) api.current?.flyTo(props.selected); }, [props.selected]);
  useEffect(() => { api.current?.setAuto(props.autoRotate); }, [props.autoRotate]);
  useEffect(() => { if (props.resetKey) api.current?.reset(); }, [props.resetKey]);

  return (
    <div className="panel galaxy-panel" ref={host}>
      <div className="labels3d" ref={labels} />
      <div className="overlay-hint">
        <span><b>Drag</b> to orbit</span><span><b>Scroll</b> to zoom</span><span><b>Right-drag</b> to pan</span><span><b>Click</b> a star to fly to it</span>
      </div>
    </div>
  );
}
