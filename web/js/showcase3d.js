// SPDX-License-Identifier: MPL-2.0
// True-to-Photo 3D M-VAVE FM-1 (Cream-Chocolate Edition) & Cinematic Close-Up Tutorial Animation
// Matches the real hardware 1:1: 2x2 left knobs (MASTER/SELECT/PRESETS/ALGORITHM), OCT-/OCT+,
// center-left rounded square IPS screen, KNOB1..4 over 2x6 recessed silicone matrix,
// and 27 capsule-pill silicone keys with glowing center LED slits!

import * as THREE from "../vendor/three.module.min.js";
import { ChiptuneEngine } from "./showcase_audio.js?v=24";

const TOTAL_DUR = 35.0;

const CHAPTERS = [
  { id: "game",     start: 0.0,  end: 5.5  },
  { id: "rec",      start: 5.5,  end: 10.5 },
  { id: "clumsy",   start: 10.5, end: 15.0 },
  { id: "fluent",   start: 15.0, end: 19.5 },
  { id: "alberti",  start: 19.5, end: 23.2 },
  { id: "counter",  start: 23.2, end: 26.8 },
  { id: "ornament", start: 26.8, end: 30.5 },
  { id: "montage",  start: 30.5, end: 35.0 }
];

const CAPTIONS = {
  zh: {
    game:     { tag: "01 玩遊戲",        text: "裝進多款 8-Bit 卡帶，左下方向、右下 B/A 開玩！" },
    rec:      { tag: "02 REC 錄 A-B",   text: "按兩下 REC，立刻定格成無限 A-B 音樂循環！" },
    clumsy:   { tag: "03 轉慢練琴 💦",   text: "轉 SELECT 降速 60% 不變調 — 剛開始彈錯也超好玩！" },
    fluent:   { tag: "03 變超順了 ✨",   text: "跟著發光膠囊鍵彈兩遍，馬上流暢跟上主旋律！" },
    alberti:  { tag: "04 OCT- 低音伴奏", text: "按 OCT- 移低八度，幫原曲加上彈跳阿貝提伴奏！" },
    counter:  { tag: "04 同八度對位",    text: "同八度跟著亮燈即興對位，跟原曲一搭一唱！" },
    ornament: { tag: "04 OCT+ 華麗裝飾", text: "按 OCT+ 彈出閃亮高音裝飾音，變身雙手演奏家！" },
    montage:  { tag: "🍄 裝好就能玩",    text: "玩遊戲・錄 A-B・光鍵盤即興，一台 FM-1 全搞定！" }
  },
  en: {
    game:     { tag: "01 PLAY",          text: "Pack 8-bit classics — play right on the tactile FM-1 keys!" },
    rec:      { tag: "02 REC A-B",       text: "Love the BGM? Tap REC twice to lock an endless A-B loop!" },
    clumsy:   { tag: "03 SLOW DOWN 💦",  text: "Turn SELECT to 60% (same pitch!) — clumsy tries are fun!" },
    fluent:   { tag: "03 NAILED IT ✨",  text: "Follow the glowing capsule keys and nail the melody!" },
    alberti:  { tag: "04 OCT- BASS",     text: "Tap OCT- for a bouncy Alberti bass groove underneath!" },
    counter:  { tag: "04 COUNTERPOINT",  text: "Weave playful counterpoint harmonies beside the lead!" },
    ornament: { tag: "04 OCT+ SPARKLE",  text: "Tap OCT+ for sparkling high-octave ornamental runs!" },
    montage:  { tag: "🍄 PLAY & JAM",    text: "Play games, loop BGM & jam along — all inside FM-1!" }
  },
  ja: {
    game:     { tag: "01 ゲームプレイ",  text: "名作 8-Bit カセットを保存、そのまま鍵盤で遊べる！" },
    rec:      { tag: "02 REC A-B録音",  text: "好きなBGMで REC を2回押すだけで無限 A-B ループ！" },
    clumsy:   { tag: "03 スロー練習 💦", text: "SELECT で 60% スロー（音程そのまま）— 失敗も楽しい！" },
    fluent:   { tag: "03 スラスラ ✨",   text: "光るカプセル鍵盤を追えば、すぐメロディを弾きこなせる！" },
    alberti:  { tag: "04 OCT- 伴奏",    text: "OCT- で低音へ移動、弾むアルベルティ伴奏をプラス！" },
    counter:  { tag: "04 即興ハモリ",    text: "同じオクターブで原曲と掛け合うおしゃれな対位法！" },
    ornament: { tag: "04 OCT+ 装飾音",  text: "OCT+ でキラキラ高音オブリガートを重ねて華やかに！" },
    montage:  { tag: "🍄 遊んで弾こう",  text: "遊ぶ・録る・光る鍵盤でセッション、FM-1 1台で完結！" }
  }
};

function lerp(a, b, t) { return a + (b - a) * t; }
function clamp01(v) { return Math.max(0, Math.min(1, v)); }

function makeRoundedRectShape(w, h, r) {
  const s = new THREE.Shape();
  const x = -w / 2, y = -h / 2;
  const rr = Math.min(r, w / 2, h / 2);
  s.moveTo(x + rr, y);
  s.lineTo(x + w - rr, y);
  s.quadraticCurveTo(x + w, y, x + w, y + rr);
  s.lineTo(x + w, y + h - rr);
  s.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
  s.lineTo(x + rr, y + h);
  s.quadraticCurveTo(x, y + h, x, y + h - rr);
  s.lineTo(x, y + rr);
  s.quadraticCurveTo(x, y, x + rr, y);
  return s;
}

function makeGlowTexture(hexColor = "#ffffff") {
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 64;
  const g = c.getContext("2d");
  const grad = g.createRadialGradient(32, 32, 2, 32, 32, 31);
  grad.addColorStop(0.0, hexColor);
  grad.addColorStop(0.32, hexColor + "bb");
  grad.addColorStop(0.66, hexColor + "33");
  grad.addColorStop(1.0, hexColor + "00");
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.needsUpdate = true;
  return tex;
}

function makeLabelTex(text, color = "#544238", fontSize = 26) {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 64;
  const g = c.getContext("2d");
  g.clearRect(0, 0, 256, 64);
  g.fillStyle = color;
  g.font = `800 ${fontSize}px -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif`;
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(text, 128, 34);
  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}

function makeEmojiSpriteTex(symbol, bgHex, fgHex) {
  const c = document.createElement("canvas");
  c.width = 96;
  c.height = 96;
  const g = c.getContext("2d");
  if (bgHex) {
    g.fillStyle = bgHex;
    g.beginPath();
    g.roundRect(10, 14, 76, 68, 20);
    g.fill();
    g.lineWidth = 6;
    g.strokeStyle = "#3d2820";
    g.stroke();
  }
  g.fillStyle = fgHex || "#3d2820";
  g.font = "900 44px -apple-system, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(symbol, 48, 50);
  const tex = new THREE.CanvasTexture(c);
  tex.needsUpdate = true;
  return tex;
}

