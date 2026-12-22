// Erzeugt Hochformat-Bilder (1080 x 1920) mit Titel, Emojis und Messwerten.
// Jede Zeile ist ein farbiges Band. Bei Temperaturen bestimmt der Wert die Farbe.
const fs = require("node:fs");
const { RequestValidationError } = require("./validation");

const W = 1080;
const H = 1920;
const LEFT = 84;
const WIDTH = W - 2 * LEFT;
const TOP = 230; // darüber liegt in WhatsApp die Statusleiste
const BOTTOM = 1640; // darunter liegen Bildunterschrift und Antwortfeld
const FONT = "Barlow Condensed";
const IMAGE_ROOTS = ["/config/www/", "/media/"];
const STORE = "/data/infobild.json";
const DAY_MS = 24 * 60 * 60 * 1000;
// Temperatur -> Farbe, dazwischen wird gemischt.
const SCALE = [
  [-15, [30, 38, 92]], [-5, [38, 84, 150]], [3, [84, 148, 186]], [10, [150, 186, 170]],
  [17, [226, 198, 120]], [22, [232, 152, 74]], [28, [214, 88, 48]], [36, [150, 28, 40]],
];

const fail = (text) => { throw new RequestValidationError(`infobild: ${text}`); };
const clean = (value, field, max) => {
  if (value === undefined || value === null) return "";
  if (!["string", "number", "boolean"].includes(typeof value)) fail(`${field} muss Text sein.`);
  const text = String(value).replace(/[\u0000-\u0008\u000b-\u001f]/g, "").trim();
  if ([...text].length > max) fail(`${field} darf höchstens ${max} Zeichen haben.`);
  return text;
};
const xml = (text) => text.replace(/[<>&"']/g, (c) => `&#${c.charCodeAt(0)};`);
const segments = (text) => [...new Intl.Segmenter("de", { granularity: "grapheme" }).segment(text)];
const isEmoji = (text) => /\p{Extended_Pictographic}|\p{Regional_Indicator}/u.test(text);
const units = (text) => segments(text).reduce(
  (sum, { segment }) => sum + (isEmoji(segment) ? 1.25 : /[MWmw%]/.test(segment) ? 0.75 : 0.5), 0);
const fit = (text, size, width) => Math.round(Math.min(size, width / Math.max(units(text), 0.5)));

const hex = (value, field) => {
  const text = clean(value, field, 7);
  if (!text) return undefined;
  if (!/^#[0-9a-f]{6}$/i.test(text)) fail(`${field} muss wie "#1e4620" aussehen.`);
  return [1, 3, 5].map((i) => parseInt(text.slice(i, i + 2), 16));
};
const temperatureColor = (text) => {
  const match = text.replace(/\u2212/g, "-").match(/(-?\d+(?:[.,]\d+)?)\s*°/);
  if (!match) return undefined;
  const value = Number(match[1].replace(",", "."));
  const next = SCALE.findIndex(([limit]) => value <= limit);
  if (next === 0) return SCALE[0][1];
  if (next === -1) return SCALE.at(-1)[1];
  const [[low, a], [high, b]] = [SCALE[next - 1], SCALE[next]];
  return a.map((part, i) => Math.round(part + ((b[i] - part) * (value - low)) / (high - low)));
};
const css = (rgb) => `rgb(${rgb.join(",")})`;
const ink = (rgb) => (rgb[0] * 0.299 + rgb[1] * 0.587 + rgb[2] * 0.114 > 140 ? "#16181c" : "#ffffff");

const wrap = (text, size) => text.split("\n").flatMap((paragraph) => {
  const lines = [""];
  for (const word of paragraph.split(/\s+/)) {
    const candidate = lines.at(-1) ? `${lines.at(-1)} ${word}` : word;
    if (units(candidate) * size > WIDTH && lines.at(-1)) lines.push(word);
    else lines[lines.length - 1] = candidate;
  }
  return lines;
});
const svgText = (x, y, size, weight, fill, text, extra = "") =>
  `<text x="${x}" y="${Math.round(y)}" font-family="'${FONT}'" font-size="${size}" font-weight="${weight}" fill="${fill}" ${extra}>${xml(text)}</text>`;

const parse = (input) => {
  if (!input || typeof input !== "object" || Array.isArray(input)) fail("Angaben fehlen.");
  const rows = input.zeilen ?? [];
  if (!Array.isArray(rows) || rows.length > 6) fail("zeilen muss eine Liste mit höchstens 6 Einträgen sein.");
  const data = {
    titel: clean(input.titel, "titel", 40),
    untertitel: clean(input.untertitel, "untertitel", 60),
    emoji: clean(input.emoji, "emoji", 12),
    text: clean(input.text, "text", 300),
    farbe: hex(input.farbe, "farbe") || [24, 28, 34],
    hintergrund: clean(input.hintergrund, "hintergrund", 300),
    zeilen: rows.map((row, i) => {
      if (!row || typeof row !== "object") fail(`Zeile ${i + 1} ist ungültig.`);
      const wert = clean(row.wert, `wert in Zeile ${i + 1}`, 24);
      return {
        name: clean(row.name, `name in Zeile ${i + 1}`, 30),
        emoji: clean(row.emoji, `emoji in Zeile ${i + 1}`, 12),
        wert,
        farbe: hex(row.farbe, `farbe in Zeile ${i + 1}`) || temperatureColor(wert) || (i % 2 ? [206, 200, 186] : [226, 221, 208]),
      };
    }),
  };
  if (!data.titel && !data.text && !data.zeilen.length) fail("titel, text oder zeilen angeben.");
  return data;
};

const buildSvg = (data, photo) => {
  const parts = [];
  // Texte mit Emojis kommen als eigene Ebene, nur so bleiben die Emojis farbig.
  const layers = [];
  const write = (x, y, size, weight, fill, text, extra = "") => {
    if (!isEmoji(text)) return svgText(x, y, size, weight, fill, text, extra);
    layers.push({ x, y, size, weight, fill, text, end: extra.includes("end") });
    return "";
  };
  const head = ink(photo ? [0, 0, 0] : data.farbe);
  if (!photo) parts.push(`<rect width="${W}" height="${H}" fill="${css(data.farbe)}"/>`);
  else parts.push(`<rect width="${W}" height="${H}" fill="#000" fill-opacity="0.35"/>`);

  let y = TOP;
  if (data.emoji) { y += 120; parts.push(write(LEFT, y, 130, 400, head, data.emoji)); y += 30; }
  if (data.titel) {
    const size = fit(data.titel, 210, WIDTH);
    y += size * 0.86; parts.push(write(LEFT - 4, y, size, 700, head, data.titel)); y += 20;
  }
  if (data.untertitel) {
    const size = fit(data.untertitel, 62, WIDTH);
    y += size + 28; parts.push(write(LEFT, y, size, 500, head, data.untertitel, 'fill-opacity="0.8"')); y += 10;
  }
  if (data.text) {
    let size = 78;
    const limit = (data.zeilen.length ? 1000 : BOTTOM) - y - 40;
    while (size > 40 && wrap(data.text, size).length * size * 1.2 > limit) size -= 4;
    y += 40;
    for (const line of wrap(data.text, size)) { y += size * 1.2; parts.push(write(LEFT, y, size, 500, head, line)); }
  }
  if (data.zeilen.length) {
    const start = Math.max(y + 70, data.zeilen.length > 3 ? 0 : 760);
    const height = (BOTTOM - start) / data.zeilen.length;
    data.zeilen.forEach((row, i) => {
      const top = start + i * height;
      const last = i === data.zeilen.length - 1;
      const color = ink(row.farbe);
      parts.push(`<rect x="0" y="${Math.round(top)}" width="${W}" height="${Math.ceil((last ? H - top : height) + 1)}" fill="${css(row.farbe)}"${photo ? ' fill-opacity="0.86"' : ""}/>`);
      const label = Math.round(Math.min(66, height * 0.24));
      const icon = Math.round(Math.min(170, height * 0.5));
      const room = WIDTH - (row.emoji ? icon * 1.3 * Math.max(segments(row.emoji).length, 1) + 30 : 0);
      const value = fit(row.wert, Math.min(300, height * 0.62), room);
      const base = top + (height + value * 0.72 + label * 1.25) / 2;
      if (row.name) parts.push(write(LEFT, base - value * 0.72 - label * 0.55, fit(row.name, label, room), 600, color, row.name, 'fill-opacity="0.85"'));
      parts.push(write(LEFT - 4, base, value, 700, color, row.wert));
      if (row.emoji) parts.push(write(W - LEFT, top + height / 2 + icon * 0.36, icon, 400, color, row.emoji, 'text-anchor="end"'));
    });
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">${parts.join("")}</svg>`;
  return { svg, layers };
};

const renderLayer = async (sharp, { x, y, size, weight, fill, text, end }) => {
  const { data, info } = await sharp({
    text: {
      text: `<span foreground="${fill}" font_weight="${weight}">${xml(text)}</span>`,
      font: `${FONT}, ${size}`, rgba: true, dpi: 72, wrap: "none",
    },
  }).png().toBuffer({ resolveWithObject: true });
  const scale = Math.min(1, WIDTH / info.width);
  const [width, height] = [info.width, info.height].map((side) => Math.max(1, Math.round(side * scale)));
  const input = scale < 1 ? await sharp(data).resize(width, height).png().toBuffer() : data;
  return { input, left: Math.max(0, end ? x - width : x), top: Math.max(0, Math.round(y + size * 0.2 - height)) };
};

const loadPhoto = (sharp, file) => {
  let real;
  try { real = fs.realpathSync(file); } catch { fail("hintergrund wurde nicht gefunden."); }
  if (!IMAGE_ROOTS.some((root) => real.startsWith(root))) fail("hintergrund muss in /config/www oder /media liegen.");
  return sharp(real, { limitInputPixels: 60_000_000 }).rotate().resize(W, H, { fit: "cover" });
};

/** Ersetzt "infobild" im Nachrichteninhalt durch ein fertiges JPEG. */
const renderInfobild = async (message) => {
  const { infobild, ...rest } = message;
  const data = parse(infobild);
  const sharp = require("sharp");
  const photo = data.hintergrund ? loadPhoto(sharp, data.hintergrund) : undefined;
  const { svg, layers } = buildSvg(data, !!photo);
  let image;
  try {
    const overlays = [];
    for (const layer of layers) overlays.push(await renderLayer(sharp, layer));
    const base = Buffer.from(svg);
    image = await (photo ? photo.composite([{ input: base }, ...overlays]) : sharp(base).composite(overlays))
      .jpeg({ quality: 88 }).toBuffer();
  } catch { fail("Das Bild konnte nicht erstellt werden."); }
  const thumbnail = await sharp(image).resize(72).jpeg({ quality: 50 }).toBuffer();
  return {
    ...rest, image, mimetype: "image/jpeg", width: W, height: H,
    jpegThumbnail: thumbnail.toString("base64"),
  };
};

/** Eigene IDs prüfen, auch wenn Home Assistant eine Zahl daraus macht. */
const statusId = (value) => {
  const id = clean(value, "status_id", 64);
  if (!/^[\p{L}\p{N}_.-]+$/u.test(id)) fail("status_id darf nur Buchstaben, Ziffern und _ . - enthalten.");
  return id;
};

/** Merkt sich gesendete Beiträge unter ihrer ID, damit sie löschbar bleiben. */
class StatusStore {
  constructor(file = STORE) { this.file = file; }
  read() {
    try {
      const saved = JSON.parse(fs.readFileSync(this.file, "utf8"));
      return Object.fromEntries(Object.entries(saved).filter(
        ([name, { time }]) => Date.now() - time < (name.includes("@newsletter|") ? 30 : 1) * DAY_MS));
    } catch { return {}; }
  }
  write(entries) { fs.writeFileSync(this.file, JSON.stringify(entries), { mode: 0o600 }); }
  ids(chat) {
    return Object.keys(this.read()).filter((name) => name.startsWith(`${chat}|`)).map((name) => name.slice(chat.length + 1));
  }
  get(chat, id) { return this.read()[`${chat}|${id}`]; }
  set(chat, id, entry) { this.write({ ...this.read(), [`${chat}|${id}`]: { ...entry, time: Date.now() } }); }
  remove(chat, id) {
    const entries = this.read();
    delete entries[`${chat}|${id}`];
    this.write(entries);
  }
}

module.exports = { StatusStore, buildSvg, parse, renderInfobild, statusId };
