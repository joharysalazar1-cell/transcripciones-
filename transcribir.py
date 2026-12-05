"""Transcribe carpetas de audio en español con un whisper.cpp precompilado."""

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parent
RUNTIME = PROJECT / ".whisper"
VERSION = "v1.8.2"
WINDOWS_BUILD = "whisper-bin-x64.zip"
BINARY_DIR = RUNTIME / f"whisper-{VERSION}"
MODEL_NAME = "ggml-large-v3-turbo-q5_0.bin"
MODEL = RUNTIME / MODEL_NAME
MODEL_REVISION = "5359861c739e955e79d9a303bcbc70fb988958b1"
MODEL_URL = f"https://huggingface.co/ggerganov/whisper.cpp/resolve/{MODEL_REVISION}/{MODEL_NAME}"
MODEL_SHA256 = "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2"
BINARY_SHA256 = "b1514ebc099765e39fa37eb780b92a140a94c86bb0b3b3d98226b38825979732"
AUDIO_EXTENSIONS = {
    ".aac", ".aif", ".aiff", ".amr", ".flac", ".m4a", ".m4b", ".mp3",
    ".mp4", ".oga", ".ogg", ".opus", ".wav", ".webm", ".wma",
}


def acquire(url: str, destination: Path, expected_sha256: str) -> None:
    local = RUNTIME / "descargas" / destination.name
    if local.is_file():
        print(f"Verificando la copia local de {destination.name}...", flush=True)
        shutil.copyfile(local, destination)
    else:
        print(f"Descargando {destination.name}...", flush=True)
        request = Request(url, headers={"User-Agent": "transcripcion/0.1"})
        try:
            with urlopen(request, timeout=60) as response, destination.open("wb") as file:
                shutil.copyfileobj(response, file, length=1024 * 1024)
        except OSError as error:
            raise RuntimeError(
                f"No se pudo descargar {destination.name}: {error}. "
                f"También puedes guardar el archivo oficial en {local} y reintentar."
            ) from error
    with destination.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != expected_sha256:
            raise RuntimeError(f"La suma SHA-256 de {destination.name} no coincide.")


def prepare() -> Path:
    if sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"}:
        raise RuntimeError("La descarga automática requiere Windows x64.")
    RUNTIME.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=RUNTIME, prefix="instalacion-") as directory:
        staging = Path(directory)
        if not BINARY_DIR.exists():
            archive = staging / WINDOWS_BUILD
            acquire(
                f"https://github.com/ggml-org/whisper.cpp/releases/download/{VERSION}/{WINDOWS_BUILD}",
                archive,
                BINARY_SHA256,
            )
            extracted = staging / "binario"
            with ZipFile(archive) as release:
                release.extractall(extracted)
            if not any(extracted.rglob("whisper-cli.exe")):
                raise RuntimeError("El ZIP oficial no contiene whisper-cli.exe.")
            try:
                extracted.rename(BINARY_DIR)
            except FileExistsError:
                pass  # Otra ejecución terminó la instalación primero.
        if not MODEL.is_file():
            candidate = staging / MODEL_NAME
            acquire(MODEL_URL, candidate, MODEL_SHA256)
            try:
                candidate.rename(MODEL)
            except FileExistsError:
                pass
    executable = next(BINARY_DIR.rglob("whisper-cli.exe"), None)
    if executable is None:
        raise RuntimeError(f"No se encontró whisper-cli.exe en {BINARY_DIR}.")
    return executable