function buildStudioEnvMap(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color("#fbf2e5");

  const addPanel = (col, pos, rot, scale) => {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(scale[0], scale[1]),
      new THREE.MeshBasicMaterial({ color: col, side: THREE.DoubleSide })
    );
    m.position.set(...pos);
    m.rotation.set(...rot);
    envScene.add(m);
  };
  addPanel("#ffffff", [0, 8, 2], [Math.PI / 2, 0, 0], [18, 12]);
  addPanel("#ffe8c8", [-10, 4, 4], [0, Math.PI / 2, 0], [10, 8]);
  addPanel("#e0f1ff", [10, 5, -2], [0, -Math.PI / 2, 0], [10, 8]);
  addPanel("#ffe0d6", [0, 3, -10], [0, 0, 0], [14, 6]);

  const rt = pmrem.fromScene(envScene, 0.04);
  pmrem.dispose();
  return rt.texture;
}

/* ---- Dynamic 240x240 Pixel Art IPS Screen Renderer ---- */
class Screen240 {
  constructor() {
    this.canvas = document.createElement("canvas");
    this.canvas.width = 240;
    this.canvas.height = 240;
    this.ctx = this.canvas.getContext("2d");
    this.ctx.imageSmoothingEnabled = false;
    this.tex = new THREE.CanvasTexture(this.canvas);
    this.tex.minFilter = THREE.NearestFilter;
    this.tex.magFilter = THREE.NearestFilter;
    this.tex.colorSpace = THREE.SRGBColorSpace;
  }

  draw(chapterId, t, chapterT, pulse, speedPct, isWrong) {
    const g = this.ctx;
    if (chapterId === "game" || (chapterId === "rec" && chapterT < 2.5)) {
      this.drawPlatformer(g, t, chapterId === "rec", chapterT);
    } else if (chapterId === "montage") {
      this.drawMontage(g, t, chapterT, pulse);
    } else {
      this.drawJamStudio(g, chapterId, t, pulse, speedPct, isWrong);
    }
    this.tex.needsUpdate = true;
  }

  drawPlatformer(g, t, isRec, recT) {
    g.fillStyle = "#5cc4ff";
    g.fillRect(0, 0, 240, 240);

    const cx = -((t * 36) % 280);
    g.fillStyle = "#ffffff";
    for (let i = 0; i < 3; i++) {
      const bx = ((cx + i * 110 + 300) % 300) - 40;
      g.fillRect(bx, 28 + (i % 2) * 18, 42, 16);
      g.fillRect(bx + 8, 18 + (i % 2) * 18, 26, 12);
    }

    const scroll = (t * 68) % 240;
    const blockX = ((220 - scroll + 240) % 240) - 24;
    g.fillStyle = "#f2a922";
    g.fillRect(blockX, 108, 24, 24);
    g.fillStyle = "#ffe57a";
    g.fillRect(blockX + 3, 111, 18, 18);
    g.fillStyle = "#9c5600";
    g.fillRect(blockX + 9, 115, 6, 10);

    const pipeX = ((330 - scroll * 1.15 + 280) % 280) - 36;
    g.fillStyle = "#18964e";
    g.fillRect(pipeX, 148, 36, 52);
    g.fillStyle = "#2ed174";
    g.fillRect(pipeX - 4, 138, 44, 14);
    g.fillStyle = "#96ffc4";
    g.fillRect(pipeX + 2, 140, 8, 10);
    g.fillRect(pipeX + 4, 152, 6, 44);

    g.fillStyle = "#c95b32";
    g.fillRect(0, 196, 240, 44);
    g.fillStyle = "#f08c54";
    const brickOff = -((t * 68) % 24);
    for (let x = brickOff; x < 264; x += 24) {
      g.fillRect(x, 198, 20, 18);
      g.fillRect(x + 12, 220, 20, 18);
    }

    const jumpPhase = (t * 1.85) % 1;
    const jumpY = jumpPhase < 0.45 ? Math.sin((jumpPhase / 0.45) * Math.PI) * 54 : 0;
    const hx = 68, hy = Math.round(166 - jumpY);
    g.fillStyle = "#e03148";
    g.fillRect(hx, hy, 22, 9);
    g.fillRect(hx - 2, hy + 5, 28, 4);
    g.fillStyle = "#ffe0bd";
    g.fillRect(hx + 2, hy + 9, 18, 11);
    g.fillStyle = "#221a28";
    g.fillRect(hx + 13, hy + 12, 4, 4);
    g.fillStyle = "#2a6ef2";
    g.fillRect(hx + 2, hy + 20, 18, 10);

    const coinY = 78 + Math.sin(t * 7) * 6;
    const coinW = Math.max(4, Math.round(Math.abs(Math.cos(t * 8)) * 14));
    g.fillStyle = "#ffd633";
    g.fillRect(156 - coinW / 2, coinY, coinW, 18);

    g.fillStyle = "rgba(24,20,30,0.68)";
    g.fillRect(0, 0, 240, 24);
    g.fillStyle = "#fff8ee";
    g.font = "900 13px monospace";
    g.fillText("WORLD 1-1    ★ 024", 12, 16);

    if (isRec) {
      const blink = Math.floor(recT * 5) % 2 === 0;
      g.fillStyle = "rgba(180,22,42,0.9)";
      g.fillRect(18, 34, 204, 34);
      g.fillStyle = blink ? "#ff5c72" : "#fff";
      g.beginPath();
      g.arc(38, 51, 7, 0, Math.PI * 2);
      g.fill();
      g.fillStyle = "#fff8ee";
      g.font = "900 15px monospace";
      g.fillText(recT < 1.3 ? "REC POINT A..." : "REC A -> B !", 56, 56);
    }
  }

  drawJamStudio(g, chapterId, t, pulse, speedPct, isWrong) {
    const isMoody = chapterId === "alberti" || chapterId === "counter";
    g.fillStyle = isMoody ? "#151226" : "#1b1418";
    g.fillRect(0, 0, 240, 240);

    g.fillStyle = isMoody ? "#4a2c8a" : "#b81d31";
    g.fillRect(0, 0, 240, 32);
    g.fillStyle = "#fff7e0";
    g.font = "900 14px monospace";
    g.fillText(isMoody ? "CASTLE JAM · MINOR" : "JAM STUDIO · LOOP", 12, 21);

    g.fillStyle = "#2b2024";
    g.fillRect(10, 42, 108, 72);
    g.strokeStyle = "#e8b438";
    g.lineWidth = 2;
    g.strokeRect(10, 42, 108, 72);
    g.fillStyle = "#ffd966";
    g.font = "900 22px monospace";
    g.fillText(`${Math.round(speedPct)}%`, 24, 76);
    g.fillStyle = "#8ff5c6";
    g.font = "800 12px monospace";
    const subTag =
      chapterId === "clumsy" ? (isWrong ? "OOPS! TRY!" : "PRACTICE...") :
      chapterId === "fluent" ? "NICE! SYNC!" :
      chapterId === "alberti" ? "OCT- BASS" :
      chapterId === "counter" ? "MID IMPROV" :
      chapterId === "ornament" ? "OCT+ RUNS!" : "LOOP A<->B";
    g.fillText(subTag, 18, 101);

    const voices = [
      { lbl: "LEAD", col: "#ff6e84", x: 126, y: 42 },
      { lbl: "HARM", col: "#f5c842", x: 181, y: 42 },
      { lbl: "BASS", col: "#5cc4ff", x: 126, y: 80 },
      { lbl: "DRUM", col: "#4be39c", x: 181, y: 80 }
    ];
    voices.forEach((v, i) => {
      g.fillStyle = "#2c2227";
      g.fillRect(v.x, v.y, 49, 34);
      g.strokeStyle = v.col;
      g.lineWidth = 2;
      g.strokeRect(v.x, v.y, 49, 34);
      const lvl = 0.25 + 0.75 * Math.abs(Math.sin(t * (5 + i * 2) + pulse));
      g.fillStyle = v.col;
      g.fillRect(v.x + 4, v.y + 22, Math.round(41 * lvl), 8);
      g.fillStyle = "#fff";
      g.font = "800 10px monospace";
      g.fillText(v.lbl, v.x + 8, v.y + 15);
    });

    const knobs = [
      { n: "K1 WAVE", v: 0.72, c: "#ff7a90" },
      { n: "K2 BIT",  v: 0.88, c: "#ffd966" },
      { n: "K3 LED1", v: 0.30, c: "#5cc4ff" },
      { n: "K4 REV",  v: 0.52, c: "#4be39c" }
    ];
    knobs.forEach((k, i) => {
      const kx = 10 + i * 57;
      g.fillStyle = "#2b2228";
      g.fillRect(kx, 126, 51, 74);
      const bh = Math.round(42 * k.v);
      g.fillStyle = k.c;
      g.fillRect(kx + 12, 180 - bh, 27, bh);
      g.fillStyle = "#e8dfee";
      g.font = "800 9px monospace";
      g.fillText(k.n, kx + 5, 195);
    });

    g.fillStyle = "#362930";
    g.fillRect(0, 212, 240, 28);
    g.fillStyle = "#ffe58f";
    g.font = "800 11px monospace";
    g.fillText("[PLAY] GAME   [REC] NEW A-B", 16, 230);
  }

