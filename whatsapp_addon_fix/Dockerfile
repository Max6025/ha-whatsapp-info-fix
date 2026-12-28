FROM ghcr.io/moryoav/whatsapp-addon:3.5.1
ARG BUILD_ARCH
ARG BUILD_VERSION
LABEL io.hass.arch="${BUILD_ARCH}" io.hass.type="app" io.hass.version="${BUILD_VERSION}"
RUN apk add --no-cache fontconfig font-barlow font-noto-emoji
COPY whatsapp.js infobild.js kanal.js statusliste.js szenenbild.js /app/base/
COPY szene /app/base/szene/
COPY patch-baileys.js /tmp/patch-baileys.js
RUN node /tmp/patch-baileys.js /app/base/node_modules/@whiskeysockets/baileys/lib/Socket/messages-send.js \
    && rm /tmp/patch-baileys.js
