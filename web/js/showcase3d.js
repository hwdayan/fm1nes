// SPDX-License-Identifier: MPL-2.0
// Interactive 3D FM-1 Showcase & Choreographed Tutorial Animation (Three.js + Live 240x240 Pixel Screen + 8-Bit Chiptune)
// Aesthetic: Cute Japanese Retro Toy × Teenage Engineering Tactile Matte Industrial Design + Soft LED Bloom Halos

import * as THREE from "../vendor/three.module.min.js";
import { ChiptuneEngine } from "./showcase_audio.js?v=20";

const TOTAL_DUR = 35.0;

// Storyboard chapters (seconds)
const CHAPTERS = [
  { id: "game",     start: 0.0,  end: 5.5  }, // 1. Live 8-Bit Gameplay
  { id: "rec",      start: 5.5,  end: 10.5 }, // 2. REC A-B Loop Capture
  { id: "clumsy",   start: 10.5, end: 15.0 }, // 3a. Slow to 60% + Clumsy funny stumble
  { id: "fluent",   start: 15.0, end: 19.5 }, // 3b. Smooth fluent melody nailed!
  { id: "alberti",  start: 19.5, end: 23.2 }, // 4a. OCT- Alberti Bass accompaniment
  { id: "counter",  start: 23.2, end: 26.8 }, // 4b. Mid-octave playful counterpoint
  { id: "ornament", start: 26.8, end: 30.5 }, // 4c. OCT+ sparkling high ornaments
  { id: "montage",  start: 30.5, end: 35.0 }  // 5. Cute 8-bit montage finale
];

const CAPTIONS = {
  zh: {
    game:     { tag: "01 玩遊戲",        text: "裝進多款 8-Bit 卡帶，左下方向、右下 B/A 開玩！" },
    rec:      { tag: "02 REC 錄 A-B",   text: "按兩下 REC，立刻定格成無限 A-B 音樂循環！" },
    clumsy:   { tag: "03 轉慢練琴 💦",   text: "轉 SELECT 降速 60% 不變調 — 剛開始彈錯也超好玩！" },
    fluent:   { tag: "03 變超順了 ✨",   text: "跟著最亮的引導燈彈兩遍，馬上流暢跟上旋律！" },
    alberti:  { tag: "04 OCT- 低音伴奏", text: "按 OCT- 移低八度，幫原曲加上彈跳阿貝提伴奏！" },
    counter:  { tag: "04 同八度對位",    text: "同八度跟著亮燈即興對位，跟原曲一搭一唱！" },
    ornament: { tag: "04 OCT+ 華麗裝飾", text: "按 OCT+ 彈出閃亮高音裝飾音，變身雙手演奏家！" },
    montage:  { tag: "🍄 裝好就能玩",    text: "玩遊戲・錄 A-B・光鍵盤即興，一台 FM-1 全搞定！" }
  },
  en: {
    game:     { tag: "01 PLAY",          text: "Pack multiple 8-bit classics — play right on the tactile FM-1 keys!" },
    rec:      { tag: "02 REC A-B",       text: "Love the soundtrack? Tap REC twice to lock an endless A-B loop!" },
    clumsy:   { tag: "03 SLOW DOWN 💦",  text: "Turn SELECT to 60% (same pitch!) — clumsy first tries are part of the fun!" },
    fluent:   { tag: "03 NAILED IT ✨",  text: "Follow the bright guide LEDs and nail the melody smoothly!" },
    alberti:  { tag: "04 OCT- BASS",     text: "Tap OCT- to add a bouncy Alberti bass groove underneath!" },
    counter:  { tag: "04 COUNTERPOINT",  text: "Weave playful counterpoint harmonies right beside the glowing keys!" },
    ornament: { tag: "04 OCT+ SPARKLE",  text: "Tap OCT+ for sparkling high-octave ornamental runs!" },
    montage:  { tag: "🍄 PLAY & JAM",    text: "Play games, loop BGM & jam along — all inside one pocket FM-1!" }
  },
  ja: {
    game:     { tag: "01 ゲームプレイ",  text: "名作 8-Bit カセットを複数保存、そのまま鍵盤で遊べる！" },
    rec:      { tag: "02 REC A-B録音",  text: "好きなBGMで REC を2回押すだけで無限 A-B ループ完成！" },
    clumsy:   { tag: "03 スロー練習 💦", text: "SELECT で 60% にスロー（音程そのまま）— 最初はぎこちなくてもOK！" },
    fluent:   { tag: "03 スラスラ ✨",   text: "光るガイド鍵盤を追えば、あっという間にメロディを弾きこなせる！" },
    alberti:  { tag: "04 OCT- 伴奏",    text: "OCT- で低音へ移動、弾むアルベルティ・バス伴奏をプラス！" },
    counter:  { tag: "04 即興ハモリ",    text: "同じオクターブで原曲と掛け合うおしゃれな対位法プレイ！" },
    ornament: { tag: "04 OCT+ 装飾音",  text: "OCT+ でキラキラ高音オブリガートを重ねて華やかに！" },
    montage:  { tag: "🍄 遊んで弾こう",  text: "遊ぶ・録る・光る鍵盤でセッション、FM-1 1台で全部楽しめる！" }
  }
};

function lerp(a, b, t) { return a + (b - a) * t; }
function clamp01(v) { return Math.max(0, Math.min(1, v)); }

