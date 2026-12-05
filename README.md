# Transcripción de audios en español

Consulta el [manual de instalación y uso](MANUAL.md).

Proyecto para Windows x64 con Python 3.12 o superior y [uv](https://docs.astral.sh/uv/getting-started/installation/). Usa el binario precompilado de [whisper.cpp v1.8.2](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.8.2) en CPU y el modelo [Whisper Large V3 Turbo Q5_0](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-large-v3-turbo-q5_0.bin), cuantizado a 5 bits.

## Uso

Desde la carpeta del proyecto, indica la carpeta que contiene los audios:

```powershell
uv run python transcribir.py "C:\ruta\a\mis audios"
```

El primer uso necesita conexión a internet para instalar FFmpeg y descargar el binario y el modelo (unos 574 MB para el modelo). El programa verifica el SHA-256 del binario y el modelo antes de guardarlos en `.whisper`. Las transcripciones se procesan localmente y, con las dependencias instaladas, puedes ejecutar el comando con `uv run --offline`.

Si la descarga automática falla, guarda el [ZIP oficial para Windows x64](https://github.com/ggml-org/whisper.cpp/releases/download/v1.8.2/whisper-bin-x64.zip) y el [modelo Q5_0](https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin?download=true) en `.whisper/descargas` y ejecuta el mismo comando. El programa verifica sus sumas antes de instalarlos.

El programa busca audios en las subcarpetas y guarda un TXT por archivo en `transcripciones`, dentro de la carpeta indicada. Conserva la estructura de subcarpetas y la extensión de origen en el nombre. Por ejemplo, `reuniones/audio.m4a` genera `transcripciones/reuniones/audio.m4a.txt`.

Admite WAV, MP3, M4A, M4B, AAC, FLAC, OGG, OGA, Opus, AIFF, AMR y WMA, además de la primera pista de audio de archivos MP4 y WebM. Si un archivo falla, el lote sigue y el resumen incluye los fallos. Si repites el comando, se omiten los audios cuyas salidas solicitadas ya existen y tienen una fecha igual o posterior a la del original.

| Opción | Efecto |
| --- | --- |
| `--srt` | Genera subtítulos SRT además del TXT. |
| `--salida "C:\ruta\a\destino"` | Guarda los resultados en otra carpeta. |
| `--forzar` | Vuelve a transcribir todos los audios del lote. |
| `--preparar` | Descarga el binario y el modelo. Puede usarse sin indicar una carpeta. |

El código de salida es `0` si el lote se completó, `1` si hubo un error y `130` si se interrumpió con Ctrl+C.
