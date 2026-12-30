# Pipeline reel de Il Torontino

I video v2 forniti da Instinct sono stati il riferimento visivo; non sono più nel repo. Il renderer usa il logo vero, i colori campionati dal suo PNG, il carattere condensato, riprese nitide, titoli italiani brevi con parole verdi, sottotitoli inglesi e la voce femminile italiana `it-IT-IsabellaNeural` di Edge TTS.

## Produrre il pilot TTC

```bash
python3 -m pip install -r requirements.txt
python3 -m tools.make_reel ttc
```

Servono Python 3.10+, ffmpeg e ffprobe. L'input editoriale è `pilots/ttc-reel.json`. Le clip e le attribuzioni sono in `assets/footage/`. L'output privato è `output/ttc/v4/`: `reel.mp4`, `cover.jpg`, `caption.txt`, `manifest.json`. Il render misura durata, tracce e dimensioni; il manifest registra gli hash dei media sorgente. Edge TTS riceve solo il testo parlato delle scene per sintetizzare Isabella. L'audio viene riutilizzato nei render successivi se voce e testo non cambiano. La base musicale viene scelta casualmente tra i brani abbastanza lunghi mappati in `ideas/music_posts/nautico.json`; il file `Nautico-excerpts.mp3` contiene gli ultimi nove brani della raccolta originale. Il titolo e l'offset scelti sono salvati nel manifest e il credito musicale nella caption.

## Riferimenti Instinct

```bash
python3 -m tools.make_reel cittadinanza
python3 -m tools.make_reel express-entry
```

Questi comandi copiano senza ricodifica i video v2 forniti dall'utente in `output/<pilot>/v2-reference/`. Mantengono i due pilot approvati come benchmark; non rigenerano il loro montaggio. Per una revisione di quelle storie servono i singoli filmati sorgente o una nuova scaletta nel formato del dossier TTC.

## GitHub Actions

**Actions → Preview Il Torontino Reel → Run workflow** produce un artifact privato. `ttc` crea una nuova anteprima con Isabella; gli altri due input consegnano la copia esatta dei v2 di Instinct. Il workflow ha solo il permesso `contents: read`; non ha un token Instagram né un'azione di pubblicazione. La pagina Il Torontino è ancora in costruzione con Instinct.

## Controlli editoriali

I dati del pilot TTC sono legati alla [pagina ufficiale TTC](https://www.ttc.ca/riding-the-ttc/Updates/TTC-monthly-fare-capping). Prima di ogni pubblicazione verificare di nuovo fonte, data, testo italiano, traduzione inglese, clip, licenza e crediti. Le verifiche automatiche del renderer controllano il file, non i fatti della notizia.

## Voice

`it-IT-IsabellaNeural` is the fixed voice for Il Torontino. Settled on December 30, 2026: every reel published so far uses her and he keeps approving them. Do not propose alternatives, auditions or re-recording unless he raises it himself. `tools.make_reel` refuses any pilot whose voice field is anything else.

## Caption rules

Every reel caption ends with one compact line of hashtags, never a wall: `toronto`, `gta` and `torontolife` first, then up to three topic tags for the story (for example `ttc`, `capodanno`, `cittadinanza`). Six tags maximum.

The tags live in the pilot dossier under `hashtags`, and `tools.make_reel` builds the line itself: it prepends the three local tags, refuses anything that is not a single lowercase word, caps the line at six and refuses a pilot that supplies no topic tag. The caption body also names the city, the neighbourhood or the operator plainly, so the text itself carries the search terms.

## Recap slide

Every multi-item roundup reel carries a recap table slide before the endcard: one row per item with the name, where it is, and when plus the price, so a viewer can screenshot and save it. It stays on screen about five seconds, has no narration, and lets the music carry it.

The pilot sets `roundup: true` and includes a scene of type `recap` with `rows` (`name`, `where`, `when_price`), an optional `footer` for a cross-cutting tip, and an optional `duration` (default 4.5 seconds). `tools.make_reel` renders the slide in the page's own type: logo, a `RIEPILOGO` strip, rows separated by hairlines, the handle at the bottom. It refuses a roundup pilot that has no recap scene, and a slide outside two to five rows.
