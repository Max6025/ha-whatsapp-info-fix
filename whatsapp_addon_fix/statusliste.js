// Merkt sich alle eigenen Status-Beiträge, auch die vom Handy, und löscht sie auf einmal.
const axios = require("axios");
const fs = require("node:fs");
const path = require("node:path");
const { RequestValidationError } = require("./validation");
const { withTimeout } = require("./timeout");

const STATUS = "status@broadcast";
const KEEP_MS = 3 * 24 * 60 * 60 * 1000; // WhatsApp zeigt Beiträge 24 Stunden
const ACK_MS = 20_000;
const POST_MS = 90_000; // Senden an viele Empfänger dauert
const ANSWER_MS = 8_000; // Home Assistant wartet höchstens 10 Sekunden
const LOOKUP_SIZE = 50;
const LID = /^[1-9]\d{4,30}@lid$/;
const PHONE = /^[1-9]\d{4,14}@s\.whatsapp\.net$/;
const CIPHERTEXT = 2;
// Kein eigener Beitrag, zum Beispiel ein Herz unter einem fremden Status.
const NO_POST = new Set([
  "messageContextInfo", "senderKeyDistributionMessage", "protocolMessage", "reactionMessage",
  "encReactionMessage", "pollUpdateMessage", "keepInChatMessage", "pinInChatMessage",
  "encEventResponseMessage", "commentMessage", "encCommentMessage", "statusNotificationMessage",
]);

const user = (jid) => typeof jid === "string" ? jid.split(/[:@]/)[0] : undefined;
const bare = (jid) => typeof jid === "string" ? jid.replace(/:\d+@/, "@") : "";
const children = (node, tag) =>
  Array.isArray(node?.content) ? node.content.filter((child) => child?.tag === tag) : [];

/** Prüft das Feld alle_status_loeschen. */
const wantsDeleteAll = (jid, message) => {
  const value = message?.alle_status_loeschen;
  if (value === undefined) return false;
  if (jid !== STATUS) throw new RequestValidationError(`alle_status_loeschen geht nur mit to: ${STATUS}.`);
  if (!["true", "ja", "on"].includes(String(value).toLowerCase()) || Object.keys(message).length > 1) {
    throw new RequestValidationError("alle_status_loeschen muss true sein und allein stehen.");
  }
  return true;
};

/** Empfänger eines Status, den das eigene Handy gerade gesendet hat. */
const audienceOf = (node) => {
  if (node?.attrs?.from !== STATUS) return undefined;
  const list = children(children(node, "participants")[0], "to").map(({ attrs = {} }) => {
    const jids = [attrs.jid, attrs.peer_recipient_lid].map(bare);
    return jids.find((jid) => LID.test(jid)) || jids.find((jid) => PHONE.test(jid));
  });
  const audience = [...new Set(list.filter(Boolean))];
  return audience.length ? audience : undefined;
};

/** Liste der eigenen Beiträge je Konto, übersteht Neustarts. */
class StatusListe {
  #file;
  #owner;
  #posts;
  #audiences = new Map();

