// Erzeugt das Szenenbild (1080 x 1920): 3D-Hütte oder Auto mit der Temperatur als
// schwebender Zahl, je Wetter und Tageszeit. Szenen und Zahlen sind vorgerendert
// und liegen im Ordner szene, ohne weitere Angaben gilt die Hütte in der Schneenacht.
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
const WETTER_LINKS = 80; // Lage der Zahlen und Vordergründe im Ordner wetter
const WETTER_TOP = 410;
const FIELDS = ["temperatur", "titel", "untertitel", "motiv", "wetter", "tageszeit", "boden", "nachkommastellen"];
// Eigene Namen und die Wetterzustände von Home Assistant.
const WETTER = {
  klar: ["klar", "sonne", "sonnig", "sunny", "clear", "clear-night"],
  wolkig: ["wolkig", "teilweise bewölkt", "leicht bewölkt", "heiter", "partlycloudy"],
  bedeckt: ["bedeckt", "bewölkt", "wolken", "cloudy", "exceptional"],
  regen: ["regen", "regnerisch", "rainy"],
  starkregen: ["starkregen", "pouring"],
  gewitter: ["gewitter", "lightning", "lightning-rainy"],
  schnee: ["schnee", "schneefall", "snowy"],
  schneeregen: ["schneeregen", "snowy-rainy"],
  hagel: ["hagel", "hail"],
  nebel: ["nebel", "neblig", "fog"],
  wind: ["wind", "windig", "sturm", "windy", "windy-variant"],
};
const TAGESZEIT = { tag: ["tag", "hell", "day", "above_horizon"], nacht: ["nacht", "dunkel", "night", "below_horizon"] };
const MOTIV = { haus: ["haus", "hütte", "huette"], auto: ["auto", "206"] };
const BODEN = { gruen: ["grün", "gruen", "wiese"], schnee: ["schnee"], auto: ["auto", "automatisch"] };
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
const parseTemperature = (value, places = 0) => {
  const match = clean(value, "temperatur", 20).replace(/\u2212/g, "-")
    .match(/^([+-]?\d+(?:[.,]\d+)?)\s*(?:°\s*C?|C)?$/i);
  if (!match) fail("temperatur muss eine Zahl sein.");
  const [, whole, fraction = ""] = match[1].replace(",", ".").match(/^[+-]?(\d+)(?:\.(\d+))?$/);
  // Kaufmännisch aus den Ziffern gerundet, damit 1,005 nicht am Gleitkomma scheitert.
  const digits = Number(whole + fraction.slice(0, places).padEnd(places, "0")) + (Number(fraction[places] || 0) >= 5 ? 1 : 0);
  const rounded = (match[1].startsWith("-") ? -digits : digits) / 10 ** places || 0;
  if (Math.trunc(rounded) < MIN || Math.trunc(rounded) > MAX) fail(`temperatur muss zwischen ${MIN} und ${MAX} liegen.`);
  return rounded;
};

const choose = (value, field, table) => {
  const text = clean(value, field, 40).toLowerCase();
  if (!text) return undefined;
  const found = Object.keys(table).find((name) => table[name].includes(text));
  if (!found) fail(`${field} kennt „${text}“ nicht. Möglich: ${Object.keys(table).join(", ")}.`);
  return found;
};

/** Wählt die Szene. Schnee liegt bei Schneewetter und bei 0 Grad oder weniger. */
const chooseScene = (input, temperature) => {
  const weather = choose(input.wetter, "wetter", WETTER);
  const night = clean(input.wetter, "wetter", 40).toLowerCase() === "clear-night";
  const wetter = weather || "schnee";
  const ground = choose(input.boden, "boden", BODEN) || "auto";
  const snow = wetter === "schnee" || ground === "schnee" ||
    (ground === "auto" && (wetter === "schneeregen" || temperature <= 0));
  return {
    motiv: choose(input.motiv, "motiv", MOTIV) || "haus",
    zeit: choose(input.tageszeit, "tageszeit", TAGESZEIT) || (weather && !night ? "tag" : "nacht"),
    wetter,
    boden: snow ? "schnee" : "gruen",
  };
};

