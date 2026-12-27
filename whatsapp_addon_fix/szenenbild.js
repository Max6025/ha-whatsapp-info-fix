// Erzeugt das Szenenbild (1080 x 1920): verschneite 3D-Hütte mit der Temperatur
// als Eiszahl. Szene und Zahlen sind vorgerendert und liegen im Ordner szene.
// Unabhängig von infobild.js, auch die Schrift wird nicht im System installiert.
const fs = require("node:fs");
const path = require("node:path");
const { RequestValidationError } = require("./validation");

const W = 1080;
const H = 1920;
const WIDTH = 920;
const DIR = path.join(__dirname, "szene");
const MIN = -30;
const MAX = 45;
const ZAHL_TOP = 415; // Oberkante der freigestellten Zahlen
const FIELDS = ["temperatur", "titel", "untertitel"];
const TITEL = { schrift: "titel", size: 92, y: 1568, spacing: -3, fill: "#ffffff" };
const UNTERTITEL = { schrift: "untertitel", size: 42, y: 1632, spacing: 0, fill: "#dfe0ff" };

const fail = (text) => { throw new RequestValidationError(`szenenbild: ${text}`); };
const segments = (text) => [...new Intl.Segmenter("de", { granularity: "grapheme" }).segment(text)].map((s) => s.segment);
const isEmoji = (text) => /\p{Extended_Pictographic}|\p{Regional_Indicator}|\u20e3/u.test(text);

let fonts;
const font = (name) => {
  fonts ||= JSON.parse(fs.readFileSync(path.join(DIR, "schrift.json"), "utf8"));
  return fonts[name];
};

const clean = (value, field, max) => {
  if (value === undefined || value === null) return "";
  if (!["string", "number"].includes(typeof value)) fail(`${field} muss Text sein.`);
  const text = String(value).normalize("NFC").replace(/[\s\u0000-\u001f]+/g, " ").trim();
  if ([...text].length > max) fail(`${field} darf höchstens ${max} Zeichen haben.`);
  return text;
};

/** Nimmt -3.4, "-3,4" und "−3,4 °C" an und rundet auf ganze Grad. */
const parseTemperature = (value) => {
  const match = clean(value, "temperatur", 20).replace(/\u2212/g, "-")
    .match(/^([+-]?\d+(?:[.,]\d+)?)\s*(?:°\s*C?|C)?$/i);
  if (!match) fail("temperatur muss eine Zahl sein.");
  const exact = Number(match[1].replace(",", "."));
  const rounded = Math.sign(exact) * Math.round(Math.abs(exact)) || 0;
  if (rounded < MIN || rounded > MAX) fail(`temperatur muss zwischen ${MIN} und ${MAX} liegen.`);
  return rounded;
};

/** Setzt eine Zeile mittig aus Schriftumrissen, Emojis kommen als eigene Ebene. */
const layout = (text, field, { schrift, size, y, spacing, fill }) => {
  if (!text) return { paths: "", emojis: [] };
  const { einheit, zeichen, abstand } = font(schrift);
  let x = 0;
  let previous;
  const items = segments(text).map((segment) => {
    const glyph = Object.hasOwn(zeichen, segment) ? zeichen[segment] : undefined;
    if (!glyph && !isEmoji(segment)) fail(`${field} enthält ein Zeichen, das nicht darstellbar ist: ${segment}`);
    if (glyph && previous?.[2] !== undefined) x += abstand[previous[2]][segment] || 0;
    const item = { segment, glyph, x };
    x += (glyph ? glyph[0] : einheit * 1.2) + (spacing * einheit) / size;
    previous = glyph;
    return item;
  });
  const length = x - (spacing * einheit) / size;
  const scale = Math.min(size / einheit, WIDTH / length);
  const left = (W - length * scale) / 2;
  const paths = items.filter(({ glyph }) => glyph?.[1]).map(({ glyph, x: at }) =>
    `<path transform="translate(${(left + at * scale).toFixed(2)} ${y}) scale(${scale.toFixed(5)} ${(-scale).toFixed(5)})" d="${glyph[1]}"/>`);
  const em = einheit * scale;
  return {
    paths: `<g fill="${fill}">${paths.join("")}</g>`,
    emojis: items.filter(({ glyph }) => !glyph).map(({ segment, x: at }) => ({
      segment, side: Math.round(em * 1.1), left: Math.round(left + at * scale + em * 0.05), top: Math.round(y - em * 0.9),
    })),
  };
};

const renderEmoji = async (sharp, { segment, side, left, top }) => ({
  input: await sharp({ text: { text: segment, font: "Noto Color Emoji 96", rgba: true, dpi: 72 } })
    .resize(side, side, { fit: "contain", background: { r: 0, g: 0, b: 0, alpha: 0 } }).png().toBuffer(),
  left, top,
});

/** Ersetzt "szenenbild" im Nachrichteninhalt durch ein fertiges JPEG. */
const renderSzenenbild = async (message) => {
  const { szenenbild, ...rest } = message;
  if (!szenenbild || typeof szenenbild !== "object" || Array.isArray(szenenbild)) fail("Angaben fehlen.");
  if (rest.image !== undefined || rest.infobild !== undefined) fail("geht nicht zusammen mit infobild oder image.");
  const unknown = Object.keys(szenenbild).find((name) => !FIELDS.includes(name));
  if (unknown) fail(`Das Feld ${unknown.slice(0, 40)} gibt es nicht.`);
  const temperature = parseTemperature(szenenbild.temperatur);
  const lines = [
    layout(clean(szenenbild.titel, "titel", 40), "titel", TITEL),
    layout(clean(szenenbild.untertitel, "untertitel", 60), "untertitel", UNTERTITEL),
  ];
  const sharp = require("sharp");
  let image;
  let thumbnail;
  try {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">${lines.map(({ paths }) => paths).join("")}</svg>`;
    const emojis = await Promise.all(lines.flatMap(({ emojis: list }) => list).map((emoji) => renderEmoji(sharp, emoji)));
    image = await sharp(path.join(DIR, "grund.webp")).composite([
      { input: path.join(DIR, `${temperature}.webp`), left: 0, top: ZAHL_TOP },
      { input: Buffer.from(svg) },
      ...emojis,
    ]).jpeg({ quality: 92 }).toBuffer();
    thumbnail = await sharp(image).resize(72).jpeg({ quality: 50 }).toBuffer();
  } catch { fail("Das Bild konnte nicht erstellt werden."); }
  return {
    ...rest, image, mimetype: "image/jpeg", width: W, height: H,
    jpegThumbnail: thumbnail.toString("base64"),
  };
};

module.exports = { parseTemperature, renderSzenenbild };
