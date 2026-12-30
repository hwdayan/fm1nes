// SPDX-License-Identifier: MPL-2.0
// Jamtendo — Shared 60fps 8-Bit Underwater Platformer Banner (Yellow Submarine + Tall Pineapple House)
// + Full-Page Faint Ambient Bubbles & Vertical Botanical Seaweed + Synced Ocean/Sand Theme Toggle

const THEME_STORAGE_KEY = "jamtendo_bg_theme";

const PAL = {
  ".": null,
  "k": "#17181a", // matte charcoal editorial ink
  "y": "#f1b84d", // cocktail marigold honey
  "l": "#fce1a1", // warm honey highlight
  "o": "#d87d34", // warm amber-terracotta shade
  "r": "#e86430", // iconic burnt terracotta orange
  "d": "#bd491d", // deep terracotta shade
  "w": "#fbfaf2", // warm beach sand ivory
  "c": "#9bc7e2", // coastal sky glass
  "p": "#f2a488", // warm muted coral-peach
  "q": "#d67757", // deeper coral-peach
  "g": "#479263", // botanical cactus green
  "h": "#76b98b", // leaf highlight green
  "f": "#2e6d47", // deep pine green
  "b": "#d85f2e", // terracotta brick
  "t": "#f2946d", // brick top highlight
  "s": "#9e3f19"  // brick shadow
};

const SPR_SUB = [
  "...........kkk..........",
  "..........kyyk..........",
  "..........kyk...........",
  "........kkkykkk.........",
  ".......kyyyyyyyk........",
  "....kkkkyyyyyyykkkk.....",
  ".rkkyyyyyyyyyyyyyyykk...",
  "rrkyycwyycwyycwyyyyyryk.",
  "rrkyyccyyccyyccyyyyyyyrk",
  ".rkkyyyyyyyyyyyyyyyyk...",
  "....kooooooooooooook....",
  "......kkkkkkkkkkkk......"
];

const SPR_GIANT_FISH_A = [
  ".....kkkkk..........",
  "....kyyyyykk........",
  "...kyyyyyyyyk.......",
  "..kkkrrrrrrrkk...kk.",
  ".kwwkrrrrrrrrrk.kyyk",
  "kwwwkrrrrwwwrrrkkyyk",
  "kwwkkrrrwwwwrrrkkryk",
  "kooorrrrwwwwwrrkkyyk",
  "koorrrrrrwwwrrrrkyyk",
  ".kddrrrrrrrrrrrk.kk.",
  "..kkwwwwwwwwwkk.....",
  "....kkkkkkkkk......."
];

const SPR_GIANT_FISH_B = [
  ".....kkkkk..........",
  "....kyyyyykk........",
  "...kyyyyyyyyk.......",
  "..kkkrrrrrrrkk...kk.",
  ".kwwkrrrrrrrrrk.kyyk",
  "kwwwkrrrrrrrrrrkkyyk",
  "kwwkkrrrwwwrrrrkkryk",
  "kooorrrwwwwwwrrkkyyk",
  "koorrrrrwwwwrrrrkyyk",
  ".kddrrrrrrrrrrrk.kk.",
  "..kkwwwwwwwwwkk.....",
  "....kkkkkkkkk......."
];

const SPR_BABY_FISH = [
  "...kkk....",
  "..kyyyk...",
  ".krrrrrk.k",
  "kwkrrwrrky",
  "korrwwwrky",
  ".kwwwwwk.k",
  "..kkkkk..."
];

const SPR_BRICK = [
  "kkkkkkkkkk",
  "kttttttttk",
  "kbbbbkbbbk",
  "kbbbbkbbbk",
  "kssssksssk",
  "kkkkkkkkkk",
  "kttktktttk",
  "kbbkbbkbbk",
  "kssksskssk",
  "kkkkkkkkkk"
];

const SPR_QBLOCK = [
  "kkkkkkkkkk",
  "kllllllllk",
  "kykyyyyykk",
  "kyywwwyyyk",
  "kyyyyywyyk",
  "kyyywwyyyk",
  "kyyyyyyyyk",
  "kykkywkyyk",
  "kooooooook",
  "kkkkkkkkkk"
];

const SPR_COIN_A = [
  ".kkkk.",
  "kyllok",
  "kyllyk",
  "kyllyk",
  "kyllyk",
  "kyllyk",
  "kyyyok",
  ".kkkk."
];

