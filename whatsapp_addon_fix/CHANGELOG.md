# Änderungen

## 3.5.1-info1

Grundlage: Add-on „WhatsApp“ 3.5.1 von
[moryoav/ha-addons](https://github.com/moryoav/ha-addons/tree/v3.5.1)
(Apache License 2.0).

- `whatsapp.set_status` setzt den Info-Text im Profil über die neue
  WhatsApp-Abfrage `xwa2_update_text_status`.
- Lehnt WhatsApp die Änderung ab, meldet die Aktion einen Fehler.
- Eigener Name und Slug, damit das Add-on neben dem Original installiert sein
  kann. Beide dürfen nicht gleichzeitig laufen.
- Das Image baut auf dem fertigen Image des Originals auf.

Frühere Änderungen stehen im
[Änderungsprotokoll des Originals](https://github.com/moryoav/ha-addons/blob/v3.5.1/whatsapp_addon/CHANGELOG.md).
