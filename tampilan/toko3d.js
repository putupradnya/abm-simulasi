"use strict";
// Tampilan toko 3D dengan WebGL2 bawaan browser, tanpa pustaka luar.
// Sumbu: x ke kanan, y ke atas, z ke depan toko. 1 satuan = 1 meter, 1 satuan denah = S meter.
const S = 0.016, TEMBOK = 2.7;

// ---------- matriks 4x4, urutan kolom ----------
const M4 = {
  kali(a, b) {
    const o = new Array(16);
    for (let k = 0; k < 4; k++) for (let b1 = 0; b1 < 4; b1++)
      o[k * 4 + b1] = a[b1] * b[k * 4] + a[4 + b1] * b[k * 4 + 1] + a[8 + b1] * b[k * 4 + 2] + a[12 + b1] * b[k * 4 + 3];
    return o;
  },
  geser: (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1],
  skala: (x, y, z) => [x, 0, 0, 0, 0, y, 0, 0, 0, 0, z, 0, 0, 0, 0, 1],
  letak: (x, y, z, sx, sy, sz) => [sx, 0, 0, 0, 0, sy, 0, 0, 0, 0, sz, 0, x, y, z, 1],
  putarX(a) { const c = Math.cos(a), s = Math.sin(a); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]; },
  putarY(a) { const c = Math.cos(a), s = Math.sin(a); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]; },
  putarZ(a) { const c = Math.cos(a), s = Math.sin(a); return [c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; },
  rangkai: (...m) => m.reduce(M4.kali),
  perspektif(fov, aspek, n, f) {
    const g = 1 / Math.tan(fov / 2);
    return [g / aspek, 0, 0, 0, 0, g, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0];
  },
  orto(l, r, b, t, n, f) {
    return [2 / (r - l), 0, 0, 0, 0, 2 / (t - b), 0, 0, 0, 0, 2 / (n - f), 0,
      (l + r) / (l - r), (b + t) / (b - t), (n + f) / (n - f), 1];
  },
  lihat(mata, ke) {
    const nrm = v => { const p = Math.hypot(...v); return v.map(x => x / p); };
    const silang = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const z = nrm(mata.map((v, i) => v - ke[i])), x = nrm(silang([0, 1, 0], z)), y = silang(z, x);
    return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, mata), -dot(y, mata), -dot(z, mata), 1];
  },
};
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
// Angka tetap 0..1 dari dua bilangan, supaya rupa orang dan barang tidak berubah antarbingkai.
const acak = (a, b = 0) => { const x = Math.sin(a * 127.1 + b * 311.7 + 74.7) * 43758.5453; return x - Math.floor(x); };

// ---------- bentuk dasar ----------
function bubut(profil, sisi = 18) {
  const p = [], n = [], uv = [], ix = [], atas = profil[0][1], bawah = profil[profil.length - 1][1];
  profil.forEach(([r, y], i) => {
    const a = profil[Math.max(i - 1, 0)], b = profil[Math.min(i + 1, profil.length - 1)];
    const dr = b[0] - a[0], dy = b[1] - a[1], g = Math.hypot(dr, dy) || 1;
    for (let j = 0; j <= sisi; j++) {
      const u = j / sisi, t = (u - 0.5) * 2 * Math.PI, sn = Math.sin(t), cs = Math.cos(t);
      p.push(sn * r, y, cs * r);
      n.push(sn * -dy / g, dr / g, cs * -dy / g);
      uv.push(u, (atas - y) / (atas - bawah));
    }
  });
  const w = sisi + 1;
  for (let i = 0; i < profil.length - 1; i++) for (let j = 0; j < sisi; j++) {
    const a = i * w + j;
    ix.push(a, a + w, a + 1, a + 1, a + w, a + w + 1);
  }
  return { p, n, uv, ix };
}
function balok() {
  const p = [], n = [], uv = [], ix = [];
  for (const [nx, ny, nz] of [[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]) {
    const kanan = ny ? [1, 0, 0] : [nz, 0, -nx], atas = ny ? [0, 0, -ny] : [0, 1, 0], awal = p.length / 3;
    for (const [u, v] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
      for (let i = 0; i < 3; i++) p.push([nx, ny, nz][i] * 0.5 + kanan[i] * (u - 0.5) + atas[i] * (0.5 - v));
      n.push(nx, ny, nz);
      uv.push(u, v);
    }
    ix.push(awal, awal + 3, awal + 2, awal, awal + 2, awal + 1);
  }
  return { p, n, uv, ix };
}
const bidang = () => ({ p: [-.5, .5, 0, .5, .5, 0, .5, -.5, 0, -.5, -.5, 0], n: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1],
  uv: [0, 0, 1, 0, 1, 1, 0, 1], ix: [0, 3, 2, 0, 2, 1] });
const busur = (dari, sampai, r, y, n = 10) => Array.from({ length: n + 1 }, (_, i) => {
  const a = dari + (sampai - dari) * i / n;
  return [Math.max(Math.sin(a) * r, 0), y + Math.cos(a) * r];
});
const BENTUK = {
  balok: balok(),
  bidang: bidang(),
  bola: bubut(busur(0, Math.PI, 0.5, 0)),
  tabung: bubut([[0, .5], [.47, .5], [.5, .47], [.5, -.47], [.47, -.5], [0, -.5]]),
  botol: bubut([[0, .5], [.2, .5], [.2, .36], [.23, .32], [.46, .16], [.5, .08], [.5, -.46], [.45, -.5], [0, -.5]], 14),
  // Lengan dan kaki: ujung atas di titik nol, memanjang ke bawah satu satuan.
  ruas: bubut([[0, .06], [.3, .04], [.46, 0], [.5, -.1], [.45, -.55], [.37, -.95], [.25, -1.03], [0, -1.05]], 12),
  badan: bubut([[0, 1.04], [.17, 1.03], [.2, .97], [.36, .93], [.48, .86], [.5, .74], [.46, .5], [.43, .3], [.46, .08], [.45, 0], [0, 0]]),
  rok: bubut([[.34, 1], [.4, .85], [.46, .4], [.5, 0], [0, 0]]),
  rambut: bubut(busur(0, 1.75, 0.5, 0)),
  hijab: bubut([[0, .5], [.26, .44], [.43, .28], [.5, .05], [.48, -.2], [.46, -.42], [.62, -.62], [.86, -.82], [.95, -1.05], [.9, -1.1]]),
};

// ---------- tekstur, digambar sendiri ----------
const JENIS = ["MIE", "AIR", "KOPI", "SABUN", "SUSU", "BISKUIT", "TEH", "KERIPIK", "SAMPO", "BERAS", "ROTI", "DETERJEN"];
const WARNA_BARANG = [["#f2b01e", "#c9281f"], ["#4aa8dc", "#ffffff"], ["#6b3a1f", "#f0d9a8"], ["#39a86b", "#ffffff"],
  ["#f5f7fa", "#2c63b8"], ["#e8772e", "#fff2c9"], ["#2f7d3a", "#ffe27a"], ["#d8342b", "#ffd84a"],
  ["#7a4fb5", "#f3e9ff"], ["#e9e2cf", "#b0372c"], ["#f3cf8e", "#7a3f16"], ["#2359c4", "#ffd23e"]];