const SPR_COIN_B = [
  "..kk..",
  ".klyk.",
  ".klyk.",
  ".klyk.",
  ".klyk.",
  ".klyk.",
  ".kyok.",
  "..kk.."
];

const SPR_JELLY_A = [
  "..kkkkk..",
  ".kpppppk.",
  "kpwpppppk",
  "kpkpppkpk",
  "kpppppppk",
  ".kkkkkkk.",
  ".p.q.p.q.",
  "p..q..p.q",
  ".p.q.p..."
];

const SPR_JELLY_B = [
  "...kkk...",
  ".kkpppkk.",
  "kpwpppppk",
  "kpkpppkpk",
  ".kpppppk.",
  "..kkkkk..",
  "..p.q.p..",
  ".p..q..p.",
  "..p.q.p.."
];

// Tall 2/3-height Giant Underwater Pineapple House (18x29 @ scale 2 => 36x58)
const SPR_PINEAPPLE = [
  ".......k..k.......",
  "......khkkhk......",
  "...k..kghhgk..k...",
  "..khkkkgfhgkkkhk..",
  ".kghhkkggggkkhhgk.",
  "..kghhkggggkhhgk..",
  "...kggkggggkggk...",
  "....kggkggkggk....",
  ".....kkkkkkkk.....",
  "....kyoyoyoyok....",
  "...koyoyoyoyoyk...",
  "..kyoyoyoyoyoyok..",
  "..koyoyokkoyoyyk..",
  ".kyoyoykcwkoyoyok.",
  ".koyoyokcckoyoyyk.",
  ".kyoyoyokkoyoyyok.",
  ".koyoyoyoyoyoyoyk.",
  ".kyoyoyoyoyoyoyok.",
  ".koyoyoyoyoyoyoyk.",
  ".kyoyoyoyoyoyoyok.",
  ".koyoyoyokkoyoyyk.",
  ".kyoyoyokcwkoyyok.",
  ".koyoyoykcckoyoyk.",
  ".kyoyoyoykkoyoyok.",
  "..koyokkkkyoyoyk..",
  "..kyokcccckoyyok..",
  "..koykccwckoyoyk..",
  "...kykcccckoyyk...",
  "....kkkkkkkkkk...."
];