  drawMontage(g, t, ct, pulse) {
    const bgCols = ["#c82538", "#2d7cf2", "#1eb57e", "#eab32e"];
    g.fillStyle = bgCols[Math.floor(ct * 2.5) % bgCols.length];
    g.fillRect(0, 0, 240, 240);

    g.fillStyle = "rgba(255,255,255,0.22)";
    for (let i = 0; i < 12; i++) {
      g.fillRect(((i * 24 + Math.floor(t * 48)) % 264) - 24, 12, 12, 12);
      g.fillRect(((i * 24 - Math.floor(t * 48) + 264) % 264) - 24, 216, 12, 12);
    }

    const s = 1 + pulse * 0.14;
    g.save();
    g.translate(120, 108);
    g.scale(s, s);
    g.fillStyle = "#ffffff";
    g.fillRect(-38, -38, 76, 76);
    g.fillStyle = "#d92b42";
    g.fillRect(-26, -24, 52, 26);
    g.fillStyle = "#ffffff";
    g.fillRect(-16, -18, 10, 10);
    g.fillRect(6, -18, 10, 10);
    g.fillStyle = "#ffe2bc";
    g.fillRect(-16, 2, 32, 20);
    g.fillStyle = "#221a28";
    g.fillRect(-9, 8, 5, 8);
    g.fillRect(5, 8, 5, 8);
    g.restore();

    g.fillStyle = "#fff";
    g.font = "900 18px monospace";
    g.textAlign = "center";
    g.fillText("PLAY · REC · JAM!", 120, 194);
    g.textAlign = "left";
  }
}

/* ---- Cute 3D Voxel Companions (Pixel Mushroom & Golden Star) ---- */
function buildVoxelMushroom() {
  const grp = new THREE.Group();
  const voxel = (x, y, z, col, s = 0.082) => {
    const m = new THREE.Mesh(
      new THREE.BoxGeometry(s, s, s),
      new THREE.MeshStandardMaterial({ color: col, roughness: 0.38, metalness: 0.05 })
    );
    m.position.set(x * s, y * s, z * s);
    m.castShadow = true;
    grp.add(m);
  };
  for (let x = -1; x <= 1; x++) {
    for (let z = -1; z <= 1; z++) {
      voxel(x, 0, z, "#ffe5c4");
      voxel(x, 1, z, "#ffe5c4");
    }
  }
  voxel(-0.6, 1.05, 1.15, "#2b1e1a", 0.052);
  voxel( 0.6, 1.05, 1.15, "#2b1e1a", 0.052);
  for (let x = -2; x <= 2; x++) {
    for (let z = -2; z <= 2; z++) {
      if (Math.abs(x) === 2 && Math.abs(z) === 2) continue;
      const isSpot = (Math.abs(x) === 1 && z === 2) || (x === 0 && z === -2) || (Math.abs(x) === 2 && z === 0);
      voxel(x, 2, z, isSpot ? "#ffffff" : "#e33248");
    }
  }
  for (let x = -1; x <= 1; x++) {
    for (let z = -1; z <= 1; z++) {
      voxel(x, 3, z, (x === 0 && z === 0) ? "#ffffff" : "#e33248");
    }
  }
  return grp;
}

function buildVoxelStar() {
  const grp = new THREE.Group();
  const s = 0.072;
  const mat = new THREE.MeshStandardMaterial({ color: "#ffd538", emissive: "#e89a00", emissiveIntensity: 0.25, roughness: 0.28, metalness: 0.15 });
  const coords = [
    [0, 3], [-1, 2], [0, 2], [1, 2],
    [-2, 1], [-1, 1], [0, 1], [1, 1], [2, 1],
    [-1, 0], [0, 0], [1, 0],
    [-2, -1], [-1, -1], [1, -1], [2, -1]
  ];
  coords.forEach(([x, y]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(s, s, s * 1.4), mat);
    m.position.set(x * s, y * s, 0);
    m.castShadow = true;
    grp.add(m);
  });
  const eyeMat = new THREE.MeshBasicMaterial({ color: "#2b1e1a" });
  [-0.55, 0.55].forEach((ex) => {
    const e = new THREE.Mesh(new THREE.BoxGeometry(0.034, 0.072, 0.02), eyeMat);
    e.position.set(ex * s, 0.9 * s, s * 0.78);
    grp.add(e);
  });
  return grp;
}

/* ---- Main True-to-Photo 3D FM-1 Showcase Controller (No Manual Drag — Pure Cinematic Close-Ups!) ---- */
export class FM1Showcase3D {
  constructor(mountEl, opts = {}) {
    this.mountEl = mountEl;
    this.onCaption = opts.onCaption || (() => {});
    this.onChapterChange = opts.onChapterChange || (() => {});
    this.lang = opts.lang || "zh";

    this.running = false;
    this.rafId = 0;
    this.time = 0;
    this.lastFrameMs = 0;
    this.curChapterIdx = -1;

    this.audio = new ChiptuneEngine();
    this.screen240 = new Screen240();
    this.particles = [];

    this.initScene();
    this.buildRealFM1();
    this.buildCompanions();
    this.resize();
  }

