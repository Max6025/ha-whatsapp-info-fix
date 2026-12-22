// Sendet Beiträge in WhatsApp-Kanäle. Baileys 6.7.23 lässt bei Kanalbildern den
// Medientyp, den Kanal-Upload und die Upload-Kennung weg, deshalb geschieht das hier.
const fs = require("node:fs");
const axios = require("axios");
const { RequestValidationError } = require("./validation");

const CHANNEL_JID = /^\d{5,30}@newsletter$/;
const CHANNEL_LINK = /^(?:https?:\/\/)?(?:www\.)?whatsapp\.com\/channel\/([A-Za-z0-9_-]{10,64})\/?(?:\?.*)?$/;
const ACK_TIMEOUT_MS = 20_000;
const UPLOAD_TIMEOUT_MS = 60_000;
const KINDS = ["text", "image", "video", "audio", "sticker"];
const UPLOAD_PATHS = {
  image: "/newsletter/newsletter-image", video: "/newsletter/newsletter-video",
  gif: "/newsletter/newsletter-gif", audio: "/newsletter/newsletter-audio",
  ptt: "/newsletter/newsletter-ptt", sticker: "/newsletter/newsletter-sticker",
};

const refuse = (text) => {
  console.warn(`[Info-Fix] Kanal: ${text}`);
  throw new RequestValidationError(`Kanal: ${text}`);
};
const isChannelTarget = (value) =>
  typeof value === "string" && (CHANNEL_JID.test(value) || CHANNEL_LINK.test(value));

/** Findet die Kanal-ID und prüft, ob das Konto dort schreiben darf. */
const resolveChannel = async (socket, target, cache) => {
  if (cache.has(target)) return cache.get(target);
  let jid = target;
  if (!CHANNEL_JID.test(target)) {
    const found = await socket.newsletterMetadata("invite", target.match(CHANNEL_LINK)[1]);
    jid = found?.id;
    if (!CHANNEL_JID.test(jid || "")) refuse("Der Kanal-Link wurde nicht gefunden.");
  }
  const role = String((await socket.newsletterMetadata("jid", jid))?.viewer_metadata?.role || "").toUpperCase();
  if (role === "SUBSCRIBER" || role === "GUEST") {
    refuse("Das verbundene Konto ist dort weder Inhaber noch Admin.");
  }
  cache.set(target, jid);
  console.log("[Info-Fix] Kanal gefunden, Schreibrecht geprüft.");
  return jid;
};

const mediaKind = (content) =>
  content.video ? (content.gifPlayback ? "gif" : "video")
    : content.audio ? (content.ptt ? "ptt" : "audio")
      : content.image ? "image" : content.sticker ? "sticker" : undefined;

/** Lädt Medien unverschlüsselt hoch, so verlangt es WhatsApp bei Kanälen. */
const createUpload = (socket, kind, result) => async (file, { fileEncSha256B64 }) => {
  const token = encodeURIComponent(
    fileEncSha256B64.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")
  );
  const thumb = kind === "image" || kind === "video" ? "&server_thumb_gen=1" : "";
  let status;
  for (const fresh of [false, true]) {
    const { hosts, auth } = await socket.refreshMediaConn(fresh);
    for (const { hostname } of hosts) {
      try {
        const { data } = await axios.post(
          `https://${hostname}${UPLOAD_PATHS[kind]}/${token}?auth=${encodeURIComponent(auth)}&token=${token}${thumb}`,
          fs.createReadStream(file),
          {
            headers: { "Content-Type": "application/octet-stream", Origin: "https://web.whatsapp.com" },
            maxRedirects: 0, maxBodyLength: Infinity, timeout: UPLOAD_TIMEOUT_MS, responseType: "json",
          }
        );
        if (data?.url || data?.direct_path) {
          Object.assign(result, { handle: data.handle, thumbnail: data.thumbnail_info });
          return { mediaUrl: data.url, directPath: data.direct_path };
        }
      } catch (error) {
        status = error?.response?.status;
      }
    }
  }
  throw Object.assign(new Error("Kanal-Upload fehlgeschlagen"), { data: status });
};

const publish = async (socket, attrs, plaintext) => {
  const ack = await socket.query(
    { tag: "message", attrs, content: [plaintext] }, ACK_TIMEOUT_MS
  );
  if (ack?.attrs?.error) {
    throw Object.assign(new Error("WhatsApp hat den Kanalbeitrag abgelehnt"), { data: ack.attrs.error });
  }
  return ack?.attrs?.server_id;
};

const sendToChannel = async (socket, baileys, jid, content) => {
  const kinds = KINDS.filter((name) => content?.[name] !== undefined);
  if (kinds.length !== 1 || content.edit) refuse("Möglich sind Text, Bild, Video, Audio und Sticker.");
  const kind = mediaKind(content);
  const upload = {};
  const full = await baileys.generateWAMessage(jid, content, {
    userJid: socket.authState.creds.me.id,
    upload: createUpload(socket, kind, upload),
  });
  const { message } = full;
  if (upload.thumbnail?.thumbnail_direct_path && upload.thumbnail.thumbnail_sha256) {
    const media = message.imageMessage || message.videoMessage;
    if (media) {
      media.thumbnailDirectPath = upload.thumbnail.thumbnail_direct_path;
      media.thumbnailSha256 = Buffer.from(upload.thumbnail.thumbnail_sha256, "base64");
    }
  }
  const id = full.key.id;
  const serverId = await publish(
    socket,
    { to: jid, id, type: kind ? "media" : "text", ...(upload.handle ? { media_id: upload.handle } : {}) },
    {
      tag: "plaintext",
      attrs: kind ? { mediatype: kind } : {},
      content: Buffer.from(baileys.proto.Message.encode(message).finish()),
    }
  );
  console.log("[Info-Fix] Kanalbeitrag gesendet.");
  return {
    key: { remoteJid: jid, fromMe: true, id, ...(serverId ? { server_id: serverId } : {}) },
    message, messageTimestamp: String(full.messageTimestamp), status: "SERVER_ACK",
  };
};

const deleteFromChannel = (socket, jid, key) =>
  publish(socket, { to: jid, id: key.id, type: "text", edit: "8" }, { tag: "plaintext", attrs: {} });

module.exports = { deleteFromChannel, isChannelTarget, resolveChannel, sendToChannel };
