// Minimal QR encoder: byte mode, error correction L, versions 1-5 (up to 106 bytes).
const QR_DATA = [0, 19, 34, 55, 80, 108];
const QR_EC = [0, 7, 10, 15, 20, 26];
const QR_ALIGN = [0, 0, 18, 22, 26, 30];
const QR_MASKS = [
  (r, c) => (r + c) % 2 === 0,
  (r) => r % 2 === 0,
  (r, c) => c % 3 === 0,
  (r, c) => (r + c) % 3 === 0,
  (r, c) => (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0,
  (r, c) => ((r * c) % 2) + ((r * c) % 3) === 0,
  (r, c) => (((r * c) % 2) + ((r * c) % 3)) % 2 === 0,
  (r, c) => ((((r + c) % 2) + ((r * c) % 3)) % 2) === 0,
];

function reedSolomon(data, count) {
  const exp = [], log = [];
  for (let i = 0, x = 1; i < 255; i++, x = x << 1 > 255 ? (x << 1) ^ 0x11d : x << 1) { exp[i] = x; log[x] = i; }
  const mul = (a, b) => (a && b ? exp[(log[a] + log[b]) % 255] : 0);
  let generator = [1];
  for (let i = 0; i < count; i++) {
    const next = new Array(generator.length + 1).fill(0);
    generator.forEach((coef, j) => { next[j] ^= coef; next[j + 1] ^= mul(coef, exp[i]); });
    generator = next;
  }
  const remainder = new Array(count).fill(0);
  for (const byte of data) {
    const factor = byte ^ remainder.shift();
    remainder.push(0);
    generator.slice(1).forEach((coef, j) => { remainder[j] ^= mul(coef, factor); });
  }
  return remainder;
}

function qrPenalty(m) {
  const n = m.length;
  let score = 0, dark = 0;
  for (let pass = 0; pass < 2; pass++) {
    const at = (i, j) => (pass ? m[j][i] : m[i][j]);
    for (let i = 0; i < n; i++) {
      let run = 1;
      for (let j = 1; j <= n; j++) {
        if (j < n && at(i, j) === at(i, j - 1)) run++;
        else { if (run >= 5) score += run - 2; run = 1; }
      }
      for (let j = 0; j + 11 <= n; j++) {
        const bits = Array.from({ length: 11 }, (_, k) => at(i, j + k) ? 1 : 0).join("");
        if (bits === "10111010000" || bits === "00001011101") score += 40;
      }
    }
  }
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      if (m[r][c]) dark++;
      if (r + 1 < n && c + 1 < n && m[r][c] === m[r + 1][c] && m[r][c] === m[r][c + 1] && m[r][c] === m[r + 1][c + 1]) score += 3;
    }
  }
  return score + Math.floor(Math.abs((dark * 100) / (n * n) - 50) / 5) * 10;
}

// Returns a square array of booleans (true = dark), or null if the text is too long.
function qrMatrix(text, forcedMask) {
  const bytes = [...new TextEncoder().encode(text)];
  const version = [1, 2, 3, 4, 5].find(v => bytes.length <= QR_DATA[v] - 2);
  if (!version) return null;
  const bits = [];
  const push = (value, length) => { for (let i = length - 1; i >= 0; i--) bits.push((value >> i) & 1); };
  push(4, 4);
  push(bytes.length, 8);
  bytes.forEach(b => push(b, 8));
  push(0, Math.min(4, QR_DATA[version] * 8 - bits.length));
  while (bits.length % 8) bits.push(0);
  const data = [];
  for (let i = 0; i < bits.length; i += 8) data.push(parseInt(bits.slice(i, i + 8).join(""), 2));
  for (let pad = 0xec; data.length < QR_DATA[version]; pad ^= 0xec ^ 0x11) data.push(pad);
  const codewords = [...data, ...reedSolomon(data, QR_EC[version])];

  const n = 17 + 4 * version;
  const grid = Array.from({ length: n }, () => new Array(n).fill(false));
  const reserved = Array.from({ length: n }, () => new Array(n).fill(false));
  const set = (r, c, dark) => { grid[r][c] = dark; reserved[r][c] = true; };
  const finder = (r0, c0) => {
    for (let r = -1; r <= 7; r++) for (let c = -1; c <= 7; c++) {
      const rr = r0 + r, cc = c0 + c;
      if (rr < 0 || cc < 0 || rr >= n || cc >= n) continue;
      const ring = Math.max(Math.abs(r - 3), Math.abs(c - 3));
      set(rr, cc, ring !== 4 && ring !== 2 && r >= 0 && c >= 0 && r <= 6 && c <= 6);
    }
  };
  finder(0, 0); finder(0, n - 7); finder(n - 7, 0);
  for (let i = 8; i < n - 8; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
  if (version > 1) {
    const a = QR_ALIGN[version];
    for (let r = -2; r <= 2; r++) for (let c = -2; c <= 2; c++) set(a + r, a + c, Math.max(Math.abs(r), Math.abs(c)) !== 1);
  }
  for (let i = 0; i < 9; i++) { reserved[8][i] = reserved[i][8] = true; }
  for (let i = 0; i < 8; i++) { reserved[8][n - 1 - i] = reserved[n - 1 - i][8] = true; }
  set(n - 8, 8, true);

  const stream = [];
  codewords.forEach(word => { for (let i = 7; i >= 0; i--) stream.push((word >> i) & 1); });
  let index = 0;
  const free = [];
  for (let col = n - 1, up = true; col > 0; col -= 2, up = !up) {
    if (col === 6) col--;
    for (let k = 0; k < n; k++) {
      const r = up ? n - 1 - k : k;
      for (const c of [col, col - 1]) if (!reserved[r][c]) free.push([r, c]);
    }
  }
  const draw = mask => {
    const m = grid.map(row => row.slice());
    free.forEach(([r, c], i) => { m[r][c] = (stream[i] === 1) !== QR_MASKS[mask](r, c); });
    let format = (1 << 3 | mask) << 10;
    for (let i = 14; i >= 10; i--) if ((format >> i) & 1) format ^= 0x537 << (i - 10);
    format = (((1 << 3 | mask) << 10) | format) ^ 0x5412;
    for (let i = 0; i < 15; i++) {
      const dark = ((format >> i) & 1) === 1;
      m[i < 6 ? i : i < 8 ? i + 1 : n - 15 + i][8] = dark;
      m[8][i < 8 ? n - 1 - i : i === 8 ? 7 : 14 - i] = dark;
    }
    return m;
  };
  if (forcedMask !== undefined) return draw(forcedMask);
  let best = null, bestScore = Infinity;
  for (let mask = 0; mask < 8; mask++) {
    const m = draw(mask), score = qrPenalty(m);
    if (score < bestScore) { best = m; bestScore = score; }
  }
  return best;
}

// Dark-on-white SVG with a four-module quiet zone, or "" when the text is too long.
function qrSvg(text) {
  const m = qrMatrix(text);
  if (!m) return "";
  const size = m.length + 8;
  let path = "";
  m.forEach((row, r) => row.forEach((dark, c) => { if (dark) path += `M${c + 4} ${r + 4}h1v1h-1z`; }));
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}" shape-rendering="crispEdges" role="img" aria-label="QR code for the release link"><rect width="${size}" height="${size}" fill="#fff"/><path d="${path}" fill="#111"/></svg>`;
}

if (typeof module !== "undefined") module.exports = { qrMatrix, qrSvg };