  initScene() {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color("#fff6ea");
    this.scene.fog = new THREE.Fog("#fff6ea", 9.0, 18);

    this.camera = new THREE.PerspectiveCamera(32, 1, 0.1, 40);
    this.camera.position.set(0.0, 2.95, 3.85);
    this.camTarget = new THREE.Vector3(0, 0.04, 0.05);
    this.camGoalPos = this.camera.position.clone();
    this.camGoalTarget = this.camTarget.clone();

    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.06;
    this.renderer.domElement.style.width = "100%";
    this.renderer.domElement.style.height = "100%";
    this.renderer.domElement.style.display = "block";
    this.mountEl.appendChild(this.renderer.domElement);

    this.scene.environment = buildStudioEnvMap(this.renderer);

    const hemi = new THREE.HemisphereLight("#fffaf2", "#e8d2bc", 0.96);
    this.scene.add(hemi);

    const keyLight = new THREE.DirectionalLight("#fff6e8", 1.5);
    keyLight.position.set(2.8, 6.2, 4.2);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    keyLight.shadow.camera.near = 1;
    keyLight.shadow.camera.far = 16;
    keyLight.shadow.camera.left = -4;
    keyLight.shadow.camera.right = 4;
    keyLight.shadow.camera.top = 3;
    keyLight.shadow.camera.bottom = -3;
    keyLight.shadow.bias = -0.0005;
    this.scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight("#ffd9c4", 0.55);
    rimLight.position.set(-4.0, 3.2, -3.5);
    this.scene.add(rimLight);

    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(24, 24),
      new THREE.MeshStandardMaterial({ color: "#fdf1e0", roughness: 0.92 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -0.22;
    floor.receiveShadow = true;
    this.scene.add(floor);
  }

  buildRealFM1() {
    this.fm1 = new THREE.Group();
    this.scene.add(this.fm1);

    // Real M-VAVE FM-1 proportions measured directly from hardware photo:
    // Width = 3.80, Depth = 2.04 (~1.86 : 1 chunky rounded rectangle!), Thickness = 0.28
    const W = 3.80, D = 2.04, H = 0.26;
    const topY = 0.11;

    // 1. Warm Cream / Milk-Tea Ivory Soft-Matte Body (matching the real FM-1 photo!)
    const bodyShape = makeRoundedRectShape(W, D, 0.20);
    const bodyGeo = new THREE.ExtrudeGeometry(bodyShape, {
      depth: H,
      bevelEnabled: true,
      bevelThickness: 0.036,
      bevelSize: 0.036,
      bevelSegments: 5
    });
    bodyGeo.rotateX(-Math.PI / 2);
    const bodyMat = new THREE.MeshPhysicalMaterial({
      color: "#ede2d4",
      roughness: 0.42,
      metalness: 0.02,
      clearcoat: 0.18,
      clearcoatRoughness: 0.40
    });
    const body = new THREE.Mesh(bodyGeo, bodyMat);
    body.position.y = -0.185;
    body.castShadow = true;
    body.receiveShadow = true;
    this.fm1.add(body);

    // Helper: Recessed Chocolate Well plate (sits flush on faceplate)
    const addWell = (w, d, r, x, z, col = "#462f26") => {
      const s = makeRoundedRectShape(w, d, r);
      const g = new THREE.ExtrudeGeometry(s, { depth: 0.018, bevelEnabled: false });
      g.rotateX(-Math.PI / 2);
      const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: col, roughness: 0.62, metalness: 0.04 }));
      m.position.set(x, topY - 0.002, z);
      m.receiveShadow = true;
      this.fm1.add(m);
    };

    // Helper: Crisp silk-screen label printed directly on cream faceplate
    const addSilkLabel = (text, x, z, w = 0.42) => {
      const lbl = new THREE.Mesh(
        new THREE.PlaneGeometry(w, 0.105),
        new THREE.MeshBasicMaterial({ map: makeLabelTex(text, "#5c483d", 30), transparent: true })
      );
      lbl.rotation.x = -Math.PI / 2;
      lbl.position.set(x, topY + 0.004, z);
      this.fm1.add(lbl);
    };

    // 2. Center-Left Rounded Black Glass Bezel + 1:1 Square 240x240 IPS Screen (exact photo position!)
    const scrX = -0.46, scrZ = -0.46;
    const scrBezelShape = makeRoundedRectShape(0.88, 0.88, 0.11);
    const scrBezelGeo = new THREE.ExtrudeGeometry(scrBezelShape, { depth: 0.022, bevelEnabled: true, bevelThickness: 0.006, bevelSize: 0.006, bevelSegments: 2 });
    scrBezelGeo.rotateX(-Math.PI / 2);
    const scrBezel = new THREE.Mesh(
      scrBezelGeo,
      new THREE.MeshPhysicalMaterial({ color: "#121015", roughness: 0.15, clearcoat: 1.0, clearcoatRoughness: 0.08 })
    );
    scrBezel.position.set(scrX, topY - 0.002, scrZ);
    this.fm1.add(scrBezel);