const LAPIS = { polos: 0, lantai: 1, tembok: 2, kardus: 3, kayu: 4, layar: 5, etalase: 6, punggung: 7, label: 8, kain: 9,
  wajah: 10, bayang: 11, gudang: 12, kasirBuka: 13, kasirTutup: 14, baju: 15, barang: 16 };
const JUMLAH_LAPIS = LAPIS.barang + 24;

function lukis(c, l) {
  const N = 256, isi = (w, x = 0, y = 0, a = N, b = N) => { c.fillStyle = w; c.fillRect(x, y, a, b); };
  const tulis = (s, x, y, px, w, lebar = 230) => {
    c.font = `800 ${px}px system-ui, sans-serif`; c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = w;
    c.fillText(s, x, y, lebar);
  };
  const bintik = (n, a) => { for (let i = 0; i < n; i++) isi(`rgba(${acak(i) > .5 ? "255,255,255" : "0,0,0"},${a})`, acak(i, 1) * N, acak(i, 2) * N, 2, 2); };
  c.clearRect(0, 0, N, N);
  isi("#ffffff");
  if (l === LAPIS.lantai) {
    isi("#e4e2dc"); bintik(2600, .035);
    isi("#c3c0b8", 0, 0, N, 2); isi("#c3c0b8", 0, 0, 2, N); isi("#c3c0b8", 0, 127, N, 2); isi("#c3c0b8", 127, 0, 2, N);
    isi("rgba(0,0,0,.018)", 2, 2, 125, 125); isi("rgba(0,0,0,.018)", 129, 129, 127, 127);
  } else if (l === LAPIS.tembok) {
    isi("#f1efe9"); isi("#2b6ca8", 0, 34, N, 20); isi("#e6a52c", 0, 56, N, 6); isi("#8d8a82", 0, 244, N, 12);
  } else if (l === LAPIS.kardus) {
    isi("#c59a63"); bintik(900, .05); isi("#dcc08f", 0, 112, N, 30); isi("rgba(80,50,20,.35)", 0, 0, N, 3); isi("rgba(80,50,20,.35)", 0, 253, N, 3);
    isi("#f4eee2", 150, 170, 80, 50); for (let i = 0; i < 12; i++) isi("#3a2c1c", 158 + i * 5.4, 178, 1 + acak(i) * 3, 26);
  } else if (l === LAPIS.kayu) {
    isi("#b88a5c"); for (let i = 0; i < 70; i++) isi(`rgba(70,40,15,${.04 + acak(i) * .08})`, 0, acak(i, 3) * N, N, 1 + acak(i, 4) * 3);
  } else if (l === LAPIS.layar) {
    isi("#10324d"); isi("#1f7fbf", 12, 12, 232, 40); for (let i = 0; i < 6; i++) isi("#bfe3ff", 20, 72 + i * 22, 90 + acak(i) * 70, 9);
    isi("#46c37b", 176, 190, 62, 44);
  } else if (l === LAPIS.etalase) {
    const g = c.createLinearGradient(0, 0, 0, N); g.addColorStop(0, "#9cc8e4"); g.addColorStop(.6, "#d4e8f2"); g.addColorStop(1, "#8d979c");
    c.fillStyle = g; c.fillRect(0, 0, N, N); isi("#55606a", 0, 0, N, 26); isi("#55606a", 0, 244, N, 12); isi("#55606a", 0, 0, 7, N); isi("#55606a", 249, 0, 7, N);
  } else if (l === LAPIS.punggung) {
    isi("#d7d9db"); for (let y = 8; y < N; y += 16) for (let x = 8; x < N; x += 16) isi("#a9adb1", x, y, 4, 5);
  } else if (l === LAPIS.label) {
    isi("#f7f7f4"); isi("#d7352b", 34, 40, 188, 176); isi("#ffffff", 44, 74, 168, 130); tulis("Rp", 128, 138, 88, "#22252a", 150);
  } else if (l === LAPIS.kain || l === LAPIS.baju) {
    for (let i = 0; i < N; i += 4) { isi("rgba(0,0,0,.05)", i, 0, 2, N); isi("rgba(0,0,0,.04)", 0, i, N, 2); }
    if (l === LAPIS.baju) { isi("#ffffff", 125, 20, 6, 170); isi("#f4f4f0", 150, 78, 26, 15); isi("#39434d", 153, 83, 20, 3); }
  } else if (l === LAPIS.wajah) {
    for (const x of [108, 148]) {
      c.fillStyle = "#fbfaf7"; c.beginPath(); c.ellipse(x, 122, 8, 5, 0, 0, 7); c.fill();
      c.fillStyle = "#2a1a12"; c.beginPath(); c.arc(x, 122, 4.4, 0, 7); c.fill();
      isi("#3a261a", x - 10, 108, 20, 4);
    }
    c.fillStyle = "rgba(120,60,40,.35)"; c.beginPath(); c.ellipse(128, 142, 6, 4, 0, 0, 7); c.fill();
    c.strokeStyle = "#9c4d43"; c.lineWidth = 4; c.beginPath(); c.arc(128, 152, 13, .5, 2.64); c.stroke();
  } else if (l === LAPIS.bayang) {
    c.clearRect(0, 0, N, N);
    const g = c.createRadialGradient(128, 128, 0, 128, 128, 126);
    g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(.45, "rgba(255,255,255,.55)"); g.addColorStop(1, "rgba(255,255,255,0)");
    c.fillStyle = g; c.fillRect(0, 0, N, N);
  } else if (l === LAPIS.gudang) {
    isi("#2b6ca8"); c.save(); c.scale(.34, 1); tulis("GUDANG", 376, 134, 170, "#ffffff", 700); c.restore();
  } else if (l === LAPIS.kasirBuka || l === LAPIS.kasirTutup) {
    const buka = l === LAPIS.kasirBuka;
    isi(buka ? "#1f9d57" : "#70767c"); c.save(); c.scale(.4, 1); tulis(buka ? "KASIR" : "TUTUP", 320, 134, 170, "#ffffff", 600); c.restore();
  } else if (l >= LAPIS.barang) {
    const k = (l - LAPIS.barang) % 12, dua = l - LAPIS.barang >= 12;
    let [a, b] = WARNA_BARANG[k];
    if (dua) [a, b] = [b, a];
    isi(a);
    const g = c.createLinearGradient(0, 0, N, 0); g.addColorStop(0, "rgba(0,0,0,.16)"); g.addColorStop(.3, "rgba(255,255,255,.16)"); g.addColorStop(1, "rgba(0,0,0,.14)");
    c.fillStyle = b;
    if (k % 3 === 0) { c.beginPath(); c.ellipse(128, 104, 108, 60, -.1, 0, 7); c.fill(); }
    else if (k % 3 === 1) c.fillRect(0, 60, N, 88);
    else { c.beginPath(); c.moveTo(0, 50); c.lineTo(N, 78); c.lineTo(N, 154); c.lineTo(0, 136); c.fill(); }
    tulis(JENIS[k], 128, 106, 62, a, 196);
    c.fillStyle = b; c.globalAlpha = .85;
    for (let i = 0; i < 5; i++) { c.beginPath(); c.arc(60 + i * 34, 200 + (i % 2) * 14, 17, 0, 7); c.fill(); }
    c.globalAlpha = 1; c.fillStyle = g; c.fillRect(0, 0, N, N);
  }
}