function makeRoundedRectShape(w, h, r) {
  const s = new THREE.Shape();
  const x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.quadraticCurveTo(x + w, y, x + w, y + r);
  s.lineTo(x + w, y + h - r);
  s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h);
  s.quadraticCurveTo(x, y + h, x, y + h - r);
  s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  return s;
}

function makeGlowTexture(hexColor = "#ffffff") {
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 64;
  const g = c.getContext("2d");
  const grad = g.createRadialGradient(32, 32, 2, 32, 32, 31);
  grad.addColorStop(0.0, hexColor);
  grad.addColorStop(0.32, hexColor + "aa");
  grad.addColorStop(0.68, hexColor + "33");
  grad.addColorStop(1.0, hexColor + "00");
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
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
    g.strokeStyle = "#2b2636";
    g.stroke();
  }
  g.fillStyle = fgHex || "#2b2636";
  g.font = "900 44px -apple-system, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(symbol, 48, 50);
  const tex = new THREE.CanvasTexture(c);
  tex.needsUpdate = true;
  return tex;
}

function makeButtonLabelTex(text, color = "#ffffff") {
  const c = document.createElement("canvas");
  c.width = 128;
  c.height = 64;
  const g = c.getContext("2d");
  g.clearRect(0, 0, 128, 64);
  g.fillStyle = color;
  g.font = "900 28px ui-monospace, SFMono-Regular, Menlo, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(text, 64, 34);
  const tex = new THREE.CanvasTexture(c);
  tex.needsUpdate = true;
  return tex;
}

// Procedural bright studio lightbox environment map for tactile Teenage Engineering / toy reflections
function buildStudioEnvMap(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color("#f7efe2");

  const addPanel = (col, pos, rot, scale) => {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(scale[0], scale[1]),
      new THREE.MeshBasicMaterial({ color: col, side: THREE.DoubleSide })
    );
    m.position.set(...pos);
    m.rotation.set(...rot);
    envScene.add(m);
  };
  addPanel("#ffffff", [0, 8, 2], [Math.PI / 2, 0, 0], [16, 12]);
  addPanel("#ffe7c2", [-10, 4, 4], [0, Math.PI / 2, 0], [10, 8]);
  addPanel("#d8f0ff", [10, 5, -2], [0, -Math.PI / 2, 0], [10, 8]);
  addPanel("#ffd6e0", [0, 3, -10], [0, 0, 0], [14, 6]);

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
    // Sunny sky
    g.fillStyle = "#5cc4ff";
    g.fillRect(0, 0, 240, 240);

    // Cute scrolling pixel clouds
    const cx = -((t * 36) % 280);
    g.fillStyle = "#ffffff";
    for (let i = 0; i < 3; i++) {
      const bx = ((cx + i * 110 + 300) % 300) - 40;
      g.fillRect(bx, 28 + (i % 2) * 18, 42, 16);
      g.fillRect(bx + 8, 18 + (i % 2) * 18, 26, 12);
    }

    // Question-style golden star blocks
    const scroll = (t * 68) % 240;
    const blockX = ((220 - scroll + 240) % 240) - 24;
    g.fillStyle = "#f2a922";
    g.fillRect(blockX, 108, 24, 24);
    g.fillStyle = "#ffe57a";
    g.fillRect(blockX + 3, 111, 18, 18);
    g.fillStyle = "#9c5600";
    g.fillRect(blockX + 9, 115, 6, 10);

    // Green retro pipe!
    const pipeX = ((330 - scroll * 1.15 + 280) % 280) - 36;
    g.fillStyle = "#18964e";
    g.fillRect(pipeX, 148, 36, 52);
    g.fillStyle = "#2ed174";
    g.fillRect(pipeX - 4, 138, 44, 14);
    g.fillStyle = "#96ffc4";
    g.fillRect(pipeX + 2, 140, 8, 10);
    g.fillRect(pipeX + 4, 152, 6, 44);

    // Brick ground
    g.fillStyle = "#c95b32";
    g.fillRect(0, 196, 240, 44);
    g.fillStyle = "#f08c54";
    const brickOff = -((t * 68) % 24);
    for (let x = brickOff; x < 264; x += 24) {
      g.fillRect(x, 198, 20, 18);
      g.fillRect(x + 12, 220, 20, 18);
    }

    // Hopping original cute pixel adventurer (red cap!)
    const jumpPhase = (t * 1.85) % 1;
    const jumpY = jumpPhase < 0.45 ? Math.sin((jumpPhase / 0.45) * Math.PI) * 54 : 0;
    const hx = 68, hy = Math.round(166 - jumpY);
    g.fillStyle = "#e03148"; // red cap
    g.fillRect(hx, hy, 22, 9);
    g.fillRect(hx - 2, hy + 5, 28, 4);
    g.fillStyle = "#ffe0bd"; // face
    g.fillRect(hx + 2, hy + 9, 18, 11);
    g.fillStyle = "#221a28"; // eyes
    g.fillRect(hx + 13, hy + 12, 4, 4);
    g.fillStyle = "#2a6ef2"; // overalls
    g.fillRect(hx + 2, hy + 20, 18, 10);

    // Spinning golden coin
    const coinY = 78 + Math.sin(t * 7) * 6;
    const coinW = Math.max(4, Math.round(Math.abs(Math.cos(t * 8)) * 14));
    g.fillStyle = "#ffd633";
    g.fillRect(156 - coinW / 2, coinY, coinW, 18);

    // Top HUD
    g.fillStyle = "rgba(24,20,30,0.65)";
    g.fillRect(0, 0, 240, 24);
    g.fillStyle = "#fff8ee";
    g.font = "900 13px monospace";
    g.fillText("WORLD 1-1    ★ 024", 12, 16);

    if (isRec) {
      // Blinking REC A-B overlay!
      const blink = Math.floor(recT * 5) % 2 === 0;
      g.fillStyle = "rgba(180,22,42,0.88)";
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
    // Classic Red/Cream JAM Studio UI matching our real firmware!
    g.fillStyle = "#1b1418";
    g.fillRect(0, 0, 240, 240);

    // Top header bar
    g.fillStyle = "#b81d31";
    g.fillRect(0, 0, 240, 32);
    g.fillStyle = "#fff7e0";
    g.font = "900 14px monospace";
    g.fillText("JAM STUDIO · LOOP", 12, 21);

    // Left: Speed + Mode badge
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

    // Right: 2x2 田字 4-voice live meters!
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

    // Bottom: 4 Knob Bars (K1..K4)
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

    // Footer pill
    g.fillStyle = "#362930";
    g.fillRect(0, 212, 240, 28);
    g.fillStyle = "#ffe58f";
    g.font = "800 11px monospace";
    g.fillText("[PLAY] GAME   [REC] NEW A-B", 16, 230);
  }

  drawMontage(g, t, ct, pulse) {
    // Joyful retro montage celebration screen!
    const bgCols = ["#c82538", "#2d7cf2", "#1eb57e", "#eab32e"];
    const idx = Math.floor(ct * 2.5) % bgCols.length;
    g.fillStyle = bgCols[idx];
    g.fillRect(0, 0, 240, 240);

    // Checker border
    g.fillStyle = "rgba(255,255,255,0.22)";
    for (let i = 0; i < 12; i++) {
      g.fillRect(((i * 24 + Math.floor(t * 48)) % 264) - 24, 12, 12, 12);
      g.fillRect(((i * 24 - Math.floor(t * 48) + 264) % 264) - 24, 216, 12, 12);
    }

    // Center pixel mushroom badge pulsing!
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

/* ---- Build Cute 3D Voxel Companions (Pixel Mushroom + Golden Star) ---- */
function buildVoxelMushroom() {
  const grp = new THREE.Group();
  const voxel = (x, y, z, col, s = 0.085) => {
    const m = new THREE.Mesh(
      new THREE.BoxGeometry(s, s, s),
      new THREE.MeshStandardMaterial({ color: col, roughness: 0.38, metalness: 0.05 })
    );
    m.position.set(x * s, y * s, z * s);
    m.castShadow = true;
    grp.add(m);
  };
  // Stem (cream)
  for (let x = -1; x <= 1; x++) {
    for (let z = -1; z <= 1; z++) {
      voxel(x, 0, z, "#ffe5c4");
      voxel(x, 1, z, "#ffe5c4");
    }
  }
  // Cute dark eyes
  voxel(-0.6, 1.05, 1.15, "#231c2b", 0.055);
  voxel( 0.6, 1.05, 1.15, "#231c2b", 0.055);
  // Red cap with white spots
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
  const s = 0.075;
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
  // Cute eyes
  const eyeMat = new THREE.MeshBasicMaterial({ color: "#2b2434" });
  [-0.55, 0.55].forEach((ex) => {
    const e = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.075, 0.02), eyeMat);
    e.position.set(ex * s, 0.9 * s, s * 0.78);
    grp.add(e);
  });
  return grp;
}