    const screenMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(0.68, 0.68),
      new THREE.MeshBasicMaterial({ map: this.screen240.tex })
    );
    screenMesh.rotation.x = -Math.PI / 2;
    screenMesh.position.set(scrX, topY + 0.027, scrZ);
    this.fm1.add(screenMesh);

    const scrGlow = new THREE.Sprite(
      new THREE.SpriteMaterial({ map: makeGlowTexture("#ffe8b0"), transparent: true, opacity: 0.18, blending: THREE.AdditiveBlending, depthWrite: false })
    );
    scrGlow.scale.set(1.1, 1.1, 1);
    scrGlow.position.set(scrX, topY + 0.07, scrZ);
    this.fm1.add(scrGlow);

    // 3. Real Knurled Black Encoders (EXACT Photo Layout: 2x2 Left + 4 Top-Right!)
    this.knobs = {};
    const addKnurledKnob = (id, label, x, z, hasWhitePointer = false) => {
      addSilkLabel(label, x, z - 0.165, 0.44);
      const grp = new THREE.Group();
      grp.position.set(x, topY + 0.002, z);

      // Subtle collar shadow ring
      const collar = new THREE.Mesh(
        new THREE.CylinderGeometry(0.095, 0.102, 0.02, 24),
        new THREE.MeshStandardMaterial({ color: "#3d2d26", roughness: 0.7 })
      );
      collar.position.y = 0.01;
      grp.add(collar);

      // Knurled ribbed dark espresso-black encoder cap (18 ridges!)
      const cap = new THREE.Mesh(
        new THREE.CylinderGeometry(0.076, 0.084, 0.14, 18),
        new THREE.MeshPhysicalMaterial({ color: "#211b19", roughness: 0.36, metalness: 0.22, clearcoat: 0.2, flatShading: true })
      );
      cap.position.y = 0.08;
      cap.castShadow = true;
      grp.add(cap);

      // Smooth top disc
      const topDisc = new THREE.Mesh(
        new THREE.CylinderGeometry(0.068, 0.068, 0.01, 20),
        new THREE.MeshStandardMaterial({ color: "#2b2320", roughness: 0.42 })
      );
      topDisc.position.y = 0.15;
      grp.add(topDisc);

      // White indicator line (prominent on MASTER, subtle matte notch on encoders so spin is visible!)
      const ptr = new THREE.Mesh(
        new THREE.BoxGeometry(hasWhitePointer ? 0.020 : 0.014, 0.012, 0.048),
        new THREE.MeshBasicMaterial({ color: hasWhitePointer ? "#ffffff" : "#d8c3a8" })
      );
      ptr.position.set(0, 0.155, -0.024);
      grp.add(ptr);

      this.fm1.add(grp);
      this.knobs[id] = grp;
    };

    // Left 2x2 Encoders — EXACT real photo positions!
    addKnurledKnob("master",  "MASTER",    -1.56, -0.68, true);
    addKnurledKnob("select",  "SELECT",    -1.16, -0.68, false);
    addKnurledKnob("presets", "PRESETS",   -1.56, -0.32, false);
    addKnurledKnob("alg",     "ALGORITHM", -1.16, -0.32, false);

    // Right 4 Encoders — KNOB1..KNOB4 evenly across the right half!
    addKnurledKnob("k1", "KNOB1", 0.26, -0.68, false);
    addKnurledKnob("k2", "KNOB2", 0.70, -0.68, false);
    addKnurledKnob("k3", "KNOB3", 1.14, -0.68, false);
    addKnurledKnob("k4", "KNOB4", 1.58, -0.68, false);

    // 4. Glow Textures
    this.glowTextures = {
      white: makeGlowTexture("#fff7e0"),
      gold:  makeGlowTexture("#ffe066"),
      red:   makeGlowTexture("#ff546e"),
      mint:  makeGlowTexture("#42f5a7"),
      sky:   makeGlowTexture("#5cc8ff"),
      pink:  makeGlowTexture("#ff7ab8"),
      warn:  makeGlowTexture("#ff7b3b")
    };

    // 5. Recessed Button Wells + Cushioned Milk-Chocolate Silicone Pads (Exact Photo Layout!)
    this.buttons = {};
    // Left OCT- / OCT+ well
    addWell(0.60, 0.19, 0.04, -1.36, -0.03, "#3e2a22");
    // Right 2x6 Function Matrix well
    addWell(1.52, 0.46, 0.06, 0.92, -0.18, "#3e2a22");

    const addSiliconePad = (id, label, x, z, w, d, glowKey) => {
      const grp = new THREE.Group();
      const baseY = topY + 0.015;
      grp.position.set(x, baseY, z);

      const s = makeRoundedRectShape(w, d, 0.032);
      const geo = new THREE.ExtrudeGeometry(s, { depth: 0.042, bevelEnabled: true, bevelThickness: 0.012, bevelSize: 0.010, bevelSegments: 3 });
      geo.rotateX(-Math.PI / 2);

      // Cute warm milk-chocolate cushion pad!
      const mat = new THREE.MeshPhysicalMaterial({
        color: "#694738",
        emissive: "#000000",
        emissiveIntensity: 0,
        roughness: 0.36,
        metalness: 0.02,
        clearcoat: 0.25,
        clearcoatRoughness: 0.35
      });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.castShadow = true;
      grp.add(mesh);

      const lbl = new THREE.Mesh(
        new THREE.PlaneGeometry(w * 0.92, d * 0.52),
        new THREE.MeshBasicMaterial({ map: makeLabelTex(label, "#f8ead8", 44), transparent: true })
      );
      lbl.rotation.x = -Math.PI / 2;
      lbl.position.y = 0.056;
      grp.add(lbl);

      const glow = new THREE.Sprite(
        new THREE.SpriteMaterial({
          map: this.glowTextures[glowKey] || this.glowTextures.white,
          transparent: true,
          opacity: 0,
          blending: THREE.AdditiveBlending,
          depthWrite: false
        })
      );
      glow.scale.set(0.38, 0.38, 1);
      glow.position.y = 0.085;
      grp.add(glow);

      this.fm1.add(grp);
      this.buttons[id] = { grp, mat, glow, baseY, press: 0, glowAmt: 0, glowKey };
    };

    // OCT- / OCT+
    addSiliconePad("octm", "OCT-", -1.50, -0.03, 0.24, 0.125, "sky");
    addSiliconePad("octp", "OCT+", -1.22, -0.03, 0.24, 0.125, "gold");

    // 2x6 Function Matrix (Row 1: FX SEL ENV LFO EDIT GLO | Row 2: HOME SAVE ARP SEQ PLAY REC)
    const row1 = [["fx","FX","sky"],["sel","SEL","gold"],["env","ENV","red"],["lfo","LFO","gold"],["edit","EDIT","pink"],["glo","GLO","gold"]];
    const row2 = [["home","HOME","sky"],["save","SAVE","white"],["arp","ARP","sky"],["seq","SEQ","mint"],["play","PLAY","mint"],["rec","REC","red"]];
    row1.forEach(([id, lbl, gk], i) => addSiliconePad(id, lbl, 0.32 + i * 0.24, -0.285, 0.195, 0.165, gk));
    row2.forEach(([id, lbl, gk], i) => addSiliconePad(id, lbl, 0.32 + i * 0.24, -0.075, 0.195, 0.165, gk));

    // 6. ICONIC 27 CAPSULE-PILL SILICONE KEYBOARD (Cute Cream-Chocolate Edition!! Matching the Real Photo!)
    addWell(3.48, 0.72, 0.11, 0.0, 0.56, "#3b261e");

    // 27 keys: F3..G5 -> 16 bottom white-chocolate capsules + 11 top milk-chocolate capsules (3-2-3-2-1 grouping!)
    const isTop = [0,1,0,1,0,1,0, 0,1,0,1,0, 0,1,0,1,0,1,0, 0,1,0,1,0, 0,1,0];
    this.pianoKeys = [];
    const spacing = 0.210;
    const startX = -((15 * spacing) / 2);
    let bIdx = 0;

    // Build reusable capsule-pill geometry (plump rounded stadium pill with subtle center LED groove!)
    const makeCapsuleGeo = (w, d) => {
      const s = makeRoundedRectShape(w, d, w * 0.48);
      const g = new THREE.ExtrudeGeometry(s, { depth: 0.044, bevelEnabled: true, bevelThickness: 0.016, bevelSize: 0.012, bevelSegments: 4 });
      g.rotateX(-Math.PI / 2);
      return g;
    };
    const botCapGeo = makeCapsuleGeo(0.156, 0.295);
    const topCapGeo = makeCapsuleGeo(0.156, 0.275);
    const slitGeo   = new THREE.BoxGeometry(0.020, 0.012, 0.115);

    for (let i = 0; i < 27; i++) {
      const top = isTop[i] === 1;
      const grp = new THREE.Group();
      const kx = top ? (startX + (bIdx - 0.5) * spacing) : (startX + bIdx * spacing);
      const kz = top ? 0.39 : 0.72;
      const baseY = topY + 0.018;
      if (!top) bIdx++;

      grp.position.set(kx, baseY, kz);

      // Cute Cream-Chocolate Colorway:
      // Bottom 16 keys = Creamy White-Chocolate (#f5e5ce)
      // Top 11 sharp/flat keys = Rich Milk-Chocolate (#734c3b)
      const baseColor = top ? "#734c3b" : "#f5e5ce";
      const mat = new THREE.MeshPhysicalMaterial({
        color: baseColor,
        emissive: "#000000",
        emissiveIntensity: 0,
        roughness: top ? 0.36 : 0.30,
        metalness: 0.0,
        clearcoat: 0.32,
        clearcoatRoughness: 0.28
      });
      const capMesh = new THREE.Mesh(top ? topCapGeo : botCapGeo, mat);
      capMesh.castShadow = true;
      capMesh.receiveShadow = true;
      grp.add(capMesh);

      // Real FM-1 signature center vertical LED slit on every capsule key!
      const slitMat = new THREE.MeshStandardMaterial({
        color: top ? "#4d3126" : "#cbb397",
        emissive: "#000000",
        emissiveIntensity: 0,
        roughness: 0.3
      });
      const slit = new THREE.Mesh(slitGeo, slitMat);
      slit.position.set(0, 0.060, 0);
      grp.add(slit);

      const glow = new THREE.Sprite(
        new THREE.SpriteMaterial({
          map: this.glowTextures.gold,
          transparent: true,
          opacity: 0,
          blending: THREE.AdditiveBlending,
          depthWrite: false
        })
      );
      glow.scale.set(0.42, 0.42, 1);
      glow.position.set(0, 0.095, 0);
      grp.add(glow);

      this.fm1.add(grp);
      this.pianoKeys.push({ grp, mat, slitMat, glow, baseY, top, press: 0 });
    }
  }

  buildCompanions() {
    this.mushroom = buildVoxelMushroom();
    this.mushroom.position.set(-2.22, -0.14, 0.56);
    this.mushroom.rotation.y = 0.42;
    this.scene.add(this.mushroom);

    this.starBuddy = buildVoxelStar();
    this.starBuddy.position.set(2.22, 0.16, 0.42);
    this.starBuddy.rotation.y = -0.42;
    this.scene.add(this.starBuddy);

    this.reactTex = {
      note:  makeEmojiSpriteTex("♪", "#fff4c2", "#d63046"),
      star:  makeEmojiSpriteTex("★", "#fff4c2", "#eab32e"),
      oops:  makeEmojiSpriteTex("?!", "#ffe0e6", "#d63046"),
      sweat: makeEmojiSpriteTex("💦", null, "#3a97f0"),
      heart: makeEmojiSpriteTex("♥", "#ffe3ec", "#e03568")
    };
  }

  spawnParticle(kind, pos) {
    const tex = this.reactTex[kind] || this.reactTex.note;
    const sp = new THREE.Sprite(
      new THREE.SpriteMaterial({ map: tex, transparent: true, opacity: 1, depthWrite: false })
    );
    sp.position.copy(pos);
    sp.scale.set(0.28, 0.28, 1);
    this.scene.add(sp);
    this.particles.push({
      sp,
      vy: 0.7 + Math.random() * 0.4,
      vx: (Math.random() - 0.5) * 0.3,
      life: 0,
      maxLife: 1.0
    });
  }

  setLang(lang) {
    this.lang = CAPTIONS[lang] ? lang : "zh";
    this.emitCaption();
  }

  setAudioEnabled(on) {
    this.audio.setEnabled(on);
  }

  getTrackInfo() {
    const tr = this.audio.track;
    return {
      idx: this.audio.trackIdx,
      count: TRACKS.length,
      icon: tr.icon,
      label: tr.names[this.lang] || tr.names.zh
    };
  }

  nextTrack() {
    this.audio.nextTrack();
    return this.getTrackInfo();
  }

  jumpToChapter(id) {
    const ch = CHAPTERS.find((c) => c.id === id);
    if (!ch) return;
    this.time = ch.start + 0.02;
    this.curChapterIdx = -1;
    this.updateChoreography(0.016);
  }

  emitCaption() {
    const ch = CHAPTERS[Math.max(0, this.curChapterIdx)] || CHAPTERS[0];
    const dict = CAPTIONS[this.lang] || CAPTIONS.zh;
    const cap = dict[ch.id] || dict.game;
    this.onCaption(cap, ch.id);
  }

  resize(w, h) {
    const width = w || this.mountEl.clientWidth || 420;
    const height = h || this.mountEl.clientHeight || 290;
    this.camera.aspect = width / Math.max(1, height);
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  start() {
    if (this.running) return;
    this.running = true;
    this.lastFrameMs = performance.now();
    const loop = (now) => {
      if (!this.running) return;
      this.rafId = requestAnimationFrame(loop);
      const dt = Math.min(0.05, Math.max(0.001, (now - this.lastFrameMs) / 1000));
      this.lastFrameMs = now;
      this.updateChoreography(dt);
      this.renderer.render(this.scene, this.camera);
    };
    this.rafId = requestAnimationFrame(loop);
  }

  stop() {
    this.running = false;
    if (this.rafId) cancelAnimationFrame(this.rafId);
    this.rafId = 0;
  }

  updateChoreography(dt) {
    this.time = (this.time + dt) % TOTAL_DUR;

    let chIdx = 0;
    for (let i = 0; i < CHAPTERS.length; i++) {
      if (this.time >= CHAPTERS[i].start && this.time < CHAPTERS[i].end) {
        chIdx = i;
        break;
      }
    }
    const ch = CHAPTERS[chIdx];
    const ct = this.time - ch.start;

    if (chIdx !== this.curChapterIdx) {
      this.curChapterIdx = chIdx;
      // Dynamic 3-Act Musical Medley:
      //   Act 1 (Game / REC / Slow Practice): Circus Parade (joyful major & comedic clumsy contrast!)
      //   Act 2 (OCT- Alberti Bass / Mid Counterpoint): Dark Castle (moody D-minor Baroque adventure!)
      //   Act 3 (OCT+ High Ornaments / Montage Finale): Star Candy Pop (bursts back into sparkling joy!)
      if (ch.id === "game" || ch.id === "rec" || ch.id === "clumsy" || ch.id === "fluent") {
        this.audio.setTrackById("circus");
      } else if (ch.id === "alberti" || ch.id === "counter") {
        this.audio.setTrackById("dungeon");
      } else {
        this.audio.setTrackById("candy");
      }
      this.emitCaption();
      this.onChapterChange(ch.id);
      if (ch.id === "rec") this.audio.playRecBeep(false);
    }

    let speedPct = 100;
    if (ch.id === "game") {
      this.audio.tempoScale = 1.0;
      this.audio.playerMode = "off";
      this.audio.leadMuted = false;
    } else if (ch.id === "rec") {
      this.audio.tempoScale = 1.0;
      this.audio.playerMode = "off";
      this.audio.leadMuted = false;
      if (ct > 2.45 && ct < 2.52) this.audio.playRecBeep(true);
    } else if (ch.id === "clumsy") {
      speedPct = lerp(100, 60, clamp01(ct / 1.2));
      this.audio.tempoScale = speedPct / 100;
      this.audio.playerMode = "clumsy";
      this.audio.leadMuted = false;
    } else if (ch.id === "fluent") {
      speedPct = lerp(60, 88, clamp01(ct / 1.4));
      this.audio.tempoScale = speedPct / 100;
      this.audio.playerMode = "fluent";
      this.audio.leadMuted = true;
    } else if (ch.id === "alberti") {
      speedPct = 95;
      this.audio.tempoScale = 0.95;
      this.audio.playerMode = "alberti";
      this.audio.leadMuted = false;
    } else if (ch.id === "counter") {
      speedPct = 100;
      this.audio.tempoScale = 1.0;
      this.audio.playerMode = "counter";
      this.audio.leadMuted = false;
    } else if (ch.id === "ornament") {
      speedPct = 100;
      this.audio.tempoScale = 1.0;
      this.audio.playerMode = "ornament";
      this.audio.leadMuted = false;
    } else {
      speedPct = 100;
      this.audio.tempoScale = 1.0;
      this.audio.playerMode = "fluent";
      this.audio.leadMuted = false;
    }

    const ev = this.audio.tick(dt, this.time);
    if (ev) {
      if (ev.isWrong) {
        this.spawnParticle("oops", new THREE.Vector3(-0.35, 0.45, 0.55));
        this.spawnParticle("sweat", new THREE.Vector3(0.25, 0.40, 0.65));
      } else if (ch.id === "fluent" && ev.pNote && ev.step % 4 === 0) {
        this.spawnParticle("star", new THREE.Vector3((Math.random() - 0.5) * 1.2, 0.36, 0.58));
      } else if (ch.id === "ornament" && ev.pNote && ev.step % 3 === 0) {
        this.spawnParticle("note", new THREE.Vector3(0.85 + Math.random() * 0.75, 0.38, 0.55));
      } else if (ch.id === "montage" && ev.step % 4 === 0) {
        this.spawnParticle(ev.step % 8 === 0 ? "heart" : "star", new THREE.Vector3((Math.random() - 0.5) * 3.0, 0.45, 0.45));
      } else if (ch.id === "game" && ev.step % 8 === 0) {
        this.audio.playJumpSfx();
      }
    }

    // ---- TIGHT CINEMATIC CLOSE-UP CAMERA MOVES (Screen ↔ Knobs ↔ Buttons ↔ Capsule Keys!) ----
    const portrait = this.camera.aspect < 0.85;
    const zMul = portrait ? 1.55 : 1.0;

    if (ch.id === "game") {
      if (ct < 1.8) {
        // Establishing hero shot showing the cute Cream-Chocolate FM-1
        this.camGoalPos.set(0.0, 3.15, 4.05 * zMul);
        this.camGoalTarget.set(0.0, 0.02, 0.08);
      } else {
        // Tight close-up onto the 240x240 IPS Screen + lower gamepad capsule keys!
        this.camGoalPos.set(-0.52, 1.52, 1.15 * zMul);
        this.camGoalTarget.set(-0.46, 0.08, -0.22);
      }
    } else if (ch.id === "rec") {
      if (ct < 2.8) {
        // Macro close-up onto REC & PLAY buttons on the 2x6 matrix!
        this.camGoalPos.set(1.52, 1.32, 1.05 * zMul);
        this.camGoalTarget.set(1.36, 0.06, -0.10);
      } else {
        // Whip smoothly across to close-up of the Screen snapping into JAM Studio!
        this.camGoalPos.set(-0.45, 1.48, 0.92 * zMul);
        this.camGoalTarget.set(-0.46, 0.08, -0.42);
      }
    } else if (ch.id === "clumsy") {
      if (ct < 1.9) {
        // Close-up on the knurled SELECT knob turning down to 60%!
        this.camGoalPos.set(-1.12, 1.38, 0.72 * zMul);
        this.camGoalTarget.set(-1.05, 0.10, -0.58);
      } else {
        // Glide down onto the center capsule keys for the clumsy stumble!
        this.camGoalPos.set(-0.05, 1.45, 1.92 * zMul);
        this.camGoalTarget.set(0.0, 0.06, 0.56);
      }
    } else if (ch.id === "fluent") {
      // Close tracking sweep across the glowing capsule keys as player nails the melody!
      this.camGoalPos.set(lerp(-0.35, 0.45, ct / 4.5), 1.48, 1.98 * zMul);
      this.camGoalTarget.set(lerp(-0.15, 0.25, ct / 4.5), 0.06, 0.56);
    } else if (ch.id === "alberti") {
      if (ct < 1.1) {
        // Close-up tap on OCT- button!
        this.camGoalPos.set(-1.46, 1.28, 1.05 * zMul);
        this.camGoalTarget.set(-1.46, 0.08, -0.02);
      } else {
        // Tight close-up on the left low-octave capsule keys dancing Alberti bass!
        this.camGoalPos.set(-1.05, 1.38, 1.85 * zMul);
        this.camGoalTarget.set(-0.98, 0.06, 0.58);
      }
    } else if (ch.id === "counter") {
      // Smooth mid-keyboard close-up for counterpoint improv!
      this.camGoalPos.set(Math.sin(ct * 0.9) * 0.25, 1.48, 2.02 * zMul);
      this.camGoalTarget.set(0.0, 0.06, 0.55);
    } else if (ch.id === "ornament") {
      if (ct < 1.0) {
        // Quick close-up on OCT+ glowing gold!
        this.camGoalPos.set(-1.18, 1.28, 1.05 * zMul);
        this.camGoalTarget.set(-1.22, 0.08, -0.02);
      } else {
        // Tight close-up on the right upper-octave capsule keys sparkling!
        this.camGoalPos.set(1.05, 1.38, 1.85 * zMul);
        this.camGoalTarget.set(0.95, 0.06, 0.56);
      }
    } else {
      // Pull back smoothly to show the entire Cream-Chocolate FM-1 + voxel mushroom & star celebrating!
      const ang = (ct / 4.5) * 0.55 - 0.26;
      this.camGoalPos.set(Math.sin(ang) * 4.2 * zMul, 3.15, Math.cos(ang) * 4.35 * zMul);
      this.camGoalTarget.set(0.0, 0.04, 0.08);
    }

    this.camera.position.lerp(this.camGoalPos, Math.min(1, dt * 4.4));
    this.camTarget.lerp(this.camGoalTarget, Math.min(1, dt * 4.8));
    this.camera.lookAt(this.camTarget);

    // ---- Animate Knobs ----
    this.knobs.select.rotation.y = lerp(this.knobs.select.rotation.y, (100 - speedPct) * 0.075, dt * 6);
    this.knobs.k1.rotation.y = Math.sin(this.time * 0.8) * 0.7;
    this.knobs.k4.rotation.y = 0.5 + Math.cos(this.time * 0.6) * 0.5;
    if (ch.id === "alberti" || ch.id === "ornament") {
      this.knobs.presets.rotation.y += dt * 1.6;
    }

    // ---- Animate Silicone Function Buttons + LED Glows ----
    const glowHexMap = { white: 0xfff7e0, gold: 0xffe066, red: 0xff546e, mint: 0x42f5a7, sky: 0x5cc8ff, pink: 0xff7ab8 };
    Object.values(this.buttons).forEach((b) => {
      b.press = lerp(b.press, 0, dt * 12);
      b.glowAmt = lerp(b.glowAmt, 0.03, dt * 8);
    });
    const lightBtn = (id, glow = 0.95, press = 0) => {
      const b = this.buttons[id];
      if (!b) return;
      b.glowAmt = Math.max(b.glowAmt, glow);
      b.press = Math.max(b.press, press);
    };

    if (ch.id === "rec") {
      const tap1 = ct < 0.35 ? 1 : 0;
      const tap2 = (ct > 2.30 && ct < 2.70) ? 1 : 0;
      lightBtn("rec", 0.55 + Math.abs(Math.sin(ct * 11)) * 0.5, tap1 || tap2);
      if (ct > 2.5) lightBtn("play", 0.95, 0);
    } else if (ch.id !== "game") {
      lightBtn("play", 0.85, 0);
      lightBtn("env", ch.id === "fluent" ? 0.12 : 0.65, ch.id === "fluent" && ct < 0.35 ? 1 : 0);
      lightBtn("lfo", 0.55, 0);
      lightBtn("arp", 0.55, 0);
      lightBtn("seq", 0.55, 0);
      if (ch.id === "alberti")  lightBtn("octm", 1.0, ct < 0.55 ? 1 : 0);
      if (ch.id === "ornament") lightBtn("octp", 1.0, ct < 0.55 ? 1 : 0);
      if (ch.id === "montage")  { lightBtn("rec", 0.8, 0); lightBtn("fx", 0.8, 0); }
    }

    Object.values(this.buttons).forEach((b) => {
      b.grp.position.y = b.baseY - b.press * 0.025;
      b.mat.emissive.setHex(glowHexMap[b.glowKey] || 0xffe066);
      b.mat.emissiveIntensity = b.glowAmt * 0.72;
      b.glow.material.opacity = b.glowAmt * 0.68;
    });

    // ---- Animate 27 Cream-Chocolate Capsule Keys + Glowing Center LED Slits ----
    const isWrongNow = (this.time - this.audio.lastMistakeAt) < 0.35 && ch.id === "clumsy";
    const gamePadJump = ch.id === "game" && ((this.time * 1.85) % 1) < 0.25;

    for (let i = 0; i < 27; i++) {
      const pk = this.pianoKeys[i];
      let targetPress = 0;
      let emitHex = 0x000000;
      let emitInt = 0;
      let glowMap = this.glowTextures.gold;
      let glowOp = 0;

      if (ch.id === "game") {
        if (i === 4) { targetPress = 0.75; emitHex = 0xff5c72; emitInt = 0.55; glowMap = this.glowTextures.red; glowOp = 0.45; }
        if (i === 26 && gamePadJump) { targetPress = 1.0; emitHex = 0x42f5a7; emitInt = 0.95; glowMap = this.glowTextures.mint; glowOp = 0.8; }
        if (i === 0 || i === 2 || i === 3 || i === 24) { emitHex = 0xffd166; emitInt = 0.18; }
      } else {
        if (i === this.audio.activeLeadKey) {
          emitHex = 0xffd84d; emitInt = 0.92; glowMap = this.glowTextures.gold; glowOp = 0.76;
        } else if (i === this.audio.activeHarmKey) {
          emitHex = 0x5cc8ff; emitInt = 0.42; glowMap = this.glowTextures.sky; glowOp = 0.32;
        }
        if (i === this.audio.activePlayerKey) {
          targetPress = 1.0;
          if (ch.id === "clumsy" && isWrongNow) {
            emitHex = 0xff5a36; emitInt = 1.15; glowMap = this.glowTextures.warn; glowOp = 0.92;
          } else if (ch.id === "alberti") {
            emitHex = 0x5cc8ff; emitInt = 0.98; glowMap = this.glowTextures.sky; glowOp = 0.85;
          } else if (ch.id === "counter") {
            emitHex = 0xff7ab8; emitInt = 0.98; glowMap = this.glowTextures.pink; glowOp = 0.85;
          } else if (ch.id === "ornament" || ch.id === "fluent" || ch.id === "montage") {
            emitHex = 0x42f5a7; emitInt = 1.08; glowMap = this.glowTextures.mint; glowOp = 0.88;
          }
        }
      }

      pk.press = lerp(pk.press, targetPress, Math.min(1, dt * 22));
      pk.grp.position.y = pk.baseY - pk.press * 0.028;
      pk.mat.emissive.setHex(emitHex);
      pk.mat.emissiveIntensity = emitInt * 0.42; // Soft translucent glow through the silicone capsule!
      pk.slitMat.emissive.setHex(emitHex);
      pk.slitMat.emissiveIntensity = emitInt * 1.4; // Bright LED core right inside the capsule slit!
      pk.glow.material.map = glowMap;
      pk.glow.material.opacity = lerp(pk.glow.material.opacity, glowOp, Math.min(1, dt * 16));
    }

    // ---- Animate Hopping Voxel Companions ----
    const hop = Math.abs(Math.sin(this.time * 5.2 * this.audio.tempoScale));
    const energy = (ch.id === "fluent" || ch.id === "ornament" || ch.id === "montage") ? 0.24 : 0.12;
    this.mushroom.position.y = -0.14 + hop * energy;
    this.mushroom.rotation.z = isWrongNow ? 0.34 : Math.sin(this.time * 4) * 0.08;
    if (ch.id === "montage") this.mushroom.rotation.y += dt * 3.5;

    this.starBuddy.position.y = 0.16 + Math.sin(this.time * 4.5) * 0.14 + this.audio.pulseLevel * 0.08;
    this.starBuddy.rotation.y = -0.42 + Math.sin(this.time * 2.5) * 0.5;

    // ---- Animate Floating Pixel Particles ----
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i];
      p.life += dt;
      p.sp.position.y += p.vy * dt;
      p.sp.position.x += p.vx * dt;
      const frac = p.life / p.maxLife;
      p.sp.material.opacity = Math.max(0, 1 - frac);
      if (frac >= 1) {
        this.scene.remove(p.sp);
        p.sp.material.dispose();
        this.particles.splice(i, 1);
      }
    }

    this.screen240.draw(ch.id, this.time, ct, this.audio.pulseLevel, speedPct, isWrongNow);
  }

  async recordDemoVideo(ratio = "16:9", onProgress = () => {}) {
    if (!window.MediaRecorder) throw new Error("MediaRecorder not supported in this browser");
    const prevW = this.mountEl.clientWidth;
    const prevH = this.mountEl.clientHeight;
    const recW = ratio === "9:16" ? 720 : 1280;
    const recH = ratio === "9:16" ? 1280 : 720;

    this.audio.setEnabled(true);
    this.time = 0;
    this.curChapterIdx = -1;
    this.resize(recW, recH);

    const videoStream = this.renderer.domElement.captureStream(60);
    const audioStream = this.audio.getAudioStream();
    const tracks = [...videoStream.getVideoTracks()];
    if (audioStream) tracks.push(...audioStream.getAudioTracks());
    const combined = new MediaStream(tracks);

    const mime = MediaRecorder.isTypeSupported("video/webm;codecs=vp9,opus")
      ? "video/webm;codecs=vp9,opus"
      : (MediaRecorder.isTypeSupported("video/webm") ? "video/webm" : "");
    const rec = new MediaRecorder(combined, mime ? { mimeType: mime, videoBitsPerSecond: 6_000_000 } : undefined);
    const chunks = [];
    rec.ondataavailable = (e) => { if (e.data && e.data.size > 0) chunks.push(e.data); };

    return new Promise((resolve, reject) => {
      rec.onerror = (e) => {
        this.resize(prevW, prevH);
        reject(e.error || new Error("Recording failed"));
      };
      rec.onstop = () => {
        this.resize(prevW, prevH);
        const blob = new Blob(chunks, { type: mime || "video/webm" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `fm1-8bit-showcase-${ratio.replace(":", "x")}.webm`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 5000);
        resolve(blob);
      };
      rec.start(250);
      const t0 = performance.now();
      const durMs = TOTAL_DUR * 1000;
      const tick = setInterval(() => {
        const p = Math.min(100, Math.round(((performance.now() - t0) / durMs) * 100));
        onProgress(p);
        if (performance.now() - t0 >= durMs) {
          clearInterval(tick);
          if (rec.state === "recording") rec.stop();
        }
      }, 200);
    });
  }
}