  constructor(directory) { this.#file = path.join(directory, "eigene-status.json"); }

  #load(owner) {
    if (!owner) return new Map();
    if (this.#posts && this.#owner === owner) return this.#posts;
    this.#owner = owner;
    this.#posts = new Map();
    try {
      const saved = JSON.parse(fs.readFileSync(this.#file, "utf8"));
      if (saved.owner === owner) this.#posts = new Map(Object.entries(saved.posts));
    } catch { /* noch keine Liste */ }
    return this.#posts;
  }

  #save() {
    for (const [id, { time }] of this.#posts) if (Date.now() - time > KEEP_MS) this.#posts.delete(id);
    try {
      const data = JSON.stringify({ owner: this.#owner, posts: Object.fromEntries(this.#posts) });
      fs.writeFileSync(`${this.#file}.tmp`, data, { mode: 0o600 });
      fs.renameSync(`${this.#file}.tmp`, this.#file);
    } catch (error) {
      // Nach dem Abmelden fehlt der Ordner, er wird nicht neu angelegt.
      if (error.code !== "ENOENT") console.warn("[Info-Fix] Status-Liste nicht gespeichert.");
    }
  }

  /** Die Empfänger stehen nur in der Rohnachricht, die kurz vor dem Beitrag kommt. */
  onNode(node) {
    this.noteAudience(node?.attrs?.id, audienceOf(node));
  }

  noteAudience(id, audience) {
    if (!id || !audience) return;
    this.#audiences.set(id, audience);
    if (this.#audiences.size > 200) this.#audiences.delete(this.#audiences.keys().next().value);
  }

  add(owner, id, { audience, time = Date.now() } = {}) {
    if (!owner || typeof id !== "string" || !id) return;
    const posts = this.#load(owner);
    const known = posts.get(id);
    if (known && (known.audience || !audience)) return;
    posts.set(id, { time: known?.time ?? time, ...(audience ? { audience } : {}) });
    this.#save();
  }

  remove(owner, id) {
    if (this.#load(owner).delete(id)) this.#save();
  }

  /** Nimmt eigene Beiträge auf und streicht die, die auf dem Handy gelöscht wurden. */
  onMessage(owner, message, extract, ignored) {
    const { key } = message || {};
    if (key?.remoteJid !== STATUS || key.fromMe !== true || !key.id) return;
    const content = message.message ? extract(message.message) : undefined;
    if (content?.protocolMessage) {
      const { type, key: target } = content.protocolMessage;
      this.remove(owner, key.id); // vorher vielleicht als unlesbar aufgenommen
      if ((type ?? 0) === 0 && target?.id && !ignored.has(target.id)) this.remove(owner, target.id);
      return;
    }
    const unreadable = !message.message && message.messageStubType === CIPHERTEXT;
    if (!unreadable && !Object.keys(content || {}).some((name) => !NO_POST.has(name) && content[name])) {
      this.remove(owner, key.id);
      return;
    }
    const audience = this.#audiences.get(key.id);
    const seconds = Number(message.messageTimestamp?.toNumber?.() ?? message.messageTimestamp);
    this.add(owner, key.id, { audience, time: seconds > 0 ? seconds * 1000 : Date.now() });
  }

  list(owner) {
    return [...this.#load(owner)].filter(([, { time }]) => Date.now() - time <= KEEP_MS)
      .map(([id, { audience }]) => ({ id, audience }));
  }
}

/** Wer den Status laut Datenschutz-Einstellung sieht. Nur nötig, wenn die echte Liste fehlt. */
const currentAudience = async (socket, getContacts, resolve) => {
  let lists = [];
  try {
    const reply = await socket.query({
      tag: "iq", attrs: { to: "s.whatsapp.net", type: "get", xmlns: "status" },
      content: [{ tag: "privacy", attrs: {} }],
    }, ACK_MS);
    lists = children(children(reply, "privacy")[0], "list");
  } catch (error) {
    if (Number(error?.data ?? error?.output?.statusCode) !== 404) throw error;
  }
  const chosen = lists.find(({ attrs }) => attrs?.default === "true") || lists[0];
  const named = children(chosen, "user").map(({ attrs }) => bare(attrs?.jid)).filter(Boolean);
  const contacts = await getContacts();
  const lids = new Map();
  for (const { id, fields } of contacts) {
    const lid = [id, fields.lidJid].map(bare).find((jid) => LID.test(jid));
    if (lid) for (const jid of [id, fields.pnJid]) if (jid) lids.set(bare(jid), lid);
  }
  const toLids = async (jids) => {
    const known = jids.map((jid) => LID.test(jid) ? jid : lids.get(jid) || jid);
    const open = known.filter((jid) => PHONE.test(jid));
    const found = open.length ? await resolve(open) : new Map();
    return known.map((jid) => found.get(jid) || jid).filter((jid) => LID.test(jid));
  };
  const type = chosen?.attrs?.type;
  if (type === "whitelist") return toLids(named);
  const everyone = await toLids(contacts.map(({ id }) => bare(id)));
  if (type !== "blacklist") return everyone;
  const hidden = new Set(await toLids(named));
  return everyone.filter((lid) => !hidden.has(lid));
};

/** Telefonnummern gebündelt in Kennungen auflösen. */
const resolveNumbers = (socket) => async (jids) => {
  const found = new Map();
  for (let start = 0; start < jids.length; start += LOOKUP_SIZE) {
    const results = await withTimeout(
      socket.onWhatsApp(...jids.slice(start, start + LOOKUP_SIZE)), "number check", ACK_MS);
    for (const { jid, lid } of results || []) if (typeof lid === "string") found.set(jid, lid);
  }
  return found;
};

/** Einen Beitrag löschen und auf die Bestätigung des WhatsApp-Servers warten. */
const revoke = async (socket, baileys, id, audience) => {
  const messageId = baileys.generateMessageIDV2(socket.authState.creds.me.id);
  const answer = socket.waitForMessage(messageId, POST_MS + ACK_MS);
  answer.catch(() => {});
  await withTimeout(socket.sendMessage(
    STATUS,
    { delete: { remoteJid: STATUS, fromMe: true, id } },
    { broadcast: true, statusJidList: audience, messageId }
  ), "status delete", POST_MS);
  const ack = await withTimeout(answer, "status delete confirmation", ACK_MS);
  if (ack?.attrs?.error) {
    throw Object.assign(new Error("WhatsApp hat das Löschen abgelehnt"), { data: ack.attrs.error });
  }
};

/** Alle Beiträge nacheinander löschen. onDeleted streicht jeden bestätigten aus den Listen. */
const deleteAll = async ({ socket, baileys, posts, getContacts, isCurrent, onDeleted, describe }) => {
  const me = socket.authState?.creds?.me;
  if (posts.length && !me?.lid) throw new Error("Die eigene Kennung fehlt.");
  const ownLid = `${user(me?.lid)}@lid`;
  const resolve = resolveNumbers(socket);
  let fallback;
  let deleted = 0;
  for (const { id, audience } of posts) {
    if (!isCurrent()) break;
    try {
      let targets = audience;
      if (targets) {
        const open = targets.filter((jid) => PHONE.test(jid) && user(jid) !== user(me.id));
        const found = open.length ? await resolve(open) : new Map();
        targets = targets.map((jid) => found.get(jid) || jid).filter((jid) => LID.test(jid));
      } else {
        fallback ||= currentAudience(socket, getContacts, resolve);
        targets = await fallback;
      }
      await revoke(socket, baileys, id, [...new Set([...targets, ownLid])]);
      onDeleted(id);
      deleted += 1;
    } catch (error) {
      console.warn(`[Info-Fix] Status nicht gelöscht: ${describe(error)}`);
    }
  }
  return { gefunden: posts.length, geloescht: deleted, offen: posts.length - deleted };
};

const resultText = ({ gefunden, geloescht, offen, fehler }) => {
  if (fehler) return ["WhatsApp: Status nicht gelöscht", "Das Löschen ist fehlgeschlagen. Bitte die Aktion noch einmal ausführen."];
  if (!gefunden) return ["WhatsApp: Kein Status zu löschen", "Das Add-on kennt gerade keinen eigenen Status-Beitrag."];
  if (offen) {
    return ["WhatsApp: Status nur teilweise gelöscht",
      `${geloescht} von ${gefunden} Status-Beiträgen gelöscht, ${offen} offen. Bitte die Aktion noch einmal ausführen.`];
  }
  return ["WhatsApp: Alle Status gelöscht", gefunden === 1
    ? "1 Status-Beitrag gelöscht und von WhatsApp bestätigt."
    : `${gefunden} Status-Beiträge gelöscht und von WhatsApp bestätigt.`];
};

/** Ergebnis als Benachrichtigung und als Ereignis an Home Assistant melden. */
const report = async (result, { post = axios.post, token = process.env.SUPERVISOR_TOKEN } = {}) => {
  const [title, message] = resultText(result);
  console.log(`[Info-Fix] ${message}`);
  if (!token) return;
  const send = (target, body) => post(`http://supervisor/core/api/${target}`, body, {
    headers: { Authorization: `Bearer ${token}` }, timeout: 10_000,
  });
  const sent = await Promise.allSettled([
    send("services/persistent_notification/create", { title, message, notification_id: "whatsapp_status_geloescht" }),
    send("events/whatsapp_status_geloescht", result),
  ]);
  if (sent.some(({ status }) => status === "rejected")) {
    console.warn("[Info-Fix] Bestätigung kam nicht bei Home Assistant an.");
  }
};

/** Ergebnis zurückgeben oder nach ANSWER_MS melden, dass es im Hintergrund weiterläuft. */
const answerInTime = (job, waitMs = ANSWER_MS) => {
  let timer;
  const waiting = new Promise((resolve) => {
    timer = setTimeout(() => resolve({ laeuft: true }), waitMs);
  });
  return Promise.race([job.then((result) => ({ laeuft: false, ...result })), waiting])
    .finally(() => clearTimeout(timer));
};

module.exports = {
  StatusListe, answerInTime, audienceOf, currentAudience, deleteAll, report, resolveNumbers, user, wantsDeleteAll,
};