/* ---- Main 3D FM-1 Showcase Controller ---- */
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
    this.userOrbitUntil = 0;
    this.orbitYaw = 0;
    this.orbitPitch = 0;
    this.dragging = false;
    this.dragX = 0;
    this.dragY = 0;
    this.aspectOverride = null; // null | "16:9" | "9:16"
    this.recorder = null;

    this.audio = new ChiptuneEngine();
    this.screen240 = new Screen240();
    this.particles = [];

    this.initScene();
    this.buildFM1();
    this.buildCompanions();
    this.bindPointerOrbit();
    this.resize();
  }

  initScene() {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color("#fff5e6");
    this.scene.fog = new THREE.Fog("#fff5e6", 9.5, 19);

    this.camera = new THREE.PerspectiveCamera(34, 1, 0.1, 40);
    this.camera.position.set(0.2, 3.6, 5.2);
    this.camTarget = new THREE.Vector3(0, 0.05, 0.1);
    this.camGoalPos = this.camera.position.clone();
    this.camGoalTarget = this.camTarget.clone();

    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.08;
    this.renderer.domElement.style.width = "100%";
    this.renderer.domElement.style.height = "100%";
    this.renderer.domElement.style.display = "block";
    this.renderer.domElement.style.cursor = "grab";
    this.mountEl.appendChild(this.renderer.domElement);

    this.scene.environment = buildStudioEnvMap(this.renderer);

    // Warm Japanese toy studio lighting
    const hemi = new THREE.HemisphereLight("#fff9ee", "#e9d4be", 0.95);
    this.scene.add(hemi);

    const keyLight = new THREE.DirectionalLight("#fff5e4", 1.55);
    keyLight.position.set(3.2, 6.2, 4.4);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    keyLight.shadow.camera.near = 1;
    keyLight.shadow.camera.far = 16;
    keyLight.shadow.camera.left = -4.2;
    keyLight.shadow.camera.right = 4.2;
    keyLight.shadow.camera.top = 3.2;
    keyLight.shadow.camera.bottom = -3.2;
    keyLight.shadow.bias = -0.0005;
    this.scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight("#b8e4ff", 0.65);
    rimLight.position.set(-4.2, 3.0, -3.5);
    this.scene.add(rimLight);

    // Soft pastel studio plinth / tabletop
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(24, 24),
      new THREE.MeshStandardMaterial({ color: "#fdf1df", roughness: 0.92, metalness: 0.0 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -0.22;
    floor.receiveShadow = true;
    this.scene.add(floor);

    // Subtle decorative studio mat under the FM-1
    const matShape = makeRoundedRectShape(4.95, 2.55, 0.34);
    const matGeo = new THREE.ExtrudeGeometry(matShape, { depth: 0.03, bevelEnabled: false });
    matGeo.rotateX(-Math.PI / 2);
    const matMesh = new THREE.Mesh(
      matGeo,
      new THREE.MeshStandardMaterial({ color: "#f6e3c8", roughness: 0.88 })
    );
    matMesh.position.set(0, -0.215, 0.05);
    matMesh.receiveShadow = true;
    this.scene.add(matMesh);
  }

  buildFM1() {
    this.fm1 = new THREE.Group();
    this.scene.add(this.fm1);

    // Dimensions roughly proportional to real M-VAVE FM-1 (~2.35 : 1 wide pocket synth)
    const W = 4.10, D = 1.76, H = 0.28;

    // 1. Tactile Soft-Matte Main Chassis (Teenage Engineering × Retro Toy vibe)
    const bodyShape = makeRoundedRectShape(W, D, 0.14);
    const bodyGeo = new THREE.ExtrudeGeometry(bodyShape, {
      depth: H,
      bevelEnabled: true,
      bevelThickness: 0.035,
      bevelSize: 0.032,
      bevelSegments: 4
    });
    bodyGeo.rotateX(-Math.PI / 2);
    const bodyMat = new THREE.MeshPhysicalMaterial({
      color: "#2b2833",
      roughness: 0.44,
      metalness: 0.06,
      clearcoat: 0.12,
      clearcoatRoughness: 0.45
    });
    const body = new THREE.Mesh(bodyGeo, bodyMat);
    body.position.y = -0.18;
    body.castShadow = true;
    body.receiveShadow = true;
    this.fm1.add(body);

    // Retro crimson-gold accent strip along top edge
    const trim = new THREE.Mesh(
      new THREE.BoxGeometry(W - 0.18, 0.025, 0.045),
      new THREE.MeshStandardMaterial({ color: "#d63046", roughness: 0.35 })
    );
    trim.position.set(0, H - 0.148, -D / 2 + 0.04);
    this.fm1.add(trim);

    const topY = H - 0.145; // Top surface of faceplate

    // Subtle upper deck plate
    const plateShape = makeRoundedRectShape(W - 0.18, 0.96, 0.08);
    const plateGeo = new THREE.ExtrudeGeometry(plateShape, { depth: 0.015, bevelEnabled: false });
    plateGeo.rotateX(-Math.PI / 2);
    const plate = new THREE.Mesh(
      plateGeo,
      new THREE.MeshStandardMaterial({ color: "#34303e", roughness: 0.55, metalness: 0.08 })
    );
    plate.position.set(0, topY, -0.34);
    plate.receiveShadow = true;
    this.fm1.add(plate);

    // Speaker dots (top-left)
    const dotGeo = new THREE.CylinderGeometry(0.015, 0.015, 0.01, 8);
    const dotMat = new THREE.MeshStandardMaterial({ color: "#15131a", roughness: 0.9 });
    for (let r = 0; r < 3; r++) {
      for (let c = 0; c < 4; c++) {
        const d = new THREE.Mesh(dotGeo, dotMat);
        d.position.set(-1.82 + c * 0.055, topY + 0.016, -0.74 + r * 0.055);
        this.fm1.add(d);
      }
    }

    // 2. Central-Left 1:1 Square 240x240 Glossy IPS Display
    const bezel = new THREE.Mesh(
      new THREE.BoxGeometry(0.84, 0.032, 0.84),
      new THREE.MeshPhysicalMaterial({ color: "#151319", roughness: 0.25, clearcoat: 0.8 })
    );
    bezel.position.set(-0.68, topY + 0.018, -0.36);
    this.fm1.add(bezel);

    const screenMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(0.75, 0.75),
      new THREE.MeshBasicMaterial({ map: this.screen240.tex })
    );
    screenMesh.rotation.x = -Math.PI / 2;
    screenMesh.position.set(-0.68, topY + 0.036, -0.36);
    this.fm1.add(screenMesh);

    // Subtle soft screen glow halo
    const scrGlow = new THREE.Sprite(
      new THREE.SpriteMaterial({ map: makeGlowTexture("#ffe8b0"), transparent: true, opacity: 0.22, blending: THREE.AdditiveBlending, depthWrite: false })
    );
    scrGlow.scale.set(1.25, 1.25, 1);
    scrGlow.position.set(-0.68, topY + 0.08, -0.36);
    this.fm1.add(scrGlow);

    // 3. Tactile Rotary Knobs & Encoders (True FM-1 Layout!)
    this.knobs = {};
    const addKnob = (id, x, z, radius, accentHex) => {
      const grp = new THREE.Group();
      grp.position.set(x, topY + 0.018, z);

      // Ring base
      const ring = new THREE.Mesh(
        new THREE.CylinderGeometry(radius + 0.022, radius + 0.028, 0.025, 24),
        new THREE.MeshStandardMaterial({ color: accentHex, roughness: 0.35, metalness: 0.2 })
      );
      ring.position.y = 0.012;
      grp.add(ring);

      // Matte anodized knob cap
      const cap = new THREE.Mesh(
        new THREE.CylinderGeometry(radius * 0.92, radius, 0.145, 24),
        new THREE.MeshPhysicalMaterial({ color: "#1d1a24", roughness: 0.35, metalness: 0.28, clearcoat: 0.25 })
      );
      cap.position.y = 0.085;
      cap.castShadow = true;
      grp.add(cap);

      // Crisp white pointer bar on top
      const ptr = new THREE.Mesh(
        new THREE.BoxGeometry(0.024, 0.018, radius * 0.72),
        new THREE.MeshBasicMaterial({ color: "#fff8ee" })
      );
      ptr.position.set(0, 0.16, -radius * 0.26);
      grp.add(ptr);

      this.fm1.add(grp);
      this.knobs[id] = grp;
    };

    // Left knobs: MASTER, SELECT, ALGORITHM
    addKnob("master", -1.72, -0.42, 0.10, "#eab32e");
    addKnob("select", -1.34, -0.58, 0.10, "#5cc4ff");
    addKnob("alg",    -1.34, -0.22, 0.10, "#ff7a90");
    // Right knobs: K1..K4 + PRESETS
    addKnob("k1",     -0.02, -0.60, 0.095, "#5cc4ff");
    addKnob("k2",      0.38, -0.60, 0.095, "#5cc4ff");
    addKnob("k3",      0.78, -0.60, 0.095, "#5cc4ff");
    addKnob("k4",      1.18, -0.60, 0.095, "#5cc4ff");
    addKnob("presets", 1.68, -0.60, 0.11,  "#4be39c");

    // 4. Translucent Silicone Function Buttons (Exact 2x6 Matrix + OCT-/OCT+)
    this.buttons = {};
    this.glowTextures = {
      white: makeGlowTexture("#ffffff"),
      gold:  makeGlowTexture("#ffe066"),
      red:   makeGlowTexture("#ff546e"),
      mint:  makeGlowTexture("#42f5a7"),
      sky:   makeGlowTexture("#5cc8ff"),
      pink:  makeGlowTexture("#ff7ab8"),
      warn:  makeGlowTexture("#ff7b3b")
    };

    const addBtn = (id, label, x, z, w, d, baseHex, glowKey) => {
      const grp = new THREE.Group();
      grp.position.set(x, topY + 0.025, z);

      const mat = new THREE.MeshPhysicalMaterial({
        color: baseHex,
        emissive: baseHex,
        emissiveIntensity: 0.12,
        roughness: 0.32,
        metalness: 0.02,
        clearcoat: 0.35
      });
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, 0.065, d), mat);
      mesh.position.y = 0.032;
      mesh.castShadow = true;
      grp.add(mesh);

      const lbl = new THREE.Mesh(
        new THREE.PlaneGeometry(w * 0.88, d * 0.65),
        new THREE.MeshBasicMaterial({ map: makeButtonLabelTex(label), transparent: true })
      );
      lbl.rotation.x = -Math.PI / 2;
      lbl.position.y = 0.066;
      grp.add(lbl);

      const glow = new THREE.Sprite(
        new THREE.SpriteMaterial({
          map: this.glowTextures[glowKey] || this.glowTextures.white,
          transparent: true,
          opacity: 0.0,
          blending: THREE.AdditiveBlending,
          depthWrite: false
        })
      );
      glow.scale.set(0.46, 0.46, 1);
      glow.position.y = 0.09;
      grp.add(glow);

      this.fm1.add(grp);
      this.buttons[id] = { grp, mat, glow, baseY: topY + 0.025, press: 0, glowAmt: 0 };
    };

    // OCT- / OCT+ bottom-left
    addBtn("octm", "OCT-", -1.78, -0.02, 0.22, 0.16, "#464257", "sky");
    addBtn("octp", "OCT+", -1.52, -0.02, 0.22, 0.16, "#464257", "gold");

    // 2x6 Function Matrix (Row 1: FX SEL ENV LFO EDIT GLO | Row 2: HOME SAVE ARP SEQ PLAY REC)
    const row1 = [
      ["fx",   "FX",   "#4a3c61", "sky"],
      ["sel",  "SEL",  "#594a28", "gold"],
      ["env",  "ENV",  "#632d3b", "red"],
      ["lfo",  "LFO",  "#634d22", "gold"],
      ["edit", "EDIT", "#52315e", "pink"],
      ["glo",  "GLO",  "#5e4b20", "gold"]
    ];
    const row2 = [
      ["home", "HOME", "#3b4254", "sky"],
      ["save", "SAVE", "#383542", "white"],
      ["arp",  "ARP",  "#244763", "sky"],
      ["seq",  "SEQ",  "#21523f", "mint"],
      ["play", "PLAY", "#1b7a52", "mint"],
      ["rec",  "REC",  "#a82034", "red"]
    ];
    row1.forEach(([id, lbl, col, gk], i) => addBtn(id, lbl, -0.08 + i * 0.36, -0.26, 0.30, 0.17, col, gk));
    row2.forEach(([id, lbl, col, gk], i) => addBtn(id, lbl, -0.08 + i * 0.36, -0.04, 0.30, 0.17, col, gk));

    // 5. Tactile 27-Key Piano Keyboard (F3..G5: 16 white + 11 black keys!)
    const isBlack = [0,1,0,1,0,1,0, 0,1,0,1,0, 0,1,0,1,0,1,0, 0,1,0,1,0, 0,1,0];
    this.pianoKeys = [];
    const whiteW = 0.228;
    const whiteSpacing = 0.242;
    const startX = -((15 * whiteSpacing) / 2);
    let wIdx = 0;

    for (let i = 0; i < 27; i++) {
      const black = isBlack[i] === 1;
      const grp = new THREE.Group();
      const kw = black ? 0.145 : whiteW;
      const kd = black ? 0.37 : 0.62;
      const kh = black ? 0.095 : 0.068;
      const kx = black ? (startX + (wIdx - 0.5) * whiteSpacing) : (startX + wIdx * whiteSpacing);
      const kz = black ? 0.38 : 0.50;
      const ky = topY + (black ? 0.042 : 0.02);
      if (!black) wIdx++;

      grp.position.set(kx, ky, kz);

      const baseCol = black ? "#25212d" : "#faf5eb";
      const mat = new THREE.MeshPhysicalMaterial({
        color: baseCol,
        emissive: "#000000",
        emissiveIntensity: 0,
        roughness: black ? 0.32 : 0.26,
        metalness: 0.0,
        clearcoat: 0.45,
        clearcoatRoughness: 0.25
      });
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(kw, kh, kd), mat);
      mesh.position.y = kh / 2;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      grp.add(mesh);

      const glow = new THREE.Sprite(
        new THREE.SpriteMaterial({
          map: this.glowTextures.gold,
          transparent: true,
          opacity: 0,
          blending: THREE.AdditiveBlending,
          depthWrite: false
        })
      );
      glow.scale.set(0.46, 0.46, 1);
      glow.position.set(0, kh + 0.07, black ? 0.03 : 0.15);
      grp.add(glow);

      this.fm1.add(grp);
      this.pianoKeys.push({ grp, mat, glow, baseY: ky, black, press: 0, targetPress: 0 });
    }
  }

  buildCompanions() {
    // Cute 3D Voxel Pixel Mushroom on the left & Pixel Star on the right!
    this.mushroom = buildVoxelMushroom();
    this.mushroom.position.set(-2.32, -0.14, 0.52);
    this.mushroom.rotation.y = 0.35;
    this.scene.add(this.mushroom);

    this.starBuddy = buildVoxelStar();
    this.starBuddy.position.set(2.30, 0.18, 0.38);
    this.starBuddy.rotation.y = -0.35;
    this.scene.add(this.starBuddy);

    // Prebuilt floating reaction sprite textures
    this.reactTex = {
      note:    makeEmojiSpriteTex("♪", "#fff4c2", "#d63046"),
      star:    makeEmojiSpriteTex("★", "#fff4c2", "#eab32e"),
      oops:    makeEmojiSpriteTex("?!", "#ffe0e6", "#d63046"),
      sweat:   makeEmojiSpriteTex("💦", null, "#3a97f0"),
      heart:   makeEmojiSpriteTex("♥", "#ffe3ec", "#e03568")
    };
  }

  spawnParticle(kind, pos) {
    const tex = this.reactTex[kind] || this.reactTex.note;
    const sp = new THREE.Sprite(
      new THREE.SpriteMaterial({ map: tex, transparent: true, opacity: 1, depthWrite: false })
    );
    sp.position.copy(pos);
    sp.scale.set(0.32, 0.32, 1);
    this.scene.add(sp);
    this.particles.push({
      sp,
      vy: 0.75 + Math.random() * 0.45,
      vx: (Math.random() - 0.5) * 0.35,
      life: 0,
      maxLife: 1.05
    });
  }

  bindPointerOrbit() {
    const dom = this.renderer.domElement;
    const down = (e) => {
      this.dragging = true;
      this.dragX = e.clientX;
      this.dragY = e.clientY;
      dom.style.cursor = "grabbing";
    };
    const move = (e) => {
      if (!this.dragging) return;
      const dx = e.clientX - this.dragX;
      const dy = e.clientY - this.dragY;
      this.dragX = e.clientX;
      this.dragY = e.clientY;
      this.orbitYaw = Math.max(-1.1, Math.min(1.1, this.orbitYaw - dx * 0.006));
      this.orbitPitch = Math.max(-0.35, Math.min(0.55, this.orbitPitch + dy * 0.005));
      this.userOrbitUntil = performance.now() + 3500;
    };
    const up = () => {
      this.dragging = false;
      dom.style.cursor = "grab";
    };
    dom.addEventListener("pointerdown", down);
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  }

  setLang(lang) {
    this.lang = CAPTIONS[lang] ? lang : "zh";
    this.emitCaption();
  }

  setAudioEnabled(on) {
    this.audio.setEnabled(on);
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
    const width = w || this.mountEl.clientWidth || 390;
    const height = h || this.mountEl.clientHeight || 390;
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

    // Locate current chapter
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
      this.emitCaption();
      this.onChapterChange(ch.id);
      if (ch.id === "rec") this.audio.playRecBeep(false);
    }

    // Configure audio engine for current chapter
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
      speedPct = lerp(100, 60, clamp01(ct / 1.1));
      this.audio.tempoScale = speedPct / 100;
      this.audio.playerMode = "clumsy";
      this.audio.leadMuted = false;
    } else if (ch.id === "fluent") {
      speedPct = lerp(60, 88, clamp01(ct / 1.4));
      this.audio.tempoScale = speedPct / 100;
      this.audio.playerMode = "fluent";
      this.audio.leadMuted = true; // Karaoke backing so player's fluent playing shines!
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

    // Spawn cute 8-bit particles on musical events!
    if (ev) {
      if (ev.isWrong) {
        this.spawnParticle("oops", new THREE.Vector3(-2.25, 0.45, 0.55));
        this.spawnParticle("sweat", new THREE.Vector3(0.0, 0.35, 0.65));
      } else if (ch.id === "fluent" && ev.pNote && ev.step % 4 === 0) {
        this.spawnParticle("star", new THREE.Vector3((Math.random() - 0.5) * 1.4, 0.35, 0.55));
      } else if (ch.id === "ornament" && ev.pNote && ev.step % 3 === 0) {
        this.spawnParticle("note", new THREE.Vector3(0.9 + Math.random() * 0.9, 0.38, 0.5));
      } else if (ch.id === "montage" && ev.step % 4 === 0) {
        this.spawnParticle(ev.step % 8 === 0 ? "heart" : "star", new THREE.Vector3((Math.random() - 0.5) * 3.2, 0.4, 0.4));
      } else if (ch.id === "game" && ev.step % 8 === 0) {
        this.audio.playJumpSfx();
      }
    }

    // ---- Camera Choreography per Chapter (generous framing so FM-1 + buddies never clip!) ----
    const portrait = this.camera.aspect < 0.85;
    const zMul = portrait ? 1.55 : 1.0;
    if (ch.id === "game") {
      this.camGoalPos.set(-0.15 + Math.sin(ct * 0.6) * 0.3, 3.45, 4.95 * zMul);
      this.camGoalTarget.set(0.0, 0.0, 0.08);
    } else if (ch.id === "rec") {
      this.camGoalPos.set(1.15, 2.95, 3.75 * zMul);
      this.camGoalTarget.set(0.55, 0.05, -0.05);
    } else if (ch.id === "clumsy") {
      this.camGoalPos.set(-0.75, 2.95, 4.10 * zMul);
      this.camGoalTarget.set(-0.35, 0.02, 0.16);
    } else if (ch.id === "fluent") {
      this.camGoalPos.set(0.10, 3.05, 4.35 * zMul);
      this.camGoalTarget.set(0.05, 0.0, 0.22);
    } else if (ch.id === "alberti") {
      this.camGoalPos.set(-1.05, 2.85, 4.15 * zMul);
      this.camGoalTarget.set(-0.55, 0.0, 0.26);
    } else if (ch.id === "counter") {
      this.camGoalPos.set(0.0, 3.05, 4.35 * zMul);
      this.camGoalTarget.set(0.0, 0.0, 0.24);
    } else if (ch.id === "ornament") {
      this.camGoalPos.set(1.05, 2.85, 4.15 * zMul);
      this.camGoalTarget.set(0.55, 0.0, 0.26);
    } else {
      // Hero orbit finale
      const ang = (ct / 4.5) * Math.PI * 0.55 - 0.3;
      this.camGoalPos.set(Math.sin(ang) * 5.0 * zMul, 3.45, Math.cos(ang) * 5.2 * zMul);
      this.camGoalTarget.set(0, 0.02, 0.08);
    }

    // Apply user drag offset if recently dragged, else decay smoothly back to choreographed camera
    if (performance.now() > this.userOrbitUntil && !this.dragging) {
      this.orbitYaw = lerp(this.orbitYaw, 0, dt * 2.4);
      this.orbitPitch = lerp(this.orbitPitch, 0, dt * 2.4);
    }
    const desired = this.camGoalPos.clone();
    if (Math.abs(this.orbitYaw) > 0.002 || Math.abs(this.orbitPitch) > 0.002) {
      const r = desired.length();
      const baseYaw = Math.atan2(desired.x, desired.z) + this.orbitYaw;
      desired.x = Math.sin(baseYaw) * r;
      desired.z = Math.cos(baseYaw) * r;
      desired.y = Math.max(1.1, desired.y + this.orbitPitch * 3.0);
    }
    this.camera.position.lerp(desired, Math.min(1, dt * 3.8));
    this.camTarget.lerp(this.camGoalTarget, Math.min(1, dt * 4.2));
    this.camera.lookAt(this.camTarget);

    // ---- Animate Knobs ----
    this.knobs.select.rotation.y = lerp(this.knobs.select.rotation.y, (100 - speedPct) * 0.055, dt * 5);
    this.knobs.k1.rotation.y = Math.sin(this.time * 0.8) * 0.6;
    this.knobs.k4.rotation.y = 0.5 + Math.cos(this.time * 0.6) * 0.4;
    if (ch.id === "alberti" || ch.id === "ornament") {
      this.knobs.presets.rotation.y += dt * 1.4;
    }

    // ---- Animate Function Buttons & LED Glows ----
    Object.values(this.buttons).forEach((b) => {
      b.press = lerp(b.press, 0, dt * 12);
      b.glowAmt = lerp(b.glowAmt, 0.08, dt * 8);
    });
    const lightBtn = (id, glow = 0.9, press = 0) => {
      const b = this.buttons[id];
      if (!b) return;
      b.glowAmt = Math.max(b.glowAmt, glow);
      b.press = Math.max(b.press, press);
    };

    if (ch.id === "rec") {
      const tap1 = ct < 0.35 ? 1 : 0;
      const tap2 = (ct > 2.35 && ct < 2.75) ? 1 : 0;
      lightBtn("rec", 0.55 + Math.abs(Math.sin(ct * 10)) * 0.5, tap1 || tap2);
      if (ct > 2.5) lightBtn("play", 0.9, 0);
    } else if (ch.id !== "game") {
      lightBtn("play", 0.85, 0);
      lightBtn("env", ch.id === "fluent" ? 0.15 : 0.65, ch.id === "fluent" && ct < 0.35 ? 1 : 0);
      lightBtn("lfo", 0.55, 0);
      lightBtn("arp", 0.55, 0);
      lightBtn("seq", 0.55, 0);
      if (ch.id === "alberti")  lightBtn("octm", 1.0, ct < 0.4 ? 1 : 0);
      if (ch.id === "ornament") lightBtn("octp", 1.0, ct < 0.4 ? 1 : 0);
      if (ch.id === "montage")  { lightBtn("rec", 0.8, 0); lightBtn("fx", 0.8, 0); }
    }

    Object.values(this.buttons).forEach((b) => {
      b.grp.position.y = b.baseY - b.press * 0.028;
      b.mat.emissiveIntensity = 0.08 + b.glowAmt * 0.85;
      b.glow.material.opacity = b.glowAmt * 0.65;
    });

    // ---- Animate 27 Piano Keys + Additive Soft LED Bloom! ----
    const isWrongNow = (this.time - this.audio.lastMistakeAt) < 0.35 && ch.id === "clumsy";
    const gamePadJump = ch.id === "game" && ((this.time * 1.85) % 1) < 0.25;
    const gamePadRight = ch.id === "game";

    for (let i = 0; i < 27; i++) {
      const pk = this.pianoKeys[i];
      let targetPress = 0;
      let emitHex = 0x000000;
      let emitInt = 0;
      let glowMap = this.glowTextures.gold;
      let glowOp = 0;

      if (ch.id === "game") {
        // Light the active gamepad keys subtly, press Right (4) and Jump A (26)!
        if (i === 4 && gamePadRight) { targetPress = 0.7; emitHex = 0xff5c72; emitInt = 0.45; glowMap = this.glowTextures.red; glowOp = 0.4; }
        if (i === 26 && gamePadJump) { targetPress = 1.0; emitHex = 0x42f5a7; emitInt = 0.85; glowMap = this.glowTextures.mint; glowOp = 0.75; }
        if (i === 0 || i === 2 || i === 3 || i === 24) { emitHex = 0xffd166; emitInt = 0.14; }
      } else {
        // JAM Studio glowing guide LEDs + physical player keypresses!
        if (i === this.audio.activeLeadKey) {
          emitHex = 0xffe066; emitInt = 0.95; glowMap = this.glowTextures.gold; glowOp = 0.72;
        } else if (i === this.audio.activeHarmKey) {
          emitHex = 0x5cc8ff; emitInt = 0.42; glowMap = this.glowTextures.sky; glowOp = 0.32;
        }
        if (i === this.audio.activePlayerKey) {
          targetPress = 1.0;
          if (ch.id === "clumsy" && isWrongNow) {
            emitHex = 0xff5a36; emitInt = 1.1; glowMap = this.glowTextures.warn; glowOp = 0.88;
          } else if (ch.id === "alberti") {
            emitHex = 0x5cc8ff; emitInt = 0.95; glowMap = this.glowTextures.sky; glowOp = 0.80;
          } else if (ch.id === "counter") {
            emitHex = 0xff7ab8; emitInt = 0.95; glowMap = this.glowTextures.pink; glowOp = 0.80;
          } else if (ch.id === "ornament" || ch.id === "fluent" || ch.id === "montage") {
            emitHex = 0x42f5a7; emitInt = 1.05; glowMap = this.glowTextures.mint; glowOp = 0.85;
          }
        }
      }

      pk.press = lerp(pk.press, targetPress, Math.min(1, dt * 22));
      pk.grp.position.y = pk.baseY - pk.press * 0.036;
      pk.mat.emissive.setHex(emitHex);
      pk.mat.emissiveIntensity = emitInt;
      pk.glow.material.map = glowMap;
      pk.glow.material.opacity = lerp(pk.glow.material.opacity, glowOp, Math.min(1, dt * 16));
    }

    // ---- Animate Hopping 3D Voxel Mushroom & Golden Star Buddies ----
    const hop = Math.abs(Math.sin(this.time * 5.2 * this.audio.tempoScale));
    const energy = (ch.id === "fluent" || ch.id === "ornament" || ch.id === "montage") ? 0.24 : 0.12;
    this.mushroom.position.y = -0.14 + hop * energy;
    this.mushroom.rotation.z = isWrongNow ? 0.34 : Math.sin(this.time * 4) * 0.08;
    if (ch.id === "montage") this.mushroom.rotation.y += dt * 3.5;

    this.starBuddy.position.y = 0.18 + Math.sin(this.time * 4.5) * 0.14 + this.audio.pulseLevel * 0.08;
    this.starBuddy.rotation.y = -0.35 + Math.sin(this.time * 2.5) * 0.5;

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

    // ---- Update Live 240x240 IPS Screen Texture ----
    this.screen240.draw(ch.id, this.time, ct, this.audio.pulseLevel, speedPct, isWrongNow);
  }

  /* ---- 1-Click 60fps Video Export (16:9 YouTube or 9:16 Shorts/Reels) with Synced Audio! ---- */
  async recordDemoVideo(ratio = "16:9", onProgress = () => {}) {
    if (!window.MediaRecorder) throw new Error("MediaRecorder not supported in this browser");
    const prevW = this.mountEl.clientWidth;
    const prevH = this.mountEl.clientHeight;
    const recW = ratio === "9:16" ? 720 : 1280;
    const recH = ratio === "9:16" ? 1280 : 720;

    // Enable chiptune audio and restart cleanly from Scene 1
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