// ---------- program di kartu grafis ----------
const VS = `#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec2 uv;
layout(location=3) in mat4 M; layout(location=7) in vec4 warna; layout(location=8) in vec4 bahan;
uniform mat4 VP, VPcahaya; uniform float cermin;
out vec3 P, Nn; out vec2 U; out vec4 W, bayang; flat out vec4 B;
void main() {
  vec4 q = M * vec4(p, 1.);
  vec3 k = vec3(dot(M[0].xyz, M[0].xyz), dot(M[1].xyz, M[1].xyz), dot(M[2].xyz, M[2].xyz));
  Nn = mat3(M) * (n / max(k, vec3(1e-8)));
  P = q.xyz; U = bahan.w < 0. ? q.xz * -bahan.w : vec2(uv.x * bahan.w, uv.y);
  W = warna; B = bahan; bayang = VPcahaya * q;
  gl_Position = VP * vec4(q.x, q.y * cermin, q.z, 1.);
}`;
const FS = `#version 300 es
precision highp float; precision highp sampler2DArray; precision highp sampler2DShadow;
in vec3 P, Nn; in vec2 U; in vec4 W, bayang; flat in vec4 B;
uniform sampler2DArray gambar; uniform sampler2DShadow peta;
uniform vec3 mata, arah; uniform float lantai;
out vec4 keluar;
float terang(vec3 N) {
  vec3 q = bayang.xyz * .5 + .5;
  if (any(greaterThan(abs(q - .5), vec3(.5)))) return 1.;
  float j = 0., bias = .0012 + .003 * (1. - max(dot(N, arah), 0.));
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++)
    j += texture(peta, vec3(q.xy + vec2(x, y) * 1.3 / 2048., q.z - bias));
  return j / 9.;
}
float lampu(vec2 q) {  // deret lampu neon di langit-langit
  vec2 d = abs(vec2(mod(q.x, 4.) - 2., mod(q.y, 2.5) - 1.25));
  return smoothstep(1.35, 1.1, d.x) * smoothstep(.24, .08, d.y);
}
void main() {
  vec4 g = texture(gambar, vec3(U, B.x));
  vec3 dasar = pow(g.rgb, vec3(2.2)) * pow(W.rgb, vec3(2.2));
  float a = W.a * g.a;
  if (a < .004) discard;
  vec3 N = normalize(Nn), V = normalize(mata - P), H = normalize(V + arah);
  float kasar = clamp(B.y, .08, 1.), nl = max(dot(N, arah), 0.), nv = max(dot(N, V), 1e-3), nh = max(dot(N, H), 0.);
  float b = terang(N);
  float a2 = kasar * kasar; a2 *= a2;
  float D = a2 / (3.1416 * pow(nh * nh * (a2 - 1.) + 1., 2.));
  float F = .04 + .96 * pow(1. - max(dot(V, H), 0.), 5.), Fv = .04 + .96 * pow(1. - nv, 5.) * (1. - kasar * .8);
  vec3 sekitar = mix(vec3(.27, .255, .235), vec3(.46, .48, .52), N.y * .5 + .5);
  sekitar *= mix(.62, 1., smoothstep(0., .9, P.y + lantai * .9));
  vec3 R = reflect(-V, N);
  float neon = 0.;
  if (R.y > .02) neon = lampu(P.xz + R.xz * (3. - P.y) / R.y) * (1. - kasar) * (1. - kasar);
  vec3 w = dasar * (sekitar + vec3(1.02, .96, .87) * nl * b)
         + vec3(1.1) * min(D * F * .25 / max(nv, .15), 3.) * nl * b + Fv * neon * 5. + Fv * sekitar * .45 * (1. - kasar);
  if (B.z > 0.) w = mix(w, dasar * 1.5, B.z);
  w = (w * (2.51 * w + .03)) / (w * (2.43 * w + .59) + .14);
  if (lantai > .5) a *= mix(.9, .62, clamp(Fv * 4., 0., 1.));
  keluar = vec4(pow(clamp(w, 0., 1.), vec3(1. / 2.2)), a);
}`;
const FS_PETA = `#version 300 es
precision mediump float; out vec4 k; void main() { k = vec4(1.); }`;

class Kumpulan {  // benda sebentuk yang digambar sekali panggil
  constructor() { this.data = new Float32Array(24 * 256); this.n = 0; }
  tambah(m, w, lapis, kasar, pijar, ulang, alfa) {
    if ((this.n + 1) * 24 > this.data.length) { const d = new Float32Array(this.data.length * 2); d.set(this.data); this.data = d; }
    const i = this.n++ * 24, d = this.data;
    for (let j = 0; j < 16; j++) d[i + j] = m[j];
    d[i + 16] = w[0]; d[i + 17] = w[1]; d[i + 18] = w[2]; d[i + 19] = alfa;
    d[i + 20] = lapis; d[i + 21] = kasar; d[i + 22] = pijar; d[i + 23] = ulang;
  }
}

const PUTIH = [1, 1, 1];
const KULIT = ["#c98f66", "#b87b52", "#d9a47c", "#a66a45", "#e0b08c"].map(rgb);
const RAMBUT = ["#17120f", "#241a15", "#30231b", "#5c5450"].map(rgb);
const BAJU = ["#b23a48", "#3d6fa8", "#e8e4da", "#4c7a5a", "#d3a447", "#6a5a94", "#39434f", "#cf7f93", "#7fa8b8", "#8a5a3c"].map(rgb);
const CELANA = ["#2b3442", "#3d5577", "#57493d", "#22252a", "#7b7468"].map(rgb);

