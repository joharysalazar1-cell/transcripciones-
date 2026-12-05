# Manual de uso

Este proyecto transcribe audios localmente en español con el binario precompilado de `whisper.cpp` y el modelo Whisper Large V3 Turbo cuantizado Q5_0. Usa FFmpeg para convertir los archivos de audio antes de procesarlos. No envía las grabaciones a un servicio de transcripción en la nube.

## Requisitos

- Windows de 64 bits.
- Python 3.12 o superior.
- `uv`.
- Conexión a internet la primera vez para instalar la dependencia y descargar el motor y el modelo.

## Instalación inicial

Abre PowerShell en la carpeta del proyecto y ejecuta:

```powershell
uv run python transcribir.py --preparar
```

Este comando instala las dependencias del proyecto y descarga el binario de `whisper.cpp`, el modelo Q5_0 y FFmpeg. El motor y el modelo se guardan localmente en `.whisper`. El programa verifica las sumas SHA-256 del binario y el modelo antes de usarlos.

## Transcribir una carpeta

Indica la ruta de la carpeta que contiene las grabaciones:

```powershell
uv run python transcribir.py "C:\ruta\a\mis audios"
```

El programa busca audios en la carpeta y sus subcarpetas. Guarda un TXT en español por archivo en una carpeta `transcripciones` dentro de la carpeta de origen. Conserva la estructura de subcarpetas y el nombre original, incluida su extensión. Por ejemplo, `reuniones\entrevista.wav` genera `transcripciones\reuniones\entrevista.wav.txt`.

## Elegir una carpeta de salida

```powershell
uv run python transcribir.py "C:\Grabaciones" --salida "D:\Resultados"
```

La ruta de salida puede ser absoluta o relativa a la carpeta desde la que ejecutas el comando.

## Opciones

- `--srt` genera subtítulos SRT con marcas de tiempo además del TXT.
- `--forzar` vuelve a transcribir todos los audios, aunque ya tengan una salida reciente.
- `--salida "RUTA"` permite elegir la carpeta donde guardar las transcripciones.
- `--preparar` instala o verifica el motor y el modelo sin iniciar un lote.

Ejemplo con salida personalizada y subtítulos:

```powershell
uv run python transcribir.py "C:\Grabaciones" --salida "D:\Resultados" --srt
```

## Formatos admitidos

WAV, MP3, M4A, M4B, AAC, FLAC, OGG, OGA, Opus, AIFF, AMR y WMA. También admite archivos MP4 y WebM con audio, usando su primera pista de audio.

## Reanudar un lote

Si repites el comando, se omiten los audios cuya salida solicitada ya existe y tiene una fecha igual o posterior a la del audio. Si un archivo falla, el programa continúa con los demás. Al terminar informa cuántos transcribió, omitió y fallaron. Puedes volver a ejecutar el mismo comando para reintentar los fallidos.

## Skill de Codex

En Codex también puedes invocar la skill instalada con una o varias carpetas:

```text
$transcribir-audios "C:\Grabaciones\Entrevistas" "D:\Audios\Encuestas"
```

Cada carpeta guarda sus resultados en su propia subcarpeta `transcripciones`. Para escoger un destino común:

```text
$transcribir-audios "C:\Grabaciones\Entrevistas" "D:\Audios\Encuestas" --salida "E:\Resultados"
```

La skill organiza cada origen en una carpeta propia bajo el destino común para evitar mezclar resultados. Mantiene un manifiesto local de los archivos procesados y omite los que reconoce en ejecuciones futuras. Añade `--forzar` únicamente cuando quieras pedir que vuelva a transcribirlos.

## Errores frecuentes

**No se encuentra `uv`.** Instala `uv` y vuelve a abrir PowerShell para que reconozca el comando.

**No se pudo descargar el motor o el modelo.** Comprueba la conexión a internet. Si la red bloquea GitHub o Hugging Face, descarga los archivos oficiales desde otra conexión y colócalos en `.whisper\descargas`. Ejecuta de nuevo `uv run python transcribir.py --preparar` para que el programa valide sus SHA-256 e instale los archivos.

**No se encuentran audios.** Comprueba la ruta, los permisos y que la carpeta contenga alguno de los formatos admitidos.

**Un archivo falla.** Revisa que tenga una pista de audio legible. El resumen final identifica los archivos que necesitan atención. El resto del lote puede completarse normalmente.

**Quieres volver a transcribir un audio.** Usa `--forzar` en el proyecto o en la skill.

## Archivos del proyecto

- `transcribir.py` contiene el procesamiento por lotes.
- `pyproject.toml` declara la dependencia de FFmpeg.
- `uv.lock` fija las versiones de dependencias.
- `.whisper` contiene los recursos locales descargados y se excluye de Git.
- `transcripciones` contiene resultados locales y se excluye de Git.
