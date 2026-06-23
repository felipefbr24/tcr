from __future__ import annotations

import argparse
import glob
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from faster_whisper import WhisperModel


def srt_time(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, remainder = divmod(millis, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def expand_inputs(patterns: list[str]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()

    for pattern in patterns:
        has_wildcard = any(char in pattern for char in "*?[]")
        matches = [Path(p) for p in glob.glob(pattern)] if has_wildcard else [Path(pattern)]

        for match in matches:
            path = match.expanduser().resolve()
            if path.is_file() and path not in seen:
                files.append(path)
                seen.add(path)

    return files


def write_outputs(
    audio_path: Path,
    output_dir: Path,
    model: WhisperModel,
    args: argparse.Namespace,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    output_suffix = getattr(args, "output_suffix", "")
    txt_path = output_dir / f"{audio_path.stem}{output_suffix}.txt"
    srt_path = output_dir / f"{audio_path.stem}{output_suffix}.srt"

    print(f"\nAudio: {audio_path}")
    print(f"TXT:   {txt_path}")
    print(f"SRT:   {srt_path}")

    txt_path.write_text("Transcripcion en preparacion...\n", encoding="utf-8")
    srt_path.write_text("", encoding="utf-8")

    start = time.perf_counter()
    print("Procesando audio. En archivos largos puede tardar antes del primer segmento...")
    segments, info = model.transcribe(
        str(audio_path),
        language=args.language,
        task=args.task,
        beam_size=args.beam_size,
        vad_filter=args.vad,
        word_timestamps=False,
    )

    print(
        "Idioma detectado: "
        f"{info.language} ({info.language_probability:.2%})"
    )

    written = 0
    with txt_path.open("w", encoding="utf-8") as txt, srt_path.open("w", encoding="utf-8") as srt:
        for segment in segments:
            text = segment.text.strip()
            if not text:
                continue

            written += 1
            txt.write(f"[{srt_time(segment.start)} --> {srt_time(segment.end)}] {text}\n")
            txt.flush()

            srt.write(f"{written}\n")
            srt.write(f"{srt_time(segment.start)} --> {srt_time(segment.end)}\n")
            srt.write(f"{text}\n\n")
            srt.flush()

            print(f"{srt_time(segment.start)} -> {srt_time(segment.end)}  {text[:80]}")

    elapsed = time.perf_counter() - start
    print(f"Listo: {written} segmentos en {elapsed / 60:.1f} minutos.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Transcribe audios largos con faster-whisper."
    )
    parser.add_argument(
        "audio",
        nargs="+",
        help="Ruta(s) de audio. Acepta comodines, por ejemplo: audios/*.mp3",
    )
    parser.add_argument(
        "--model",
        default="small",
        help="Modelo: tiny, base, small, medium, large-v3. Default: small",
    )
    parser.add_argument(
        "--language",
        default="es",
        help="Idioma del audio. Default: es",
    )
    parser.add_argument(
        "--task",
        choices=["transcribe", "translate"],
        default="transcribe",
        help="transcribe mantiene el idioma; translate traduce a ingles.",
    )
    parser.add_argument(
        "--output-dir",
        default="transcripciones",
        help="Carpeta de salida. Default: transcripciones",
    )
    parser.add_argument(
        "--device",
        default="auto",
        help="auto, cpu o cuda. Default: auto",
    )
    parser.add_argument(
        "--compute-type",
        default="int8",
        help="int8 para CPU; float16/int8_float16 para GPU. Default: int8",
    )
    parser.add_argument(
        "--beam-size",
        type=int,
        default=5,
        help="Mayor valor puede mejorar precision y tardar mas. Default: 5",
    )
    parser.add_argument(
        "--vad",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Filtra silencios automaticamente. Default: activado",
    )
    parser.add_argument(
        "--output-suffix",
        default="",
        help="Texto extra para el nombre de salida, por ejemplo: .medium",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    audio_files = expand_inputs(args.audio)
    if not audio_files:
        print("No encontre archivos de audio con esa ruta.", file=sys.stderr)
        return 1

    print(f"Cargando modelo '{args.model}' en device='{args.device}'...")
    model = WhisperModel(
        args.model,
        device=args.device,
        compute_type=args.compute_type,
    )

    output_dir = Path(args.output_dir).expanduser().resolve()
    for audio_path in audio_files:
        write_outputs(audio_path, output_dir, model, args)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
