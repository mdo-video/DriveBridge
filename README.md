# DriveBridge — 0.1 Alpha

Ricevitore Android Auto sperimentale per tablet Android 8 (API 26) e successivi. Non è un launcher automobilistico. Basato su [Open Headunit 4.1.0](https://github.com/andreknieriem/open-headunit/commit/5bc893a9c2abf39511f390d49fc55606024761f1), AGPL-3.0. Non affiliato a Google.

## Build
Il workflow recupera il codice al commit indicato, conserva licenza e attribuzioni, applica l'identità separata `it.mdovideo.drivebridge` e compila la variante GitHub debug. APK e sorgente modificato corrispondente sono artifact di Actions. Non distribuire l'APK senza rendere disponibile il sorgente corrispondente e gli avvisi di licenza. La firma debug può variare tra build.

## Collaudo iniziale (auto ferma)
1. Installare su Xiaomi Pad 5; mantenere Open Headunit come riferimento e disabilitarne l'avvio automatico per evitare conflitti.
2. Collegare Xiaomi 15 Ultra via USB: verificare mappa, touch, audio, disconnessione e riconnessione per tre cicli.
3. Provare wireless Native con Wi-Fi Direct, poi hotspot del ricevitore. Esportare i log rimuovendo dati personali prima di condividerli.
4. Ripetere su Android 8 quando disponibile, preferendo H.264/720p se il decoder lo consente.

## Roadmap
- 0.1: build separata e verifica USB.
- 0.2: diagnosi wireless e riconnessione.
- 0.3: gestione alimentazione/standby.
- 0.4: UI Material 3 dedicata.
- 0.5: ottimizzazione tablet datati.

## Limiti
Il motore e la grafica originale restano invariati nella prima alpha, salvo nome e identità dell'app. Il minSdk non garantisce compatibilità hardware. Wireless, convivenza con l'app originale e installazione reale non ancora verificati. Non usare durante la guida finché il ricevitore non è stabile.
