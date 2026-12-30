// Merkt sich alle eigenen Status-Beiträge, auch die vom Handy, löscht sie auf einmal
// und holt Löschungen nach, die ein Handy verpasst hat.
const axios = require("axios");
const fs = require("node:fs");
const path = require("node:path");
const { RequestValidationError } = require("./validation");
const { withTimeout } = require("./timeout");

const STATUS = "status@broadcast";
const HOUR_MS = 60 * 60 * 1000;
const KEEP_MS = 72 * HOUR_MS;
const GONE_MS = 26 * HOUR_MS; // WhatsApp zeigt Beiträge 24 Stunden
const MAX_POSTS = 3000;
const SAVE_MS = 300;
const RETRY_MAX = 4; // so oft geht ein Löschbefehl von selbst höchstens hinaus
const HEAL_MAX = 20;
const AGAIN_MAX = 800;
// gap: Abstand zwischen zwei Löschbefehlen für denselben Beitrag. heal: Wartezeit, nachdem
// sich ein Handy gemeldet hat. confirm: so lange wartet "alle löschen" auf die Handys.
const zeiten = { gap: 60_000, heal: 20_000, confirm: 5_000 };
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

const others = (entry, konto) => (entry.audience || []).filter((jid) => !konto.own.has(user(jid)));
/** Wer den Beitrag bekommen, das Löschen aber noch nicht bestätigt hat. */
const waiting = (entry) => (entry.da || []).filter((who) => !(entry.ok || []).includes(who));
const settled = (entry, konto) => {
  const confirmed = (entry.ok || []).length;
  return confirmed > 0 && confirmed >= (others(entry, konto).length || 1) && !waiting(entry).length;
};

/**
 * Liste der eigenen Beiträge je Konto, übersteht Neustarts. Ein gelöschter Beitrag
 * bleibt stehen, bis die Handys der Empfänger das Löschen bestätigt haben: Ist ein
 * Handy gerade nicht erreichbar, kommt die Löschung dort sonst nie an.
 */
class StatusListe {
  #file;
  #owner;
  #posts;
  #known = {};
  #audiences = new Map();
  #revokes = new Map();
  #gone = new Set();
  #rejected = new Set();
  #timer;

