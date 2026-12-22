// Baileys 6.7.23 addresses status stories to phone numbers only. Use LIDs when
// the audience consists of LIDs, and never encrypt for the sending device.
const fs = require("node:fs");

const file = process.argv[2];
const original =
  "const jid = jidEncode(user, groupData?.addressingMode === 'lid' ? 'lid' : 's.whatsapp.net', device);";
const patched = `const statusLid = isStatus && !!statusJidList?.length && statusJidList.every(item => item.endsWith('@lid'));
                    if (statusLid && user === authState.creds.me?.lid?.split(/[:@]/)[0] && (device || 0) === (jidDecode(meId).device || 0)) {
                        continue;
                    }
                    const jid = jidEncode(user, statusLid || groupData?.addressingMode === 'lid' ? 'lid' : 's.whatsapp.net', device);`;

const source = fs.readFileSync(file, "utf8");
if (source.split(original).length !== 2) {
  throw new Error("Baileys passt nicht zum Patch.");
}
fs.writeFileSync(file, source.replace(original, () => patched));
console.log("Baileys-Patch angewendet.");
