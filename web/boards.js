// Simple top-down drawings of each board, built from basic parts. Coordinates
// are millimetres at roughly each board's real size, so boards keep their true
// proportions. Illustrations only: no logos or markings from the makers.
const C = {
  metal: "#cfd4db", metalEdge: "#9aa2ad", metalDark: "#b3bac4",
  plastic: "#25282d", plasticEdge: "#3a3f46", gold: "#d9a93a", white: "#f3f4f6",
  arduino: "#0e7c86", arduinoEdge: "#0a6169", pi: "#1f7a43", piEdge: "#185f34",
  pico: "#1f8044", esp: "#22252a", espEdge: "#3b4047", blueUsb: "#2f6fd6",
};

const r = (x, y, w, h, fill, rx = 0.3, stroke = "none", sw = 0.25) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`;
const circle = (x, y, rad, fill, stroke = "none", sw = 0.3) =>
  `<circle cx="${x}" cy="${y}" r="${rad}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`;

// a row of header pins: plastic strip with gold pins (rows = 1 or 2)
function header(x, y, n, { rows = 1, vertical = false, pitch = 2.54 } = {}) {
  const len = n * pitch, wid = rows * pitch;
  let s = vertical ? r(x, y, wid, len, C.plastic, 0.3, C.plasticEdge) : r(x, y, len, wid, C.plastic, 0.3, C.plasticEdge);
  for (let i = 0; i < n; i++) for (let j = 0; j < rows; j++) {
    const px = vertical ? x + j * pitch + pitch / 2 : x + i * pitch + pitch / 2;
    const py = vertical ? y + i * pitch + pitch / 2 : y + j * pitch + pitch / 2;
    s += r(px - 0.35, py - 0.35, 0.7, 0.7, C.gold, 0.1);
  }
  return s;
}

// a row of plated through-holes (unpopulated header) or castellated edge pads
function holes(x, y, n, { rows = 1, vertical = false, pitch = 2.54, rad = 0.75 } = {}) {
  let s = "";
  for (let i = 0; i < n; i++) for (let j = 0; j < rows; j++) {
    const px = vertical ? x + j * pitch : x + i * pitch, py = vertical ? y + i * pitch : y + j * pitch;
    s += circle(px, py, rad, C.gold) + circle(px, py, rad * 0.5, "#0d1a12");
  }
  return s;
}

// square chip with legs on all four sides (QFP), optionally turned 45 degrees
function qfp(cx, cy, size, { rot = 0, legs = 8, body = C.plastic } = {}) {
  let s = `<g transform="rotate(${rot} ${cx} ${cy})">`;
  const h = size / 2, step = size / (legs + 1);
  for (let i = 1; i <= legs; i++) {
    const o = -h + i * step;
    s += r(cx + o - 0.15, cy - h - 0.8, 0.3, 0.8, C.metal, 0) + r(cx + o - 0.15, cy + h, 0.3, 0.8, C.metal, 0);
    s += r(cx - h - 0.8, cy + o - 0.15, 0.8, 0.3, C.metal, 0) + r(cx + h, cy + o - 0.15, 0.8, 0.3, C.metal, 0);
  }
  s += r(cx - h, cy - h, size, size, body, 0.4) + circle(cx - h + 1.2, cy - h + 1.2, 0.4, "#4a4f57");
  return s + "</g>";
}

// leadless square chip (QFN) or a chip under a metal lid
const qfn = (cx, cy, size, fill = C.plastic, stroke = C.plasticEdge) =>
  r(cx - size / 2, cy - size / 2, size, size, fill, 0.5, stroke, 0.3);

// through-hole DIP chip lying horizontally
function dip(x, y, pins) {
  const n = pins / 2, len = n * 2.54;
  let s = "";
  for (let i = 0; i < n; i++) s += r(x + 0.9 + i * 2.54, y - 0.9, 0.8, 1, C.metal, 0) + r(x + 0.9 + i * 2.54, y + 7.5, 0.8, 1, C.metal, 0);
  return s + r(x, y, len, 7.6, C.plastic, 0.6, C.plasticEdge) + `<path d="M${x} ${y + 2.8} a1 1 0 0 1 0 2" fill="#4a4f57"/>`;
}

