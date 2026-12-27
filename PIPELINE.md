# Pipeline reel de Il Torontino

Il flusso segue la struttura operativa già usata in Cronisphere: dossier con fonte → script parlato → voce → video verticale e copertina → controlli su durata, audio e dimensioni → anteprima privata → revisione. Il Torontino usa un'identità visiva e una voce editoriale proprie. Il collegamento Instagram verrà aggiunto dopo la creazione del profilo.

## Tre pilot

```bash
python3 -m tools.make_reel ttc
python3 -m tools.make_reel express-entry
python3 -m tools.make_reel cittadinanza
```

Serve Python 3.10+, Pillow, ffmpeg e ffprobe. Su macOS la modalità predefinita usa la voce italiana Alice installata sul computer. Le uscite sono in `output/<pilot>/preview/`: `reel.mp4`, `cover.jpg`, `caption.txt` e `manifest.json`. `output/` è escluso da Git.

Questa modalità serve a rivedere struttura, ritmo, titoli, sottotitoli e voce. Lo sfondo è temporaneo.

Da GitHub, Instinct può avviare manualmente **Preview Il Torontino Reel**, scegliere uno dei tre pilot e scaricare l'artifact privato. Il workflow usa la voce italiana locale del runner macOS, esegue gli stessi controlli e non ha permessi di pubblicazione.

Il primo test del workflow, sul pilot TTC, è [riuscito](https://github.com/moscardino1/il-torontino/actions/runs/52126715739): l'artifact scaricato contiene video verticale 1080×1920, audio, copertina, caption e manifest.

## Export con filmati

Mettere un video pertinente per ogni frase parlata in una cartella privata, nominato `01.mp4`, `02.mp4`, ecc. Aggiungere `footage.json` con un record per scena, nello stesso ordine:

```json
[
  {"source_url": "https://esempio.it/clip-1", "license": "licenza d'uso verificata", "reviewed": true},
  {"source_url": "https://esempio.it/clip-2", "license": "licenza d'uso verificata", "reviewed": true}
]
```

I file devono essere utilizzabili per il progetto e corrispondere davvero al soggetto della scena. Il numero di record deve corrispondere al numero di segmenti nel dossier. Poi eseguire:

```bash
python3 -m tools.make_reel ttc --mode production --video-dir /percorso/ai/filmati/ttc
```

Il programma rifiuta filmati mancanti. Su un sistema senza la voce macOS, si possono fornire registrazioni già pronte con `--audio-dir` e i file `01.m4a`, `02.m4a`, ecc. L'export resta in `PRIVATE_REVIEW` finché qualcuno lo guarda e approva. Non ci sono credenziali Instagram nel programma.

## Controlli incorporati

- Fonte HTTPS e card di origine presenti.
- Segmenti parlati brevi, massimo 22 parole ciascuno.
- Output verticale 1080×1920, traccia audio presente e durata massima 60 secondi.
- Manifest con SHA-256 di video, copertina, caption e bozza originale.

Prima di usare un dossier in una nuova data, aggiornare i fatti sul sito ufficiale e cambiare `as_of`. Le verifiche automatiche controllano il file, non la verità delle notizie.