const choosePlaces = (value) => {
  const text = clean(value, "nachkommastellen", 5);
  if (!["", "0", "1", "2"].includes(text)) fail("nachkommastellen kann 0, 1 oder 2 sein.");
  return Number(text || 0);
};

let numerals;
/** Setzt eine Kommazahl aus einzelnen 3D-Zeichen an ihre perspektivische Lage. */
const decimalLayers = async (sharp, temperature, places, zeit) => {
  numerals ||= JSON.parse(fs.readFileSync(path.join(DIR, "ziffern.json"), "utf8"));
  const { groesse, mitte, luft, x0, schritt, lage: [a, b, c, d, e], breiten, bilder } = numerals;
  const point = (x) => [(a * x + b) / (e * x + 1), (c * x + d) / (e * x + 1)];
  const signs = [...temperature.toFixed(places).replace(".", ",").replace("-", "\u2212"), "°"];
  const space = (sign) => (sign === "," ? luft : 0); // etwas Luft links und rechts vom Komma
  let x = mitte - signs.reduce((sum, sign) => sum + breiten[sign] + 2 * space(sign), 0) * groesse / 2;
  const layers = await Promise.all(signs.map(async (sign) => {
    const at = x + space(sign) * groesse;
    x = at + (breiten[sign] + space(sign)) * groesse;
    const near = (slot) => Math.abs(x0 + Number(slot) * schritt - at);
    const slot = Object.keys(bilder[sign]).reduce((best, next) => (near(next) < near(best) ? next : best));
    const [strip, left, top, width, height] = bilder[sign][slot];
    const [fromX, fromY] = point(x0 + Number(slot) * schritt);
    const [toX, toY] = point(at);
    return {
      input: await sharp(path.join(DIR, "wetter", `${zeit}_z${strip}.webp`))
        .extract({ left, top: top - numerals.oben, width, height }).png().toBuffer(),
      left: Math.round(left + toX - fromX), top: Math.round(top + toY - fromY),
    };
  }));
  return layers.reverse(); // Die Kamera steht links: linke Zeichen verdecken rechte.
};

/** Hintergrund und Ebenen: Zahl, davor bei Wetterszenen Bäume und Niederschlag. */
const sceneFiles = ({ motiv, zeit, wetter, boden }, temperature, decimals) => {
  const name = `${motiv}_${zeit}_${wetter}_${boden}`;
  if (decimals) {
    return {
      ground: path.join(DIR, name === "haus_nacht_schnee_schnee" ? "grund.webp" : `wetter/${name}.webp`),
      layers: [...decimals, { input: path.join(DIR, "wetter", `${name}_v.webp`), left: WETTER_LINKS, top: WETTER_TOP }],
    };
  }
  if (name === "haus_nacht_schnee_schnee") {
    return {
      ground: path.join(DIR, "grund.webp"),
      layers: [{ input: path.join(DIR, `${temperature}.webp`), left: 0, top: ZAHL_TOP }],
    };
  }
  const file = (part) => path.join(DIR, "wetter", `${part}.webp`);
  return {
    ground: file(name),
    layers: [`${zeit}_${temperature}`, `${name}_v`].map((part) => ({ input: file(part), left: WETTER_LINKS, top: WETTER_TOP })),
  };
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
  const places = choosePlaces(szenenbild.nachkommastellen);
  const temperature = parseTemperature(szenenbild.temperatur, places);
  const scene = chooseScene(szenenbild, temperature);
  const lines = [
    layout(clean(szenenbild.titel, "titel", 40), "titel", TITEL),
    layout(clean(szenenbild.untertitel, "untertitel", 60), "untertitel",
      scene.zeit === "tag" ? { ...UNTERTITEL, fill: "#ffffff" } : UNTERTITEL),
  ];
  const sharp = require("sharp");
  let image;
  let thumbnail;
  try {
    const { ground, layers } = sceneFiles(scene, temperature, places ? await decimalLayers(sharp, temperature, places, scene.zeit) : undefined);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">${lines.map(({ paths }) => paths).join("")}</svg>`;
    const emojis = await Promise.all(lines.flatMap(({ emojis: list }) => list).map((emoji) => renderEmoji(sharp, emoji)));
    image = await sharp(ground).composite([
      ...layers,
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

module.exports = { WETTER, chooseScene, parseTemperature, renderSzenenbild };