export function initOceanStage({ stageEl, bgCanvas, bannerCanvas, coinsEl, clockEl, themeButtons }) {
  // 1. Synced Ocean / Warm Sand theme switcher (persisted across index.html & manual.html)
  let curTheme = "ocean";
  try {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "sand" || saved === "ocean") curTheme = saved;
  } catch (_) {}

  function applyBgTheme(mode) {
    curTheme = mode === "sand" ? "sand" : "ocean";
    if (stageEl) stageEl.classList.toggle("bg-sand", curTheme === "sand");
    if (themeButtons && themeButtons.length) {
      themeButtons.forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.bg === curTheme);
      });
    }
    try { localStorage.setItem(THEME_STORAGE_KEY, curTheme); } catch (_) {}
  }

  if (themeButtons && themeButtons.length) {
    themeButtons.forEach((btn) => {
      btn.addEventListener("click", () => applyBgTheme(btn.dataset.bg));
    });
  }
  applyBgTheme(curTheme);

  // 2. Full-Page Faint Ambient Bubbles & Vertical Botanical Kelp (aspect-matched crisp square pixels!)
  const bgCtx = bgCanvas ? bgCanvas.getContext("2d") : null;
  if (bgCtx) bgCtx.imageSmoothingEnabled = false;

  const BG_W = 320;
  let bgH = 280;
  function syncBgCanvasAspect() {
    if (!bgCanvas || !stageEl) return;
    const rw = Math.max(320, stageEl.clientWidth || 1000);
    const rh = Math.max(280, stageEl.clientHeight || 900);
    const targetH = Math.min(900, Math.max(240, Math.round(BG_W * (rh / rw))));
    if (bgCanvas.width !== BG_W || Math.abs(bgCanvas.height - targetH) > 8) {
      bgCanvas.width = BG_W;
      bgCanvas.height = targetH;
      bgH = targetH;
      if (bgCtx) bgCtx.imageSmoothingEnabled = false;
    }
  }
  syncBgCanvasAspect();
  window.addEventListener("resize", syncBgCanvasAspect);

  const bgKelpStrands = [
    { x: 10,  hFrac: 0.62, ph: 0.2, w: 3 },
    { x: 22,  hFrac: 0.42, ph: 1.5, w: 2 },
    { x: 48,  hFrac: 0.72, ph: 2.8, w: 3 },
    { x: 96,  hFrac: 0.54, ph: 0.9, w: 2 },
    { x: 154, hFrac: 0.68, ph: 3.4, w: 3 },
    { x: 168, hFrac: 0.40, ph: 1.9, w: 2 },
    { x: 224, hFrac: 0.58, ph: 2.2, w: 2 },
    { x: 274, hFrac: 0.70, ph: 0.6, w: 3 },
    { x: 296, hFrac: 0.48, ph: 3.9, w: 2 },
    { x: 308, hFrac: 0.64, ph: 1.2, w: 3 }
  ];

  // Fixed constant count of faint background bubbles (never grows!)
  const BG_BUBBLE_COUNT = 32;
  const bgBubbles = [];
  for (let i = 0; i < BG_BUBBLE_COUNT; i++) {
    bgBubbles.push({
      x: Math.random() * BG_W,
      y: Math.random() * bgH,
      r: Math.random() > 0.68 ? 3 : 2,
      spd: 6 + Math.random() * 8,
      wob: Math.random() * 6.28,
      alpha: 0.14 + Math.random() * 0.16
    });
  }

  function renderBgAmbient(t, dt) {
    if (!bgCtx || !bgCanvas) return;
    const isSand = curTheme === "sand";
    const W = bgCanvas.width, H = bgCanvas.height;
    bgCtx.clearRect(0, 0, W, H);

    const kelpMain = isSand ? "rgba(71, 146, 99, 0.13)" : "rgba(205, 227, 210, 0.15)";
    const kelpLeaf = isSand ? "rgba(71, 146, 99, 0.09)" : "rgba(251, 250, 242, 0.11)";
    const bubRgb   = isSand ? "100, 163, 204" : "251, 250, 242";

    for (let i = 0; i < bgKelpStrands.length; i++) {
      const k = bgKelpStrands[i];
      const kh = Math.round(H * k.hFrac);
      for (let seg = 0; seg < kh; seg += 4) {
        const sway = Math.round(Math.sin(t * 1.15 + k.ph + seg * 0.035) * (1.2 + seg * 0.012));
        const sx = Math.round(k.x + sway);
        const sy = H - seg - 4;
        bgCtx.fillStyle = kelpMain;
        bgCtx.fillRect(sx, sy, k.w, 4);
        if (seg > 12 && seg % 16 === 0) {
          const side = (seg % 32 === 0) ? -3 : k.w;
          bgCtx.fillStyle = kelpLeaf;
          bgCtx.fillRect(sx + side, sy + 1, 3, 2);
        }
      }
    }

    for (let i = 0; i < bgBubbles.length; i++) {
      const b = bgBubbles[i];
      b.y -= b.spd * dt;
      if (b.y < -6) { b.y = H + 4; b.x = Math.random() * W; }
      const bx = Math.round(b.x + Math.sin(t * 1.8 + b.wob) * 2.5);
      const by = Math.round(b.y);
      bgCtx.fillStyle = `rgba(${bubRgb}, ${b.alpha.toFixed(2)})`;
      bgCtx.fillRect(bx, by, b.r, b.r);
      if (b.r >= 3) {
        bgCtx.fillStyle = `rgba(${bubRgb}, ${(b.alpha * 1.45).toFixed(2)})`;
        bgCtx.fillRect(bx, by, 1, 1);
      }
    }
  }

  // 3. Top 60fps 8-Bit Underwater Platformer Banner
  const ctx = bannerCanvas ? bannerCanvas.getContext("2d") : null;
  if (ctx) ctx.imageSmoothingEnabled = false;

  function drawSpr(spr, ox, oy, scale = 1) {
    for (let y = 0; y < spr.length; y++) {
      const row = spr[y];
      for (let x = 0; x < row.length; x++) {
        const col = PAL[row[x]];
        if (!col) continue;
        ctx.fillStyle = col;
        ctx.fillRect(Math.round(ox + x * scale), Math.round(oy + y * scale), scale, scale);
      }
    }
  }

  function drawWarpPipe(px, topY, bottomY) {
    const x = Math.round(px);
    ctx.fillStyle = "#17181a"; ctx.fillRect(x - 2, topY, 22, 8);
    ctx.fillStyle = "#479263"; ctx.fillRect(x - 1, topY + 1, 20, 6);
    ctx.fillStyle = "#76b98b"; ctx.fillRect(x + 1, topY + 1, 4, 6);
    ctx.fillStyle = "#2e6d47"; ctx.fillRect(x + 14, topY + 1, 5, 6);
    const h = Math.max(4, bottomY - (topY + 8));
    ctx.fillStyle = "#17181a"; ctx.fillRect(x, topY + 8, 18, h);
    ctx.fillStyle = "#479263"; ctx.fillRect(x + 1, topY + 8, 16, h);
    ctx.fillStyle = "#76b98b"; ctx.fillRect(x + 3, topY + 8, 3, h);
    ctx.fillStyle = "#2e6d47"; ctx.fillRect(x + 13, topY + 8, 4, h);
  }

  // Fixed constant-size pool of 20 banner bubbles (NEVER pushes/grows — exact same count at t=0 and t=∞!)
  const BANNER_BUBBLE_COUNT = 20;
  const bubbles = [];
  for (let i = 0; i < BANNER_BUBBLE_COUNT; i++) {
    bubbles.push({
      x: Math.random() * 440,
      y: 8 + Math.random() * 62,
      r: i % 3 === 0 ? 3 : 2,
      spd: 9 + (i % 5) * 2,
      wob: (i / BANNER_BUBBLE_COUNT) * 6.28
    });
  }

  const babyFish = [
    { x: 185, y: 36, spd: -17, ph: 0.4 },
    { x: 215, y: 40, spd: -17, ph: 1.5 },
    { x: 328, y: 24, spd: -22, ph: 2.3 },
    { x: 396, y: 32, spd: -19, ph: 3.7 }
  ];

  const kelps = [16, 30, 148, 250, 266, 362, 418];

  let lastMs = performance.now();
  let subX = 68;
  let giantX = 165;
  let coinCount = 8;
  let clockVal = 282;
  let clockAcc = 0;
  let qBounce = 0;

  function renderBanner(t, dt) {
    if (!ctx || !bannerCanvas) return;
    const W = bannerCanvas.width;

    clockAcc += dt;
    if (clockAcc >= 1.2) {
      clockAcc = 0;
      clockVal = clockVal <= 100 ? 299 : clockVal - 1;
      if (clockEl) clockEl.textContent = String(clockVal);
    }

    // Coastal sky-blue -> vintage sea-blue bands
    ctx.fillStyle = "#64a3cc"; ctx.fillRect(0, 0, W, 18);
    ctx.fillStyle = "#5391be"; ctx.fillRect(0, 18, W, 22);
    ctx.fillStyle = "#437cb0"; ctx.fillRect(0, 40, W, 20);
    ctx.fillStyle = "#34679e"; ctx.fillRect(0, 60, W, 16);

    // Warm-ivory caustic wave shimmer
    ctx.fillStyle = "rgba(251, 250, 242, 0.14)";
    for (let y = 4; y < 68; y += 12) {
      for (let x = 0; x < W; x += 28) {
        const sx = Math.round(x + Math.sin(t * 1.4 + y * 0.2) * 5);
        ctx.fillRect(sx, y, 12, 2);
        ctx.fillRect(sx + 10, y + 4, 8, 2);
      }
    }

    // Distant reef spires & coral shelves
    ctx.fillStyle = "rgba(33, 66, 107, 0.56)";
    [26, 118, 228, 342, 410].forEach((rx, i) => {
      const rh = 34 + (i % 3) * 10;
      ctx.fillRect(rx, 74 - rh, 22, rh);
      ctx.fillRect(rx + 4, 74 - rh - 8, 14, 10);
      ctx.fillRect(rx + 7, 74 - rh - 14, 8, 8);
    });
    [
      { x: 52,  y: 54, w: 30, col: "#b9674e" },
      { x: 162, y: 48, w: 28, col: "#447e7e" },
      { x: 274, y: 56, w: 34, col: "#b9674e" },
      { x: 382, y: 46, w: 26, col: "#447e7e" }
    ].forEach((s) => {
      ctx.fillStyle = "rgba(23, 24, 26, 0.28)"; ctx.fillRect(s.x + Math.floor(s.w / 2) - 3, s.y + 4, 6, 20);
      ctx.fillStyle = s.col; ctx.fillRect(s.x, s.y, s.w, 5);
      ctx.fillStyle = "rgba(251, 250, 242, 0.2)"; ctx.fillRect(s.x + 3, s.y, s.w - 6, 2);
    });

    // Top moss rim
    ctx.fillStyle = "#26282b"; ctx.fillRect(0, 0, W, 3);
    ctx.fillStyle = "#479263";
    for (let x = 0; x < W; x += 14) ctx.fillRect(x, 2, 8, 2);

    // Swaying kelp
    kelps.forEach((kx, idx) => {
      const h = 16 + (idx % 3) * 8;
      for (let seg = 0; seg < h; seg += 2) {
        const sway = Math.round(Math.sin(t * 2.5 + idx * 1.1 + seg * 0.22) * (seg / 7));
        ctx.fillStyle = (seg % 4 === 0) ? "#76b98b" : "#3a7d53";
        ctx.fillRect(kx + sway, 72 - seg, 3, 2);
      }
    });

    // Tall 2/3-height Giant Underwater Pineapple House + Chimney
    ctx.fillStyle = "#17181a"; ctx.fillRect(105, 40, 9, 5); ctx.fillRect(110, 32, 5, 10);
    ctx.fillStyle = "#9bc7e2"; ctx.fillRect(106, 41, 7, 3); ctx.fillRect(111, 33, 3, 8);
    drawSpr(SPR_PINEAPPLE, 72, 17, 2);

    // Climbing Sky Vine from ?-Block
    const qBlockX = 294;
    const qBlockY = 44;
    const vineHeight = 14 + Math.round((Math.sin(t * 1.1) * 0.5 + 0.5) * 28);
    for (let vy = 0; vy < vineHeight; vy += 4) {
      const vx = qBlockX + 4 + Math.round(Math.sin(t * 2.4 + vy * 0.3) * 1);
      ctx.fillStyle = "#17181a"; ctx.fillRect(vx - 1, qBlockY - vy - 4, 4, 4);
      ctx.fillStyle = "#479263"; ctx.fillRect(vx, qBlockY - vy - 4, 2, 4);
      if (vy % 8 === 0) {
        const dir = (vy % 16 === 0) ? -4 : 3;
        ctx.fillStyle = "#17181a"; ctx.fillRect(vx + dir, qBlockY - vy - 3, 4, 3);
        ctx.fillStyle = "#76b98b"; ctx.fillRect(vx + dir + 1, qBlockY - vy - 2, 2, 1);
      }
    }

    // Floating [BRICK][?][BRICK]
    if (qBounce > 0) qBounce = Math.max(0, qBounce - dt * 14);
    const qYOffset = -Math.round(Math.sin(qBounce * Math.PI) * 5);
    drawSpr(SPR_BRICK, qBlockX - 10, qBlockY, 1);
    drawSpr(SPR_QBLOCK, qBlockX, qBlockY + qYOffset, 1);
    drawSpr(SPR_BRICK, qBlockX + 10, qBlockY, 1);

    // Spinning coins
    const coinSpr = Math.floor(t * 6) % 2 === 0 ? SPR_COIN_A : SPR_COIN_B;
    [{ x: 244, y: 18 }, { x: 256, y: 14 }, { x: 268, y: 18 }].forEach((c, i) => {
      drawSpr(coinSpr, c.x, c.y + Math.round(Math.sin(t * 3 + i) * 1.5), 1);
    });

    // Cactus-green warp pipe
    drawWarpPipe(384, 54, 74);

    // Giant winged reef fish + babies
    giantX -= dt * 13;
    if (giantX < -52) giantX = W + 24;
    const giantY = 39 + Math.round(Math.sin(t * 1.9) * 4);
    drawSpr(Math.floor(t * 5) % 2 === 0 ? SPR_GIANT_FISH_A : SPR_GIANT_FISH_B, giantX, giantY, 2);

    babyFish.forEach((f) => {
      f.x += f.spd * dt;
      if (f.x < -16) f.x = W + 14;
      drawSpr(SPR_BABY_FISH, f.x, f.y + Math.round(Math.sin(t * 3.5 + f.ph) * 3), 1);
    });

    // Jellyfish
    drawSpr(Math.floor(t * 3.2) % 2 === 0 ? SPR_JELLY_A : SPR_JELLY_B,
            46 + Math.round(Math.sin(t * 0.9) * 6), 24 + Math.round(Math.sin(t * 2.4) * 5), 1);

    // Yellow Submarine
    const prevSubX = subX;
    subX += dt * 28;
    if (subX > W + 30) subX = -56;
    if (prevSubX < qBlockX - 20 && subX >= qBlockX - 20) {
      qBounce = 1;
      coinCount = (coinCount + 1) % 99;
      if (coinsEl) coinsEl.textContent = "× " + String(coinCount).padStart(2, "0");
    }
    const subY = 14 + Math.round(Math.sin(t * 2.8) * 3.5);
    drawSpr(SPR_SUB, subX, subY, 2);

    ctx.fillStyle = Math.floor(t * 18) % 2 === 0 ? "#fbfaf2" : "#e86430";
    ctx.fillRect(Math.round(subX - 2), Math.round(subY + 11), 3, Math.floor(t * 18) % 2 === 0 ? 10 : 4);

    // Marigold musical note above submarine
    const nx = Math.round(subX + 20 + Math.sin(t * 4) * 3);
    const ny = Math.round(subY - 4 - ((t * 10) % 9));
    ctx.fillStyle = "#f1b84d";
    ctx.fillRect(nx, ny, 2, 5);
    ctx.fillRect(nx + 2, ny, 3, 2);
    ctx.fillRect(nx - 2, ny + 3, 3, 3);

    // Terracotta brick + reef rock seabed
    ctx.fillStyle = "#26282b"; ctx.fillRect(0, 74, W, 12);
    ctx.fillStyle = "#26282b"; ctx.fillRect(156, 66, 48, 10);
    ctx.fillStyle = "#479263"; ctx.fillRect(156, 65, 48, 2);
    ctx.fillStyle = "#e86430"; ctx.fillRect(172, 69, 4, 6); ctx.fillRect(178, 71, 3, 4);
    ctx.fillStyle = "#76b98b"; ctx.fillRect(186, 69, 4, 6);
    for (let bx = 0; bx < W; bx += 12) {
      if (bx >= 154 && bx <= 204) continue;
      ctx.fillStyle = "#17181a"; ctx.fillRect(bx, 74, 12, 12);
      ctx.fillStyle = "#d85f2e"; ctx.fillRect(bx + 1, 75, 10, 10);
      ctx.fillStyle = "#f2946d"; ctx.fillRect(bx + 1, 75, 10, 1);
      ctx.fillStyle = "#17181a"; ctx.fillRect(bx + 1, 80, 10, 1);
      ctx.fillRect(bx + 6, 75, 1, 5);
      ctx.fillRect(bx + 3, 81, 1, 4);
    }
    [42, 232, 338].forEach((ox) => {
      ctx.fillStyle = "#17181a"; ctx.fillRect(ox, 66, 8, 9);
      ctx.fillStyle = "#e86430"; ctx.fillRect(ox + 1, 67, 6, 7);
      ctx.fillStyle = "#f1b84d"; ctx.fillRect(ox + 2, 67, 2, 5);
    });

    // Foreground warm-ivory rising bubbles (fixed pool of 20: recycles cleanly from sub / pipe / chimney!)
    for (let i = 0; i < bubbles.length; i++) {
      const b = bubbles[i];
      b.y -= b.spd * dt;
      if (b.y < 3) {
        if (i < 8 && subX > 6 && subX < W - 4) {
          b.x = subX - 3;
          b.y = subY + 14;
        } else if (i < 13) {
          b.x = 391 + (i % 5);
          b.y = 52;
        } else if (i < 16) {
          b.x = 112;
          b.y = 31;
        } else {
          b.x = Math.random() * W;
          b.y = 72;
        }
      }
      const bx = Math.round(b.x + Math.sin(t * 4 + b.wob) * 2);
      const by = Math.round(b.y);
      ctx.fillStyle = "#c9e2f0";
      ctx.fillRect(bx, by, b.r, b.r);
      ctx.fillStyle = "#fbfaf2";
      ctx.fillRect(bx, by, 1, 1);
    }
  }

  function tick(now) {
    if (!document.hidden) {
      const dt = Math.min(0.05, (now - lastMs) / 1000);
      lastMs = now;
      const t = now / 1000;
      renderBgAmbient(t, dt);
      renderBanner(t, dt);
    } else {
      lastMs = now;
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);

  return { applyBgTheme };
}