class Pemandangan {
  constructor(kanvas, teks) {
    this.kanvas = kanvas;
    this.teks = teks;
    const gl = this.gl = kanvas.getContext("webgl2", { antialias: true, stencil: true, alpha: false });
    if (!gl) throw new Error("WebGL2 tidak tersedia");
    this.utama = this.program(VS, FS);
    this.peta = this.program(VS, FS_PETA);
    this.padat = {}; this.bening = {}; this.bentuk = {};
    for (const [nama, b] of Object.entries(BENTUK)) {
      this.bentuk[nama] = this.unggah(b);
      this.padat[nama] = new Kumpulan(); this.bening[nama] = new Kumpulan();
    }
    this.tekstur();
    this.siapkanPeta();
    this.sudut = new WeakMap();
    this.pintu = 0;
  }
  program(vs, fs) {
    const gl = this.gl, p = gl.createProgram();
    for (const [jenis, isi] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(jenis); gl.shaderSource(s, isi); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {};
    for (const n of ["VP", "VPcahaya", "cermin", "gambar", "peta", "mata", "arah", "lantai"]) u[n] = gl.getUniformLocation(p, n);
    return { p, u };
  }
  unggah({ p, n, uv, ix }) {
    const gl = this.gl, vao = gl.createVertexArray(), urut = ix.slice();
    for (let i = 0; i < urut.length; i += 3) {  // semua segitiga menghadap ke luar
      const [a, b, c] = [urut[i] * 3, urut[i + 1] * 3, urut[i + 2] * 3];
      const e = [0, 1, 2].map(j => p[b + j] - p[a + j]), f = [0, 1, 2].map(j => p[c + j] - p[a + j]);
      const s = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]];
      if ([0, 1, 2].reduce((j, k) => j + s[k] * (n[a + k] + n[b + k] + n[c + k]), 0) < 0) [urut[i + 1], urut[i + 2]] = [urut[i + 2], urut[i + 1]];
    }
    gl.bindVertexArray(vao);
    [[p, 3], [n, 3], [uv, 2]].forEach(([isi, u], i) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(isi), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, u, gl.FLOAT, false, 0, 0);
    });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(urut), gl.STATIC_DRAW);
    const salinan = {};
    for (const jenis of ["padat", "bening"]) salinan[jenis] = gl.createBuffer();
    for (let i = 3; i < 9; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribDivisor(i, 1); }
    gl.bindVertexArray(null);
    return { vao, salinan, jumlah: urut.length };
  }
  tekstur() {
    const gl = this.gl, k = document.createElement("canvas");
    k.width = k.height = 256;
    const c = k.getContext("2d", { willReadFrequently: true });
    this.gambarTekstur = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D_ARRAY, this.gambarTekstur);
    gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 9, gl.RGBA8, 256, 256, JUMLAH_LAPIS);
    for (let l = 0; l < JUMLAH_LAPIS; l++) {
      lukis(c, l);
      gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, l, 256, 256, 1, gl.RGBA, gl.UNSIGNED_BYTE, c.getImageData(0, 0, 256, 256).data);
    }
    gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    const x = gl.getExtension("EXT_texture_filter_anisotropic");
    if (x) gl.texParameterf(gl.TEXTURE_2D_ARRAY, x.TEXTURE_MAX_ANISOTROPY_EXT, 8);
  }
  siapkanPeta() {
    const gl = this.gl;
    this.petaTekstur = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.petaTekstur);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, 2048, 2048);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
    for (const f of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, f, gl.LINEAR);
    for (const f of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, f, gl.CLAMP_TO_EDGE);
    this.petaBingkai = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.petaBingkai);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.petaTekstur, 0);
    gl.drawBuffers([gl.NONE]);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  // ---------- menyusun isi toko ----------
  taruh(bentuk, m, warna, { lapis = 0, kasar = .7, pijar = 0, ulang = 1, alfa = 1 } = {}) {
    (alfa < 1 ? this.bening : this.padat)[bentuk].tambah(m, warna, lapis, kasar, pijar, ulang, alfa);
  }
  kotak(x, y, z, sx, sy, sz, warna, opsi) { this.taruh("balok", M4.letak(x, y, z, sx, sy, sz), warna, opsi); }
  noda(x, z, sx, sz, alfa) {
    this.taruh("bidang", M4.kali(M4.geser(x, .012, z), M4.kali(M4.putarX(-Math.PI / 2), M4.skala(sx, sz, 1))), [0, 0, 0], { lapis: LAPIS.bayang, kasar: 1, alfa });
  }

  bangunan(toko) {
    const L = LEBAR * S, D = TINGGI * S, abu = rgb("#59636d");
    const dinding = (x, y, z, putar, lebar, tinggi, opsi) =>
      this.taruh("bidang", M4.rangkai(M4.geser(x, y, z), M4.putarY(putar), M4.skala(lebar, tinggi, 1)), PUTIH, { lapis: LAPIS.tembok, kasar: .9, ...opsi });
    const t = TEMBOK / 2, pz = PINTU.y * S, pw = 1.5, ph = 2.2;
    dinding(L / 2, t, 0, 0, L, TEMBOK);
    dinding(0, t, D / 2, Math.PI / 2, D, TEMBOK);
    dinding(L, t, (pz - pw / 2) / 2, -Math.PI / 2, pz - pw / 2, TEMBOK);
    dinding(L, t, (pz + pw / 2 + D) / 2, -Math.PI / 2, D - pz - pw / 2, TEMBOK);
    dinding(L, (TEMBOK + ph) / 2, pz, -Math.PI / 2, pw, TEMBOK - ph, { lapis: LAPIS.polos });
    for (let i = 0; i < 6; i++) dinding(L * (i + .5) / 6, t, D, Math.PI, L / 6, TEMBOK, { lapis: LAPIS.etalase, kasar: .25 });
    // pintu geser yang membuka saat ada pelanggan di dekatnya
    for (const z of [-1, 1]) this.kotak(L, ph / 2, pz + z * pw / 2, .1, ph, .07, abu, { kasar: .4 });
    this.kotak(L, ph, pz, .14, .12, pw + .07, abu, { kasar: .4 });
    for (const z of [-1, 1])
      this.kotak(L + .02, ph / 2, pz + z * (pw / 4 + this.pintu * pw * .46), .03, ph - .1, pw / 2, rgb("#a9d4e6"), { kasar: .1, alfa: .38 });
    this.taruh("bidang", M4.rangkai(M4.geser(L - .8, .011, pz), M4.putarX(-Math.PI / 2), M4.skala(1, 1.5, 1)), rgb("#4a5058"), { lapis: LAPIS.kain, kasar: 1 });

    // gudang: pembatas rendah dan kardus cadangan tiap kategori
    for (const [a, b] of [[0, 470], [700, LEBAR]]) {
      this.kotak((a + b) / 2 * S, .5, 45 * S, (b - a) * S, 1, .06, rgb("#e9e7e0"), { kasar: .8 });
      this.kotak((a + b) / 2 * S, 1.01, 45 * S, (b - a) * S, .05, .1, rgb("#2b6ca8"), { kasar: .5 });
    }
    this.taruh("bidang", M4.letak(585 * S, 2.1, .02, 2.1, .46, 1), PUTIH, { lapis: LAPIS.gudang, pijar: .35 });
    const penuh = Math.max(...toko.d.gudang, toko.d.kapasitas, 1);
    for (let k = 0; k < toko.gudang.length; k++) {
      const x = (k + .5) * L / 12, n = Math.min(Math.ceil(toko.gudang[k] / penuh * 10), 15);
      this.kotak(x, .06, .32, 1.15, .1, .5, rgb("#9a7448"), { lapis: LAPIS.kayu });
      for (let i = 0; i < n; i++) {
        const miring = (acak(k, i) - .5) * .12;
        this.taruh("balok", M4.rangkai(M4.geser(x + (i % 3 - 1) * .38, .27 + Math.floor(i / 3) * .33, .32), M4.putarY(miring), M4.skala(.36, .32, .42)),
          PUTIH, { lapis: LAPIS.kardus, kasar: .95 });
      }
    }
  }

  rakBarang(toko, k) {
    const { x, y } = rakDi(k), lebar = LEBAR_RAK * S, cx = x * S + lebar / 2, dalam = .42, cz = (y + 18) * S, tinggi = 1.52;
    const logam = rgb("#eceeef"), kosong = toko.rak[k] === 0, tipis = toko.rak[k] <= toko.d.menipis;
    this.noda(cx, cz + .08, lebar + .7, dalam + .7, .4);
    this.kotak(cx, tinggi / 2, cz - dalam / 2 + .02, lebar, tinggi, .03, PUTIH, { lapis: LAPIS.punggung, ulang: 6, kasar: .6 });
    this.kotak(cx, .07, cz, lebar, .14, dalam, rgb("#4a535c"), { kasar: .6 });
    for (const s of [-1, 1]) this.kotak(cx + s * lebar / 2, tinggi / 2, cz, .035, tinggi, dalam, logam, { kasar: .45 });
    // papan atas memberi tanda: biru biasa, kuning menipis, merah kosong
    this.kotak(cx, tinggi + .08, cz - dalam / 2 + .05, lebar + .04, .17, .05, kosong ? rgb("#d33a30") : tipis ? rgb("#e0a21c") : rgb("#2b6ca8"), { kasar: .5, pijar: kosong ? .6 : 0 });
    const susun = 4, petak = Math.min(Math.ceil(toko.d.kapasitas / susun), 18) * susun, baris = petak / susun;
    const isi = Math.ceil(toko.rak[k] / toko.d.kapasitas * petak), lt = (lebar - .08) / baris, jarak = .34;
    for (let s = 0; s < susun; s++) {
      const py = .16 + s * jarak;
      if (s) this.kotak(cx, py - .012, cz + .01, lebar - .03, .022, dalam - .02, logam, { kasar: .4 });
      this.kotak(cx, py - .02, cz + dalam / 2 + .005, lebar - .03, .05, .012, PUTIH, { lapis: LAPIS.label, ulang: baris, kasar: .4 });
    }
    // Urutan pengosongan petak tetap untuk tiap rak, supaya celahnya tampak wajar.
    this.urutan ??= {};
    const kunci = k + ":" + petak;
    const urut = this.urutan[kunci] ??= Array.from({ length: petak }, (_, i) => i).sort((a, b) => acak(a, k + 1) - acak(b, k + 1));
    for (let i = 0; i < isi; i++) {
      const p = urut[i], s = Math.floor(p / baris), kol = p % baris, px = cx - lebar / 2 + .04 + (kol + .5) * lt, py = .16 + s * jarak;
      const lapis = LAPIS.barang + k + (s % 2) * 12, beda = .92 + acak(p, k) * .08, w = [beda, beda, beda];
      const bentuk = ["balok", "botol", "tabung", "balok", "balok", "balok", "botol", "kantong", "botol", "kantong", "kantong", "balok"][k];
      if (bentuk === "balok" || bentuk === "kantong") {
        const t = .2 + (k % 4) * .022, tebal = bentuk === "balok" ? .26 : .17;
        const m = M4.letak(px, py + t / 2, cz + .04 + (acak(p, 5) - .5) * .02, lt * .9, t, tebal);
        this.taruh("balok", bentuk === "balok" ? m : M4.kali(m, M4.putarX(-.1)), w, { lapis, kasar: bentuk === "balok" ? .55 : .28 });
      } else {
        const n = Math.max(1, Math.round(lt / .115)), r = Math.min(lt / n * .92, .13), t = bentuk === "botol" ? .285 : .17;
        for (let a = 0; a < n; a++) for (let d = 0; d < 2; d++)
          this.taruh(bentuk, M4.letak(px + (a - (n - 1) / 2) * lt / n, py + t / 2, cz + .13 - d * .15, r, t, r), w, { lapis, kasar: .25 });
      }
    }
  }

  mejaKasir(toko, i, detik) {
    const s = toko.staf[i], x = toko.kasir(i).x * S, z = 521 * S, w = Math.min(84, toko.jarakKasir - 12) * S;
    const buka = s.lokasi === "kasir" && s.status !== "pindah" && s.status !== "absen";
    this.noda(x, z, w + .6, 1.1, .45);
    this.kotak(x, .44, z, w, .88, .46, rgb("#f0eee8"), { kasar: .6 });
    this.kotak(x, .5, z - .235, w, .3, .012, rgb("#2b6ca8"), { kasar: .5 });
    this.kotak(x, .9, z, w + .06, .045, .54, PUTIH, { lapis: LAPIS.kayu, kasar: .35 });
    this.kotak(x - w * .22, .926, z, w * .42, .012, .38, rgb("#2a2d31"), { kasar: .6 });
    this.kotak(x + w * .3, .96, z + .05, .1, .1, .1, rgb("#30353b"), { kasar: .4 });
    const layar = M4.rangkai(M4.geser(x + w * .3, 1.14, z + .06), M4.putarX(-.12));
    this.taruh("balok", M4.kali(layar, M4.skala(.34, .25, .035)), rgb("#23272c"), { kasar: .3 });
    if (buka) this.taruh("bidang", M4.rangkai(layar, M4.geser(0, 0, .02), M4.skala(.31, .22, 1)), PUTIH, { lapis: LAPIS.layar, pijar: .8 });
    this.kotak(x + w * .48, 1.3, z - .18, .03, .85, .03, rgb("#8b939a"), { kasar: .3 });
    this.kotak(x + w * .48, 1.82, z - .18, .44, .22, .05, PUTIH, { lapis: buka ? LAPIS.kasirBuka : LAPIS.kasirTutup, pijar: buka ? .7 : 0 });
    if (s.status === "melayani") for (let a = 0; a < 3; a++) {
      const g = (detik * .25 + a / 3) % 1;
      this.kotak(x - w * .4 + g * w * .4, 1.0, z - .05 + acak(a) * .08, .1, .14, .08, PUTIH, { lapis: LAPIS.barang + (a * 5) % 12, kasar: .4 });
    }
  }

  // ---------- orang ----------
  orang(benda, t, detik, o) {
    const g = benda.gerak(t), x = g.x * S, z = g.y * S;
    let arah = g.jalan ? Math.atan2(g.dx, g.dy) : o.hadap;
    const lama = this.sudut.get(benda);
    if (lama !== undefined) {
      const beda = Math.atan2(Math.sin(arah - lama), Math.cos(arah - lama));
      arah = lama + beda * (this.dt > 0 ? 1 - Math.exp(-this.dt * 10) : 1);
    }
    this.sudut.set(benda, arah);
    const tinggi = o.tinggi, langkah = g.tempuh * S * 4.4, ayun = g.jalan ? Math.sin(langkah) : 0;
    const naik = g.jalan ? Math.abs(Math.cos(langkah)) * .025 : Math.sin(detik * 1.6 + o.benih) * .004;
    const akar = M4.rangkai(M4.geser(x, naik, z), M4.putarY(arah), M4.skala(tinggi, tinggi, tinggi));
    const pasang = (bentuk, m, w, opsi) => this.taruh(bentuk, m, w, opsi);
    this.noda(x, z, .75, .75, .5);

    for (const s of [-1, 1]) {
      const a = -s * ayun * .5, tekuk = g.jalan ? Math.max(0, Math.sin(langkah * 1 + (s > 0 ? 1.1 : 1.1 + Math.PI))) * .85 : 0;
      const paha = M4.rangkai(akar, M4.geser(s * .088, .86, 0), M4.putarX(a));
      pasang("ruas", M4.kali(paha, M4.skala(.17, .42, .18)), o.celana, { lapis: LAPIS.kain, kasar: .95 });
      const betis = M4.rangkai(paha, M4.geser(0, -.41, 0), M4.putarX(tekuk));
      pasang("ruas", M4.kali(betis, M4.skala(.135, .4, .14)), o.celana, { lapis: LAPIS.kain, kasar: .95 });
      pasang("bola", M4.rangkai(betis, M4.geser(0, -.405, .045), M4.skala(.105, .09, .26)), o.sepatu, { kasar: .5 });
    }
    if (o.rok) pasang("rok", M4.rangkai(akar, M4.geser(0, .16, 0), M4.skala(.5, .78, .4 + Math.abs(ayun) * .14)), o.celana, { lapis: LAPIS.kain, kasar: .95 });
    const badan = M4.rangkai(akar, M4.geser(0, .82, 0), M4.putarY(ayun * .1), M4.putarX(o.tunduk || 0));
    pasang("badan", M4.kali(badan, M4.skala(.43, .56, .25)), o.baju, { lapis: o.seragam ? LAPIS.baju : LAPIS.kain, kasar: .9 });

    for (const s of [-1, 1]) {
      let bahu = s * ayun * .55, siku = -.22 - Math.abs(ayun) * .25, buka = s * .09;
      if (!g.jalan || o.tetapPegang) {
        if (o.pose === "ambil" && s > 0) { const r = Math.max(0, Math.sin(detik * 1.5 + o.benih)); bahu = -.25 - r * 1.2; siku = -.5 + r * .35; }
        else if (o.pose === "isi") { bahu = -1.05 - Math.sin(detik * 3 + (s > 0 ? 0 : .5)) * .35; siku = -.55; }
        else if (o.pose === "kasir") { bahu = -.55 - Math.sin(detik * 4 + s * 1.5) * .22; siku = -.95; }
        else if (o.pose === "siaga") { bahu = -.35; siku = -.75; buka = -s * .12; }
        else if (o.pose === "bawa") { bahu = -.6; siku = -.95; buka = -s * .08; }
      }
      if (o.keranjang && s < 0) { bahu = -.25 + ayun * .08; siku = -1.2; }
      const atas = M4.rangkai(badan, M4.geser(s * .222, .475, 0), M4.putarZ(buka), M4.putarX(bahu));
      pasang("ruas", M4.kali(atas, M4.skala(.115, .29, .12)), o.baju, { lapis: LAPIS.kain, kasar: .9 });
      const bawah = M4.rangkai(atas, M4.geser(0, -.28, 0), M4.putarX(siku));
      pasang("ruas", M4.kali(bawah, M4.skala(.085, .25, .085)), o.lenganPanjang ? o.baju : o.kulit, { kasar: .75 });
      pasang("bola", M4.rangkai(bawah, M4.geser(0, -.285, 0), M4.skala(.075, .1, .07)), o.kulit, { kasar: .6 });
      if (o.keranjang && s < 0) this.keranjang(M4.rangkai(akar, M4.geser(-.3, .74, .24)), o);
      if (o.kantong && s > 0) pasang("balok", M4.rangkai(bawah, M4.putarX(-siku - bahu), M4.geser(0, -.46, 0), M4.skala(.24, .28, .13)), rgb("#f4f4ef"), { kasar: .35 });
    }
    if (o.pose === "bawa") pasang("balok", M4.rangkai(akar, M4.geser(0, 1.02, .34), M4.skala(.42, .28, .32)), PUTIH, { lapis: LAPIS.kardus, kasar: .95 });

    const kepala = M4.rangkai(badan, M4.geser(0, .68, .01), M4.putarX((o.tunduk || 0) + (o.pose === "ambil" && !g.jalan ? .12 : 0)),
      M4.putarY(g.jalan ? 0 : Math.sin(detik * .7 + o.benih * 3) * .22));
    pasang("bola", M4.kali(kepala, M4.skala(.195, .25, .215)), o.kulit, { lapis: LAPIS.wajah, kasar: .65 });
    pasang("bola", M4.rangkai(kepala, M4.geser(0, -.012, .108), M4.skala(.03, .045, .04)), o.kulit, { kasar: .65 });
    if (o.gaya === "hijab") {
      pasang("hijab", M4.rangkai(kepala, M4.geser(0, .005, -.028), M4.putarX(-.12), M4.skala(.245, .29, .235)), o.kerudung, { lapis: LAPIS.kain, kasar: .95 });
    } else if (o.gaya === "topi") {
      pasang("rambut", M4.rangkai(kepala, M4.geser(0, .02, -.01), M4.skala(.215, .24, .235)), o.baju, { lapis: LAPIS.kain, kasar: .9 });
      pasang("balok", M4.rangkai(kepala, M4.geser(0, .03, .14), M4.putarX(.12), M4.skala(.16, .014, .11)), o.baju, { kasar: .9 });
    } else {
      pasang("rambut", M4.rangkai(kepala, M4.geser(0, .012, -.014), M4.putarX(-.42), M4.skala(.213, .262, .235)), o.rambut, { kasar: .5 });
      if (o.gaya === "panjang") pasang("bola", M4.rangkai(kepala, M4.geser(0, -.1, -.075), M4.skala(.2, .36, .11)), o.rambut, { kasar: .5 });
    }
    return { x, y: 1.78 * tinggi, z };
  }
  keranjang(m, o) {
    const merah = rgb("#cf2f2a");
    this.taruh("balok", M4.rangkai(m, M4.geser(0, -.09, 0), M4.skala(.26, .02, .38)), merah, { kasar: .4 });
    for (const s of [-1, 1]) {
      this.taruh("balok", M4.rangkai(m, M4.geser(s * .13, 0, 0), M4.skala(.015, .18, .38)), merah, { kasar: .4 });
      this.taruh("balok", M4.rangkai(m, M4.geser(0, 0, s * .19), M4.skala(.26, .18, .015)), merah, { kasar: .4 });
    }
    this.taruh("balok", M4.rangkai(m, M4.geser(0, .17, 0), M4.skala(.02, .018, .36)), rgb("#2a2a2a"), { kasar: .5 });
    o.isi.slice(0, 6).forEach((k, i) => this.taruh("balok", M4.rangkai(m, M4.geser((i % 2 - .5) * .11, .0 + Math.floor(i / 6) * .1, (Math.floor(i / 2) - 1) * .11),
      M4.putarY(acak(i, k)), M4.skala(.09, .17, .08)), PUTIH, { lapis: LAPIS.barang + k, kasar: .45 }));
  }
  rupa(id) {
    const pilih = (d, n) => d[Math.floor(acak(id, n) * d.length)], wanita = acak(id, 1) > .5;
    const gaya = !wanita ? "pendek" : acak(id, 2) < .55 ? "hijab" : "panjang";
    return { benih: acak(id, 9) * 6, kulit: pilih(KULIT, 3), baju: pilih(BAJU, 4), celana: pilih(CELANA, 5), rambut: pilih(RAMBUT, 6),
      kerudung: pilih(BAJU, 7), sepatu: pilih(CELANA, 8), gaya, rok: gaya === "hijab" && acak(id, 10) > .4,
      lenganPanjang: gaya === "hijab" || acak(id, 11) > .7, tinggi: (wanita ? .9 : .97) + acak(id, 12) * .08 };
  }

  susun(toko, t, detik) {
    for (const d of [this.padat, this.bening]) for (const k in d) d[k].n = 0;
    const tanda = [];
    let dekat = false;
    for (const p of toko.pelanggan.values()) {
      const g = p.benda.posisi(t);
      dekat ||= Math.hypot((g.x - PINTU.x) * S, (g.y - PINTU.y) * S) < 1.6;
    }
    this.pintu += ((dekat ? 1 : 0) - this.pintu) * (this.dt > 0 ? 1 - Math.exp(-this.dt * 7) : 1);
    this.bangunan(toko);
    for (let k = 0; k < toko.rak.length; k++) this.rakBarang(toko, k);
    for (let i = 0; i < toko.jumlahKasir; i++) this.mejaKasir(toko, i, detik);

    for (const [id, p] of toko.pelanggan) {
      const rupa = p.rupa ??= this.rupa(id), kesal = p.status === "pergi";
      const hadap = p.tahap === "antre" ? Math.PI / 2 : p.tahap === "layan" ? 0 : p.tahap === "pulang" ? Math.PI / 2 : Math.PI;
      const a = this.orang(p.benda, t, detik, { ...rupa, hadap, pose: p.tahap === "zona" ? "ambil" : "diam", isi: p.isi,
        keranjang: p.tahap !== "pulang" && p.tahap !== "layan" && p.isi.length > 0, kantong: p.tahap === "pulang" && !kesal });
      const teks = kesal ? "pergi" : p.tanda && t - p.tanda.t < .8 ? p.tanda.teks : "";
      if (teks) tanda.push({ ...a, teks, warna: "#c62828", tinta: "#ffffff" });
      else if (id === this.ikut) tanda.push({ ...a, teks: "diikuti", warna: "#ffffff", tinta: "#191919" });
    }
    toko.staf.forEach((s, i) => {
      if (s.status === "absen") return;
      const warna = rgb(W[s.kelompok]), diKasir = s.lokasi === "kasir" && s.status !== "pindah";
      const rupa = s.rupa ??= { ...this.rupa(900 + i * 7), gaya: "topi", rok: false, lenganPanjang: false, celana: rgb("#262b33"), sepatu: rgb("#1b1d20") };
      const a = this.orang(s.benda, t, detik, { ...rupa, baju: warna, seragam: true, isi: [], hadap: s.status === "terima" ? 0 : Math.PI,
        pose: s.status === "melayani" ? "kasir" : s.status === "rak" ? "isi" : s.status === "terima" ? "bawa" : diKasir ? "siaga" : "diam" });
      if (s.status === "rak") {
        const g = s.benda.posisi(t);
        this.noda((g.x - 34) * S, g.y * S, .8, .7, .4);
        for (let b = 0; b < 2; b++) this.kotak((g.x - 34) * S, .17 + b * .32, (g.y + 2) * S, .46, .31, .38, PUTIH, { lapis: LAPIS.kardus, kasar: .95 });
      }
      const pikir = s.pikir && t - s.pikir.t < .6 && this.kanvas.clientWidth >= 560 ? ": " + s.pikir.teks : "";
      tanda.push({ ...a, teks: (s.kelompok === "tetap" ? "T" : "S") + s.nomor + pikir, warna: W[s.kelompok], tinta: "#191919", tebal: true });
    });
    for (let k = 0; k < toko.rak.length; k++) {
      const { x, y } = rakDi(k), kosong = toko.rak[k] === 0, tipis = toko.rak[k] <= toko.d.menipis;
      tanda.unshift({ x: (x + LEBAR_RAK / 2) * S, y: 1.62, z: (y + 8) * S, rak: true, teks: "Rak " + (k + 1) + (kosong ? (toko.gudang[k] ? ": kosong" : ": habis") : ""),
        warna: kosong ? "#c62828" : tipis ? "#e0a21c" : "#24476b", tinta: tipis && !kosong ? "#191919" : "#ffffff" });
    }
    return tanda;
  }

  // ---------- menggambar ----------
  kirim() {
    const gl = this.gl;
    for (const jenis of ["padat", "bening"]) for (const [nama, k] of Object.entries(this[jenis])) if (k.n) {
      gl.bindBuffer(gl.ARRAY_BUFFER, this.bentuk[nama].salinan[jenis]);
      gl.bufferData(gl.ARRAY_BUFFER, k.data.subarray(0, k.n * 24), gl.DYNAMIC_DRAW);
    }
  }
  lukisSemua(jenis, kecuali) {
    const gl = this.gl;
    for (const [nama, k] of Object.entries(this[jenis])) {
      if (!k.n || nama === kecuali) continue;
      const b = this.bentuk[nama];
      gl.bindVertexArray(b.vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, b.salinan[jenis]);
      for (let i = 0; i < 6; i++) gl.vertexAttribPointer(3 + i, 4, gl.FLOAT, false, 96, i * 16);
      gl.drawElementsInstanced(gl.TRIANGLES, b.jumlah, gl.UNSIGNED_SHORT, 0, k.n);
    }
  }
  satu(bentuk, m, warna, lapis, kasar, ulang) {
    const gl = this.gl, b = this.bentuk[bentuk];
    gl.bindVertexArray(b.vao);
    for (let i = 0; i < 6; i++) gl.disableVertexAttribArray(3 + i);
    for (let i = 0; i < 4; i++) gl.vertexAttrib4f(3 + i, m[i * 4], m[i * 4 + 1], m[i * 4 + 2], m[i * 4 + 3]);
    gl.vertexAttrib4f(7, ...warna, 1);
    gl.vertexAttrib4f(8, lapis, kasar, 0, ulang);
    gl.drawElements(gl.TRIANGLES, b.jumlah, gl.UNSIGNED_SHORT, 0);
    for (let i = 0; i < 6; i++) gl.enableVertexAttribArray(3 + i);
  }

  gambar(toko, t, detik, kamera) {
    const gl = this.gl, cw = this.kanvas.clientWidth, ch = this.kanvas.clientHeight;
    if (!cw || !ch) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2), w = Math.round(cw * dpr), h = Math.round(ch * dpr);
    if (this.kanvas.width !== w || this.kanvas.height !== h) { this.kanvas.width = this.teks.width = w; this.kanvas.height = this.teks.height = h; }
    this.dt = Math.min(Math.max(detik - (this.detikLalu ?? detik), 0), .1);
    this.detikLalu = detik;
    const tanda = this.susun(toko, t, detik);
    this.kirim();

    const { mata, ke } = kamera.pandang(this, toko, t, cw / ch);
    const VP = M4.kali(M4.perspektif(.56, cw / ch, .2, 90), M4.lihat(mata, ke));
    const L = LEBAR * S, D = TINGGI * S, arah = [.36, .86, .37], g = Math.hypot(...arah), a = arah.map(v => v / g);
    const pusat = [L / 2, 0, D / 2];
    const VPc = M4.kali(M4.orto(-9.6, 9.6, -7, 7, 1, 30), M4.lihat(pusat.map((v, i) => v + a[i] * 15), pusat));

    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.disable(gl.STENCIL_TEST); gl.frontFace(gl.CCW);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.petaBingkai);
    gl.viewport(0, 0, 2048, 2048);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(this.peta.p);
    gl.uniformMatrix4fv(this.peta.u.VP, false, VPc);
    gl.uniform1f(this.peta.u.cermin, 1);
    this.lukisSemua("padat", "bidang");
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);

    gl.viewport(0, 0, w, h);
    gl.clearColor(...rgb(W.dasar), 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT | gl.STENCIL_BUFFER_BIT);
    const u = this.utama.u;
    gl.useProgram(this.utama.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D_ARRAY, this.gambarTekstur); gl.uniform1i(u.gambar, 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.petaTekstur); gl.uniform1i(u.peta, 1);
    gl.uniformMatrix4fv(u.VP, false, VP); gl.uniformMatrix4fv(u.VPcahaya, false, VPc);
    gl.uniform3fv(u.mata, mata); gl.uniform3fv(u.arah, a); gl.uniform1f(u.cermin, 1); gl.uniform1f(u.lantai, 0);
    this.satu("balok", M4.letak(L / 2, -.11, D / 2, L + .24, .2, D + .24), rgb("#8f949a"), 0, .9, 1);

    // Pantulan di lantai: isi toko digambar terbalik, hanya di dalam batas lantai.
    const lantai = M4.rangkai(M4.geser(L / 2, 0, D / 2), M4.putarX(-Math.PI / 2), M4.skala(L, D, 1));
    gl.enable(gl.STENCIL_TEST);
    gl.stencilFunc(gl.ALWAYS, 1, 255); gl.stencilOp(gl.KEEP, gl.KEEP, gl.REPLACE); gl.colorMask(false, false, false, false);
    this.satu("bidang", lantai, PUTIH, 0, 1, 1);
    gl.colorMask(true, true, true, true);
    gl.stencilFunc(gl.EQUAL, 1, 255); gl.stencilOp(gl.KEEP, gl.KEEP, gl.KEEP);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.uniform1f(u.cermin, -1); gl.frontFace(gl.CW);
    this.lukisSemua("padat");
    gl.frontFace(gl.CCW); gl.uniform1f(u.cermin, 1);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.uniform1f(u.lantai, 1);
    this.satu("bidang", lantai, PUTIH, LAPIS.lantai, .22, -.83);
    gl.uniform1f(u.lantai, 0);
    gl.disable(gl.STENCIL_TEST); gl.disable(gl.BLEND);

    this.lukisSemua("padat");
    gl.enable(gl.BLEND); gl.depthMask(false);
    this.lukisSemua("bening");
    gl.depthMask(true);
    gl.bindVertexArray(null);
    this.namai(tanda, VP, cw, ch, dpr, kamera);
  }
  namai(tanda, VP, cw, ch, dpr, kamera) {
    const c = this.teks.getContext("2d");
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, cw, ch);
    c.textAlign = "center"; c.textBaseline = "middle";
    for (const { x, y, z, teks: penuh, warna, tinta, rak, tebal } of tanda) {
      const teks = rak && cw < 560 ? penuh.slice(4) : penuh;
      const q = [0, 1, 2, 3].map(i => VP[i] * x + VP[4 + i] * y + VP[8 + i] * z + VP[12 + i]);
      if (q[3] < .5) continue;
      const px = (q[0] / q[3] * .5 + .5) * cw, py = (.5 - q[1] / q[3] * .5) * ch;
      if (px < -60 || px > cw + 60 || py < -20 || py > ch + 20) continue;
      const u = cw < 560 ? 11 : 13;
      c.font = `${tebal ? 700 : 600} ${u}px system-ui, sans-serif`;
      const l = c.measureText(teks).width + (tebal ? 10 : 12), t = u + 7;
      c.fillStyle = warna; c.beginPath(); c.roundRect(px - l / 2, py - t / 2 - (rak ? 0 : 6), l, t, 5); c.fill();
      c.fillStyle = tinta; c.fillText(teks, px, py + .5 - (rak ? 0 : 6));
    }
  }
}

