import math
import os
import shutil
import subprocess
import wave

try:
    from dotenv import load_dotenv

    load_dotenv("local_phase2/.env")
except ImportError:
    pass

try:
    from . import safety
except ImportError:
    import safety


SUPERTONIC_VOICE = os.environ.get("SUPERTONIC_VOICE", "M1")
SUPERTONIC_LANG = os.environ.get("SUPERTONIC_LANG", "en")
AUDIO_OUTPUT_PATH = os.environ.get("AUDIO_OUTPUT_PATH", "static/audio/latest_npc_line.wav")
SUPERTONIC_COMMAND = os.environ.get("SUPERTONIC_COMMAND", "")


def synthesize_to_wav(text, output_path=AUDIO_OUTPUT_PATH):
    clean_text = safety.clean_dialogue(text, allow_voice_tags=True, max_words=25)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if SUPERTONIC_COMMAND:
        if _run_supertonic_command(clean_text, output_path):
            return {
                "ok": True,
                "path": output_path,
                "engine": "supertonic-command",
                "text": clean_text,
            }

    if _try_python_supertonic(clean_text, output_path):
        return {
            "ok": True,
            "path": output_path,
            "engine": "supertonic-python",
            "text": clean_text,
        }

    _write_fallback_wav(output_path)
    return {
        "ok": False,
        "path": output_path,
        "engine": "fallback-silent-wav",
        "text": clean_text,
        "error": "Supertonic is not installed/configured. Wrote a short placeholder WAV.",
    }


def _run_supertonic_command(text, output_path):
    command = SUPERTONIC_COMMAND.format(
        text=text,
        output=output_path,
        voice=SUPERTONIC_VOICE,
        lang=SUPERTONIC_LANG,
    )
    try:
        subprocess.run(command, shell=True, check=True, timeout=60)
        return os.path.exists(output_path) and os.path.getsize(output_path) > 44
    except (subprocess.SubprocessError, OSError):
        return False


def _try_python_supertonic(text, output_path):
    try:
        import supertonic
    except ImportError:
        return False

    # The upstream project may change its Python API. Prefer common entrypoints,
    # and otherwise let the documented CLI command handle production TTS.
    try:
        if hasattr(supertonic, "tts"):
            supertonic.tts(
                text=text,
                output_path=output_path,
                voice=SUPERTONIC_VOICE,
                lang=SUPERTONIC_LANG,
            )
            return os.path.exists(output_path) and os.path.getsize(output_path) > 44
    except Exception:
        return False

    return False


def _write_fallback_wav(output_path):
    sample_rate = 44100
    seconds = 1.0
    frequency = 440.0
    amplitude = 7000
    frame_count = int(sample_rate * seconds)

    with wave.open(output_path, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        for index in range(frame_count):
            value = int(amplitude * math.sin(2 * math.pi * frequency * index / sample_rate))
            wav_file.writeframesraw(value.to_bytes(2, byteorder="little", signed=True))


def has_supertonic_available():
    if SUPERTONIC_COMMAND:
        return True
    if shutil.which("supertonic"):
        return True
    try:
        import supertonic  # noqa: F401
        return True
    except ImportError:
        return False