  constructor(directory) { this.#file = path.join(directory, "eigene-status.json"); }

  #load({ owner }) {
    if (!owner) return new Map();
    if (this.#posts && this.#owner === owner) return this.#posts;
    this.#owner = owner;
    this.#posts = new Map();
    this.#known = {};
    try {
      const saved = JSON.parse(fs.readFileSync(this.#file, "utf8"));
      if (saved.owner === owner) {
        this.#posts = new Map(Object.entries(saved.posts));
        this.#known = { ...saved.known };
      }
    } catch { /* noch keine Liste */ }
    for (const [id, entry] of this.#posts) {
      for (const revokeId of entry.r || []) this.#revokes.set(revokeId, id);
      if (entry.weg) this.#gone.add(id);
    }
    return this.#posts;
  }

  #drop(id) {
    for (const revokeId of this.#posts.get(id)?.r || []) this.#revokes.delete(revokeId);
    return this.#posts.delete(id);
  }

  #changed() {
    this.#timer ||= setTimeout(() => this.flush(), SAVE_MS);
    this.#timer.unref?.();
  }

  flush() {
    clearTimeout(this.#timer);
    this.#timer = undefined;
    if (!this.#posts) return;
    for (const [id, { time, weg }] of this.#posts) {
      if (Date.now() - time > (weg ? GONE_MS : KEEP_MS)) this.#drop(id);
    }
    while (this.#posts.size > MAX_POSTS) this.#drop(this.#posts.keys().next().value);
    while (this.#gone.size > MAX_POSTS) this.#gone.delete(this.#gone.values().next().value);
    try {
      const data = JSON.stringify({ owner: this.#owner, known: this.#known, posts: Object.fromEntries(this.#posts) });
      fs.writeFileSync(`${this.#file}.tmp`, data, { mode: 0o600 });
      fs.renameSync(`${this.#file}.tmp`, this.#file);
    } catch (error) {
      // Nach dem Abmelden fehlt der Ordner, er wird nicht neu angelegt.
      if (error.code !== "ENOENT") console.warn("[Info-Fix] Status-Liste nicht gespeichert.");
    }
  }

  /** Ob Handys den Empfang von Beiträgen (post) und von Löschungen (revoke) überhaupt melden. */
  knows(konto, what) { this.#load(konto); return this.#known[what] === true; }

  #learn(what, text) {
    if (this.#known[what]) return;
    this.#known[what] = true;
    console.log(`[Info-Fix] ${text}`);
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

  add(konto, id, { audience, time = Date.now() } = {}) {
    if (!konto.owner || typeof id !== "string" || !id) return;
    const posts = this.#load(konto);
    const known = posts.get(id);
    if (known && (known.audience || !audience)) return;
    if (!known && this.#gone.has(id)) return;
    posts.set(id, { ...known, time: known?.time ?? time, ...(audience ? { audience } : {}) });
    this.#changed();
  }

  remove(konto, id) {
    this.#load(konto);
    if (this.#drop(id)) this.#changed();
  }

  /** Vor dem Senden: Die Bestätigung des Handys kann schneller sein als die eigene Buchführung. */
  expect(konto, revokeId, id) {
    if (revokeId && this.#load(konto).has(id)) this.#revokes.set(revokeId, id);
  }

  /** Ein Löschbefehl für den Beitrag ist gesendet. Der Eintrag bleibt, bis die Handys bestätigen. */
  markRevoked(konto, id, revokeId) {
    if (!id || this.#rejected.has(revokeId)) return;
    this.#gone.add(id);
    const entry = this.#load(konto).get(id);
    if (!entry || (revokeId && entry.r?.includes(revokeId))) return;
    Object.assign(entry, { weg: entry.weg ?? Date.now(), last: Date.now(), n: (entry.n || 0) + 1 });
    if (revokeId) {
      entry.r = [...(entry.r || []), revokeId].slice(-4);
      this.#revokes.set(revokeId, id);
    }
    // Ohne fremde Empfänger gibt es niemanden, der noch bestätigen müsste.
    if (entry.audience && !others(entry, konto).length) this.#drop(id);
    this.#changed();
  }

  /** Der Server hat diesen Löschbefehl nicht angenommen: Er zählt nicht, auch wenn sein Echo noch kommt. */
  reject(konto, id, revokeId) {
    this.#rejected.add(revokeId);
    if (this.#rejected.size > 500) this.#rejected.delete(this.#rejected.values().next().value);
    this.#revokes.delete(revokeId);
    const entry = this.#load(konto).get(id);
    if (!entry?.r?.includes(revokeId)) return;
    entry.r = entry.r.filter((other) => other !== revokeId);
    entry.n -= 1;
    if (!entry.r.length) {
      for (const field of ["weg", "last", "n", "r"]) delete entry[field];
      this.#gone.delete(id);
    }
    this.#changed();
  }

  /** Ein gelöschter Beitrag darf auf Nachfrage eines Handys nicht noch einmal gesendet werden. */
  isRevoked(id) { return this.#gone.has(id); }

  /** Nimmt eigene Beiträge auf und vermerkt Löschungen, auch die vom Handy. */
  onMessage(konto, message, extract) {
    const { key } = message || {};
    if (key?.remoteJid !== STATUS || key.fromMe !== true || !key.id) return;
    const content = message.message ? extract(message.message) : undefined;
    if (content?.protocolMessage) {
      const { type, key: target } = content.protocolMessage;
      this.remove(konto, key.id); // vorher vielleicht als unlesbar aufgenommen
      if ((type ?? 0) === 0 && target?.id) this.markRevoked(konto, target.id, key.id);
      return;
    }
    const unreadable = !message.message && message.messageStubType === CIPHERTEXT;
    if (!unreadable && !Object.keys(content || {}).some((name) => !NO_POST.has(name) && content[name])) {
      this.remove(konto, key.id);
      return;
    }
    const audience = this.#audiences.get(key.id);
    const seconds = Number(message.messageTimestamp?.toNumber?.() ?? message.messageTimestamp);
    this.add(konto, key.id, { audience, time: seconds > 0 ? seconds * 1000 : Date.now() });
  }

  /**
   * Empfangs- und Lesebestätigungen der Empfänger. Liefert, wer sich gemeldet hat:
   * Dessen Handy ist erreichbar, eine verpasste Löschung lässt sich nachholen.
   */
  onReceipts(konto, updates) {
    const posts = this.#load(konto);
    const back = new Set();
    for (const { key, receipt } of Array.isArray(updates) ? updates : []) {
      const who = bare(receipt?.userJid);
      if (key?.remoteJid !== STATUS || !key.id || !who || konto.own.has(user(who))) continue;
      const revoked = this.#revokes.get(key.id);
      const entry = posts.get(revoked || key.id);
      if (!entry) continue;
      back.add(who);
      const field = revoked ? "ok" : "da";
      if (!entry[field]?.includes(who)) entry[field] = [...(entry[field] || []), who];
      if (revoked) this.#learn("revoke", "Handys der Empfänger bestätigen gelöschte Status-Beiträge.");
      else this.#learn("post", "Handys der Empfänger bestätigen neue Status-Beiträge.");
      if (entry.weg && settled(entry, konto)) this.#drop(revoked || key.id);
      this.#changed();
    }
    return [...back];
  }

  /** Gelöschte Beiträge, die bei einem dieser Empfänger noch stehen. */
  stuck(konto, users) {
    return [...this.#load(konto)].filter(([, entry]) => entry.weg && (entry.n || 0) < RETRY_MAX &&
      Date.now() - (entry.last || 0) >= zeiten.gap && waiting(entry).some((who) => users.includes(who)))
      .slice(-HEAL_MAX).map(([id, { audience }]) => ({ id, audience }));
  }

  /** offen: nie gelöscht. haengt: gelöscht, aber ein Handy hat den Beitrag noch. */
  list(konto) {
    return [...this.#load(konto)]
      .filter(([, { time, weg }]) => Date.now() - time <= (weg ? GONE_MS : KEEP_MS))
      .map(([id, entry]) => ({ id, audience: entry.audience, weg: !!entry.weg, haengt: waiting(entry).length > 0 }));
  }

  /** Ob noch ein Handy die Löschung dieses Beitrags bestätigen muss. */
  unconfirmed(konto, id) {
    const entry = this.#load(konto).get(id);
    return !!entry && waiting(entry).length > 0;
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
const revoke = async (socket, messageId, id, audience) => {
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

/** Beiträge nacheinander löschen. Liefert die IDs, die der WhatsApp-Server angenommen hat. */
const revokePosts = async ({ socket, baileys, liste, konto, posts, getContacts, isCurrent, describe, onDeleted }) => {
  const me = socket.authState?.creds?.me;
  if (posts.length && !me?.lid) throw new Error("Die eigene Kennung fehlt.");
  const ownLid = `${user(me?.lid)}@lid`;
  const resolve = resolveNumbers(socket);
  const done = new Set();
  let fallback;
  for (const { id, audience } of posts) {
    if (!isCurrent()) break;
    let revokeId;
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
      revokeId = baileys.generateMessageIDV2(me.id);
      liste.expect(konto, revokeId, id);
      await revoke(socket, revokeId, id, [...new Set([...targets, ownLid])]);
      liste.markRevoked(konto, id, revokeId);
      onDeleted?.(id);
      done.add(id);
    } catch (error) {
      if (revokeId) liste.reject(konto, id, revokeId);
      console.warn(`[Info-Fix] Status nicht gelöscht: ${describe(error)}`);
    }
  }
  return done;
};

/**
 * Alle Beiträge löschen: die noch nie gelöschten und die, deren Löschung ein Handy
 * noch nicht bestätigt hat. Wartet danach kurz auf die Handys der Empfänger.
 */
const deleteAll = async (options) => {
  const { liste, konto } = options;
  const all = liste.list(konto);
  const fresh = all.filter(({ weg }) => !weg);
  // Melden die Handys den Empfang nicht, ist jeder gelöschte Beitrag ungewiss.
  const again = all.filter(({ weg, haengt }) => weg && (haengt || !liste.knows(konto, "post")))
    .slice(-AGAIN_MAX);
  const done = await revokePosts({ ...options, posts: [...fresh, ...again] });
  const deleted = fresh.filter(({ id }) => done.has(id)).length;
  const result = {
    gefunden: fresh.length, geloescht: deleted, offen: fresh.length - deleted,
    wiederholt: again.filter(({ id }) => done.has(id)).length,
  };
  if (!done.size || !liste.knows(konto, "revoke")) return result;
  const open = () => [...done].filter((id) => liste.unconfirmed(konto, id)).length;
  for (const end = Date.now() + zeiten.confirm; open() && Date.now() < end;) {
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  return { ...result, unbestaetigt: open() };
};

const posts = (count) => count === 1 ? "1 Status-Beitrag" : `${count} Status-Beiträge`;

const resultText = ({ gefunden, geloescht, offen, wiederholt = 0, unbestaetigt, fehler }) => {
  if (fehler) return ["WhatsApp: Status nicht gelöscht", "Das Löschen ist fehlgeschlagen. Bitte die Aktion noch einmal ausführen."];
  if (!gefunden && !wiederholt) return ["WhatsApp: Kein Status zu löschen", "Das Add-on kennt gerade keinen eigenen Status-Beitrag."];
  const parts = [];
  if (gefunden) {
    parts.push(offen
      ? `${geloescht} von ${posts(gefunden)}n gelöscht, ${offen} offen. Bitte die Aktion noch einmal ausführen.`.replace("Beitragn", "Beiträgen")
      : `${posts(gefunden)} gelöscht.`);
  }
  if (wiederholt) parts.push(`Bei ${posts(wiederholt).replace("Beiträge", "Beiträgen")} das Löschen wiederholt, weil es noch nicht überall angekommen war.`);
  if (unbestaetigt === 0) parts.push("Die Handys der Empfänger haben es bestätigt.");
  else if (unbestaetigt) {
    parts.push(`Bei ${unbestaetigt} fehlt noch die Bestätigung vom Handy eines Empfängers. Das Add-on wiederholt das Löschen, sobald das Handy wieder erreichbar ist.`);
  } else if (!offen) parts.push("WhatsApp hat es angenommen.");
  const title = offen || unbestaetigt ? "WhatsApp: Status noch nicht überall gelöscht" : "WhatsApp: Alle Status gelöscht";
  return [title, parts.join(" ")];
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
  StatusListe, answerInTime, audienceOf, currentAudience, deleteAll, report, resolveNumbers, resultText,
  revokePosts, user, wantsDeleteAll, zeiten,
};