// ---------- kamera, dipakai bersama oleh semua toko yang diputar ----------
const SUDUT = {
  semua: { ke: [8.15, .2, 4.8], yaw: -.26, pitch: .82, jarak: 20.4 },
  rak: { ke: [6.6, .8, 3.9], yaw: .5, pitch: .5, jarak: 8 },
  kasir: { ke: [12.3, .8, 7.6], yaw: -.75, pitch: .42, jarak: 8 },
  ikuti: { ke: [8, 1, 4.75], yaw: .3, pitch: .55, jarak: 5.2 },
};
class Kamera {
  constructor() { this.pilih("semua"); this.kini = this.salin(this.tuju); }
  salin(s) { return { ...s, ke: [...s.ke] }; }
  pilih(nama) { this.nama = nama; this.tuju = this.salin(SUDUT[nama]); }
  putar(dx, dy) {
    this.tuju.yaw -= dx * .006;
    this.tuju.pitch = Math.min(Math.max(this.tuju.pitch + dy * .005, .1), 1.5);
  }
  dekat(f) { this.tuju.jarak = Math.min(Math.max(this.tuju.jarak * f, 2.2), 30); }
  geser(dx, dy) {
    if (this.nama === "ikuti") return;
    const f = this.kini.jarak * .0014, c = Math.cos(this.kini.yaw), s = Math.sin(this.kini.yaw), k = this.tuju.ke;
    k[0] = Math.min(Math.max(k[0] - (dx * c + dy * s) * f, 0), LEBAR * S);
    k[2] = Math.min(Math.max(k[2] + (dx * s - dy * c) * f, 0), TINGGI * S);
  }
  // Mendekati tujuan dengan halus. Menjawab true selama masih bergerak.
  maju(dt) {
    const f = 1 - Math.exp(-dt * 6);
    let beda = 0;
    const dekati = (a, b) => { beda = Math.max(beda, Math.abs(b - a)); return Math.abs(b - a) < .002 ? b : a + (b - a) * f; };
    for (const n of ["yaw", "pitch", "jarak"]) this.kini[n] = dekati(this.kini[n], this.tuju[n]);
    this.kini.ke = this.kini.ke.map((v, i) => dekati(v, this.tuju.ke[i]));
    return beda > .002;
  }
  pandang(adegan, toko, t, aspek) {
    const { yaw, pitch, jarak } = this.kini;
    let ke = this.kini.ke;
    if (this.nama === "ikuti") {
      let p = toko.pelanggan.get(adegan.ikut);
      if (!p) {  // pindah ke pelanggan yang paling baru masuk
        adegan.ikut = [...toko.pelanggan].filter(([, x]) => x.hapus === undefined).map(([id]) => id).pop();
        p = toko.pelanggan.get(adegan.ikut);
      }
      if (p) {
        const q = p.benda.posisi(t), sasar = [q.x * S, 1, q.y * S], f = adegan.dt > 0 ? 1 - Math.exp(-adegan.dt * 5) : 1;
        adegan.titik = (adegan.titik ?? sasar).map((v, i) => v + (sasar[i] - v) * f);
        ke = adegan.titik;
      }
    } else adegan.ikut = adegan.titik = undefined;
    const d = jarak * (this.nama === "semua" ? Math.max(1, 1.72 / aspek) : 1), cp = Math.cos(pitch);
    return { ke, mata: [ke[0] + d * Math.sin(yaw) * cp, Math.max(ke[1] + d * Math.sin(pitch), .25), ke[2] + d * Math.cos(yaw) * cp] };
  }
}