def run_process(label: str, command: list[str | Path], cwd: Path) -> None:
    result = subprocess.run(
        command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode:
        details = (result.stderr.strip() or result.stdout.strip())[-2000:]
        raise RuntimeError(f"{label} falló (código {result.returncode}). {details}".strip())


def publish(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".transcripcion-") as directory:
        pending = Path(directory) / destination.name
        shutil.copyfile(source, pending)
        pending.replace(destination)


def transcribe(
    source: Path, destinations: list[Path], ffmpeg: str, whisper: Path, source_mtime: int
) -> None:
    with tempfile.TemporaryDirectory(dir=RUNTIME, prefix="audio-") as directory:
        work = Path(directory)
        run_process(
            "FFmpeg",
            [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-xerror",
                "-i", source, "-map", "0:a:0", "-ac", "1", "-ar", "16000",
                "-c:a", "pcm_s16le", "-abort_on", "empty_output", "audio.wav",
            ],
            work,
        )
        command = [
            whisper, "--model", f"../{MODEL_NAME}", "--file", "audio.wav",
            "--language", "es", "--no-gpu", "--threads", str(min(8, os.cpu_count() or 1)),
            "--output-file", "resultado", "--output-txt",
        ]
        if len(destinations) > 1:
            command.append("--output-srt")
        run_process("whisper.cpp", command, work)
        staged = [work / f"resultado{destination.suffix}" for destination in destinations]
        if not all(path.is_file() for path in staged):
            raise RuntimeError("whisper.cpp terminó sin generar todos los archivos de salida.")
        if source.stat().st_mtime_ns != source_mtime:
            raise RuntimeError("El audio cambió durante la transcripción. Vuelve a ejecutar el lote.")
        for result, destination in zip(staged, destinations, strict=True):
            publish(result, destination)


def find_audio(folder: Path, output: Path) -> list[Path]:
    def raise_walk_error(error: OSError) -> None:
        raise error

    audio = []
    for directory, subfolders, filenames in folder.walk(on_error=raise_walk_error):
        subfolders[:] = [
            name for name in subfolders if directory / name not in {output, RUNTIME}
        ]
        for name in filenames:
            entry = directory / name
            if entry.suffix.lower() in AUDIO_EXTENSIONS and entry.is_file():
                audio.append(entry)
    return sorted(audio)


def transcribe_folder(
    folder: Path,
    output: Path,
    *,
    srt: bool,
    force: bool,
    omitted: set[Path] | None = None,
) -> int:
    if not folder.is_dir():
        raise ValueError(f"La carpeta de audios no existe o no es accesible: {folder}")
    if output == folder:
        raise ValueError("Elige una carpeta de salida distinta a la carpeta de audios.")
    audio_files = find_audio(folder, output)
    omitted = omitted or set()
    audio_files = [source for source in audio_files if source.resolve() not in omitted]
    if not audio_files:
        raise ValueError(f"No se encontraron archivos de audio compatibles en {folder}.")

    whisper = None
    ffmpeg = None
    completed = skipped = 0
    failures: list[tuple[Path, str]] = []
    for index, source in enumerate(audio_files, start=1):
        relative = source.relative_to(folder)
        basename = output / relative
        destinations = [basename.with_name(f"{basename.name}.txt")]
        if srt:
            destinations.insert(0, basename.with_name(f"{basename.name}.srt"))
        print(f"[{index}/{len(audio_files)}] {relative}", flush=True)
        try:
            source_mtime = source.stat().st_mtime_ns
            if not force and all(
                path.is_file() and path.stat().st_mtime_ns >= source_mtime
                for path in destinations
            ):
                print("  Ya transcrito.")
                skipped += 1
                continue
        except OSError as error:
            failures.append((relative, str(error)))
            continue

        if whisper is None:
            from imageio_ffmpeg import get_ffmpeg_exe

            ffmpeg = shutil.which(get_ffmpeg_exe())
            if ffmpeg is None:
                raise RuntimeError("No se encontró el ejecutable de FFmpeg.")
            whisper = prepare()
        try:
            transcribe(source, destinations, ffmpeg, whisper, source_mtime)
            completed += 1
        except (OSError, RuntimeError) as error:
            failures.append((relative, str(error)))

    print(f"Transcritos: {completed} | Omitidos: {skipped} | Fallidos: {len(failures)}")
    print(f"Carpeta de salida: {output}", flush=True)
    for relative, error in failures:
        print(f"  {relative}: {error}", file=sys.stderr)
    return int(bool(failures))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta", type=Path, nargs="?", help="carpeta con los audios")
    parser.add_argument("--salida", type=Path, help="destino (por defecto, carpeta/transcripciones)")
    parser.add_argument("--srt", action="store_true", help="genera subtítulos además de la salida TXT")
    parser.add_argument("--forzar", action="store_true", help="vuelve a transcribir los audios")
    parser.add_argument("--omitir", type=Path, action="append", default=[], help=argparse.SUPPRESS)
    parser.add_argument("--preparar", action="store_true", help="descarga el binario y el modelo")
    args = parser.parse_args()
    if not args.preparar and args.carpeta is None:
        parser.error("indica la carpeta de audios o usa --preparar.")

    try:
        if args.preparar:
            executable = prepare()
            print(f"Motor listo: {executable}")
            print(f"Modelo listo: {MODEL}")
        if args.carpeta is None:
            return 0
        folder = args.carpeta.resolve()
        output = (args.salida or folder / "transcripciones").resolve()
        return transcribe_folder(
            folder,
            output,
            srt=args.srt,
            force=args.forzar,
            omitted={path.resolve() for path in args.omitir},
        )
    except (OSError, RuntimeError, ValueError, ImportError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Transcripción interrumpida. Puedes retomar el lote con el mismo comando.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