const metalBox = (x, y, w, h, rx = 0.5) => r(x, y, w, h, C.metal, rx, C.metalEdge, 0.35);
const usbOpening = (x, y, w, h) => r(x, y, w, h, "#7d8591", 0.3);
const button = (x, y, s = 3.4) => r(x, y, s, s, C.metal, 0.4, C.metalEdge) + circle(x + s / 2, y + s / 2, s * 0.3, C.plastic);
const led = (x, y, color) => r(x, y, 1.6, 0.9, color, 0.2);
const mountHole = (x, y, rad = 1.6) => circle(x, y, rad + 0.8, C.gold) + circle(x, y, rad, "#ffffff");
const crystal = (x, y, w = 4.8, h = 2) => r(x, y, w, h, C.metal, h / 2, C.metalEdge);
const fpc = (x, y, w, h) => r(x, y, w, h, "#ece6d8", 0.3, "#b9b2a2") + r(x + 0.5, y + h * 0.35, w - 1, h * 0.3, "#3a3f46", 0.2);

// shielded radio module with a printed antenna at one end
function radioModule(x, y, w, h, antenna) {
  let s = r(x, y, w, h, C.esp, 0.6, C.espEdge, 0.3);
  const ax = x + w - antenna;
  s += metalBox(x + 0.8, y + 0.8, w - antenna - 1.6, h - 1.6, 0.6);
  let d = `M${ax + 1} ${y + 2}`;
  for (let i = 0; i < 5; i++) d += ` h${antenna - 2.4} v${(h - 4) / 10} h${-(antenna - 2.4)} v${(h - 4) / 10}`;
  return s + `<path d="${d}" fill="none" stroke="${C.gold}" stroke-width="0.45"/>`;
}

const BOARDS = {
  uno: { w: 68.6, h: 53.3, pcb: C.arduino, edge: C.arduinoEdge, draw: () =>
    mountHole(14, 2.5, 1.5) + mountHole(15.2, 50.8, 1.5) + mountHole(66, 7.6, 1.5) + mountHole(66, 35.5, 1.5) +
    header(17.5, 0.6, 10) + header(44.5, 0.6, 8) + header(27, 50.2, 8) + header(49.7, 50.2, 6) +
    metalBox(-6.2, 9.5, 16, 12) + usbOpening(-6.2, 12, 2, 7) +
    r(-1.8, 38.5, 13.5, 9, C.plastic, 0.6, C.plasticEdge) + circle(1.5, 43, 2.2, "#4a4f57") +
    dip(28, 36, 28) + qfn(18, 18, 5) + crystal(22, 28) + button(3, 2) +
    header(62.5, 24.5, 2, { rows: 3, vertical: true }) + header(19.5, 6, 3, { rows: 2 }) +
    led(30, 10, "#f2c037") + led(30, 13, "#f2c037") + led(30, 16, "#46c46a") + r(38, 20, 5, 3, "#2b2e33", 0.3) },
  nano: { w: 45, h: 18, pcb: C.arduino, edge: C.arduinoEdge, draw: () =>
    holes(4.6, 1.6, 15) + holes(4.6, 16.4, 15) +
    metalBox(-1.6, 5, 7.6, 8) + usbOpening(-1.6, 7, 1.4, 4) +
    qfp(26, 9, 6.4, { rot: 45, legs: 7 }) + button(13.5, 7.3) + crystal(18.6, 2.7, 4, 1.6) +
    holes(40.4, 6.5, 2, { rows: 3, vertical: true, rad: 0.6 }) +
    led(9, 3.5, "#46c46a") + led(9, 13.6, "#f2c037") + qfn(35, 9, 3.4) },
  mega: { w: 101.6, h: 53.3, pcb: C.arduino, edge: C.arduinoEdge, draw: () =>
    mountHole(14, 2.5, 1.5) + mountHole(15.2, 50.8, 1.5) + mountHole(66, 7.6, 1.5) + mountHole(66, 35.5, 1.5) + mountHole(90.2, 50.8, 1.5) + mountHole(96.5, 2.5, 1.5) +
    header(17.5, 0.6, 10) + header(44.5, 0.6, 8) + header(66.5, 0.6, 8) +
    header(27, 50.2, 8) + header(49.7, 50.2, 8) + header(72, 50.2, 8) +
    header(94, 6, 18, { rows: 2, vertical: true }) +
    metalBox(-6.2, 9.5, 16, 12) + usbOpening(-6.2, 12, 2, 7) +
    r(-1.8, 38.5, 13.5, 9, C.plastic, 0.6, C.plasticEdge) + circle(1.5, 43, 2.2, "#4a4f57") +
    qfp(52, 29, 14, { rot: 45, legs: 12 }) + qfn(18, 18, 5) + crystal(30, 40) + button(3, 2) +
    header(82, 27, 2, { rows: 3, vertical: true }) + led(30, 10, "#f2c037") + led(30, 13, "#f2c037") + led(30, 16, "#46c46a") },
  esp32: { w: 55, h: 28, pcb: C.esp, edge: C.espEdge, draw: () =>
    header(4.2, 0.4, 19) + header(4.2, 25.1, 19) + radioModule(27, 4.6, 27.5, 18.8, 6.5) +
    metalBox(-1.5, 10, 6, 8) + usbOpening(-1.5, 12, 1.3, 4) + button(7, 4.5, 3) + button(7, 20.5, 3) +
    qfn(15, 14, 4.4) + led(20, 8, "#e5484d") + r(10.5, 11.5, 2.4, 5, "#2b2e33", 0.3) },
  esp32s3: { w: 63, h: 25.5, pcb: C.esp, edge: C.espEdge, draw: () =>
    header(5, 0.3, 22) + header(5, 22.7, 22) + radioModule(34, 3.5, 28.5, 18.5, 6.5) +
    metalBox(-1.4, 3.6, 7.4, 8.4, 1.2) + usbOpening(-1.4, 5.6, 1.2, 4.4) +
    metalBox(-1.4, 13.5, 7.4, 8.4, 1.2) + usbOpening(-1.4, 15.5, 1.2, 4.4) +
    button(9, 3.6, 3) + button(9, 18.7, 3) + qfn(19, 12.7, 4.4) + led(25, 9, "#f2f2f2") + qfn(27, 16, 2.6) },
  esp32c3: { w: 46, h: 25.5, pcb: C.esp, edge: C.espEdge, draw: () =>
    header(4.5, 0.3, 15) + header(4.5, 22.7, 15) + radioModule(26, 5.5, 18.6, 14.5, 4.8) +
    metalBox(-1.5, 8.8, 6, 8) + usbOpening(-1.5, 10.8, 1.3, 4) + button(7, 4.5, 3) + button(7, 18, 3) +
    qfn(15, 12.75, 4) + led(20.5, 8, "#f2f2f2") },
  pico: { w: 51, h: 21, pcb: C.pico, edge: "#18663a", draw: () =>
    holes(1.6 + 1.27, 0.9, 20, { rad: 0.85 }) + holes(1.6 + 1.27, 20.1, 20, { rad: 0.85 }) +
    mountHole(2, 4.8, 1.05) + mountHole(2, 16.2, 1.05) + mountHole(49, 4.8, 1.05) + mountHole(49, 16.2, 1.05) +
    metalBox(-1.3, 6.5, 6.3, 8) + usbOpening(-1.3, 8.5, 1.2, 4) +
    qfn(27, 10.5, 7) + qfn(17, 10.5, 4.4) + button(9.5, 12.2, 3.2) + crystal(35, 6, 3.2, 1.6) +
    led(7, 4.2, "#46c46a") + holes(46.5, 8, 3, { vertical: true, rad: 0.6 }) },
  pizero: { w: 65, h: 30, pcb: C.pi, edge: C.piEdge, draw: () =>
    mountHole(3.5, 3.5, 1.35) + mountHole(61.5, 3.5, 1.35) + mountHole(3.5, 26.5, 1.35) + mountHole(61.5, 26.5, 1.35) +
    holes(8.3, 2.1, 20, { rows: 2 }) +
    qfn(27, 15, 12, "#3a3f46", "#4a5059") + metalBox(8, 25.6, 11.2, 4.4) + usbOpening(8.6, 28.4, 10, 1.2) +
    metalBox(38, 25.8, 7.6, 4.2) + metalBox(50.4, 25.8, 7.6, 4.2) +
    fpc(60.5, 9, 4.5, 12) + r(-0.5, 10.5, 5, 9.5, C.metal, 0.4, C.metalEdge) + led(56, 21.5, "#46c46a") },
  pi3: { w: 85, h: 56, pcb: C.pi, edge: C.piEdge, draw: () =>
    mountHole(3.5, 3.5, 1.35) + mountHole(61.5, 3.5, 1.35) + mountHole(3.5, 52.5, 1.35) + mountHole(61.5, 52.5, 1.35) +
    header(7.1, 1, 20, { rows: 2 }) +
    metalBox(16, 21, 14, 14, 1) + metalBox(4, 32, 10, 11, 0.6) +
    metalBox(69, 2, 17.5, 13.5) + usbOpening(83.5, 3.5, 3, 10.5) + metalBox(69, 20.5, 17.5, 13.5) + usbOpening(83.5, 22, 3, 10.5) +
    metalBox(66, 38, 21, 16) + r(83, 42, 4, 8, "#7d8591", 0.4) + qfn(57, 33, 7) +
    metalBox(25, 50, 15, 6.5) + usbOpening(26, 55, 13, 1.5) + metalBox(6.5, 52, 8, 4.5) +
    r(50, 49, 7, 7.5, C.plastic, 0.6, C.plasticEdge) + circle(53.5, 55, 1.6, "#4a4f57") +
    fpc(43.5, 46, 3, 9) + fpc(1.2, 14, 3, 13) + led(1.5, 44, "#e5484d") + led(1.5, 47, "#46c46a") },
  pi4: { w: 85, h: 56, pcb: C.pi, edge: C.piEdge, draw: () =>
    mountHole(3.5, 3.5, 1.35) + mountHole(61.5, 3.5, 1.35) + mountHole(3.5, 52.5, 1.35) + mountHole(61.5, 52.5, 1.35) +
    header(7.1, 1, 20, { rows: 2 }) +
    metalBox(22, 18, 15, 15, 1) + qfn(44, 25.5, 11, C.plastic) + metalBox(6, 24, 10, 11, 0.6) +
    metalBox(66, 2, 21, 16) + r(83, 6, 4, 8, "#7d8591", 0.4) +
    metalBox(69, 21.5, 17.5, 14) + usbOpening(83.5, 23, 3, 11) + metalBox(69, 39.5, 17.5, 14) + r(83.5, 41, 3, 11, C.blueUsb, 0.3) +
    metalBox(6, 50.5, 9, 6, 1.4) + metalBox(23, 51, 7, 5.5) + metalBox(36.5, 51, 7, 5.5) +
    r(50, 49, 7, 7.5, C.plastic, 0.6, C.plasticEdge) + circle(53.5, 55, 1.6, "#4a4f57") + fpc(45, 44, 3, 8) + fpc(1.2, 14, 3, 13) },
  pi5: { w: 85, h: 56, pcb: C.pi, edge: C.piEdge, draw: () =>
    mountHole(3.5, 3.5, 1.35) + mountHole(61.5, 3.5, 1.35) + mountHole(3.5, 52.5, 1.35) + mountHole(61.5, 52.5, 1.35) +
    header(7.1, 1, 20, { rows: 2 }) +
    metalBox(20, 17, 17, 17, 1) + qfn(44, 24, 11, C.plastic) + qfn(57, 33, 8, C.plastic) + metalBox(6, 28, 8, 10, 0.6) +
    metalBox(69, 2, 17.5, 14) + r(83.5, 3.5, 3, 11, C.blueUsb, 0.3) + metalBox(69, 20, 17.5, 14) + usbOpening(83.5, 21.5, 3, 11) +
    metalBox(66, 38, 21, 16) + r(83, 42, 4, 8, "#7d8591", 0.4) +
    metalBox(6, 50.5, 9, 6, 1.4) + metalBox(22, 51, 7, 5.5) + metalBox(35, 51, 7, 5.5) +
    fpc(46, 49, 6, 4) + fpc(55, 49, 6, 4) + fpc(-0.5, 18, 3.5, 12) + button(1, 42, 3) + header(58, 6, 4, { pitch: 1.25 }) },
};

// The drawing for one board as an SVG string, fitted to the card's picture area.
function boardSVG(art, label) {
  const b = BOARDS[art];
  if (!b) return "";
  const pad = 8;
  const vb = `${-pad} ${-pad} ${b.w + 2 * pad} ${b.h + 2 * pad}`;
  return `<svg viewBox="${vb}" role="img" aria-label="Illustration of the ${label}" preserveAspectRatio="xMidYMid meet">
    <rect x="1" y="1.6" width="${b.w}" height="${b.h}" rx="1.6" fill="#0b1220" opacity=".14"/>
    <rect x="0" y="0" width="${b.w}" height="${b.h}" rx="1.6" fill="${b.pcb}" stroke="${b.edge}" stroke-width="0.5"/>
    ${b.draw()}
  </svg>`;
}
