"""Turn a digest into audio with chunking for long scripts. Owner: Julian."""
import re
import tempfile
import wave
from pathlib import Path

from app import config, llm
from app.models import Digest

AUDIO_DIR = config.ROOT / "audio"
MAX_CHARS = 3500


def digest_to_script(digest: Digest) -> str:
    """Create a listener-friendly script without citation notation or URLs."""
    parts = ["Here is your daily brief."]
    for item in digest.items:
        summary = re.sub(r"\[\d+\]", "", item.summary.text)
        summary = re.sub(r"\s+", " ", summary).strip()
        if summary:
            parts.append(f"{item.headline}. {summary}")
    if digest.game_recaps:
        parts.append("In sports. " + " ".join(digest.game_recaps))
    if digest.standings:
        parts.append("Here are the standings. " + " ".join(digest.standings))
    if digest.highlights:
        titles = [h.title for h in digest.highlights if h.title]
        if titles:
            parts.append("Video highlights to check out. " + " ".join(titles))
    return "\n\n".join(parts)


def split_script(script: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Split text into API-sized pieces, preferring sentence boundaries."""
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    text = script.strip()
    if not text:
        return []
    chunks, current = [], ""
    for unit in re.split(r"(?<=[.!?])\s+|\n+", text):
        unit = unit.strip()
        if not unit:
            continue
        while len(unit) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            cut = unit.rfind(" ", 0, max_chars + 1)
            if cut <= 0:
                cut = max_chars
            chunks.append(unit[:cut].strip())
            unit = unit[cut:].strip()
        candidate = f"{current} {unit}".strip() if current else unit
        if len(candidate) > max_chars:
            if current:
                chunks.append(current)
            current = unit
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def _merge_wav_files(source_paths: list[Path], destination: Path) -> None:
    """Concatenate compatible PCM WAV chunks."""
    with wave.open(str(source_paths[0]), "rb") as first:
        params = first.getparams()
        frames = [first.readframes(first.getnframes())]
    for path in source_paths[1:]:
        with wave.open(str(path), "rb") as chunk:
            if chunk.getparams()[:3] != params[:3]:
                raise ValueError("TTS returned WAV chunks with incompatible audio formats")
            frames.append(chunk.readframes(chunk.getnframes()))
    with wave.open(str(destination), "wb") as output:
        output.setparams(params)
        for frame_data in frames:
            output.writeframes(frame_data)
        

def synthesize(digest: Digest) -> str | None:
    """Generate a WAV file; return its app-relative path, or None when disabled."""
    if config.OFFLINE_MODE or not config.OPENAI_API_KEY:
        return None
    chunks = split_script(digest_to_script(digest))
    if not chunks:
        return None
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    out = AUDIO_DIR / f"digest_{digest.user_id}_{digest.created_at:%Y%m%d}.wav"
    with tempfile.TemporaryDirectory(dir=AUDIO_DIR, prefix="tts_") as temp_dir:
        client = llm.openai_client()
        generated = []
        for index, chunk in enumerate(chunks):
            path = Path(temp_dir) / f"chunk_{index:03d}.wav"
            with client.audio.speech.with_streaming_response.create(
                model=config.TTS_MODEL, voice="alloy", input=chunk, response_format="wav"
            ) as response:
                response.stream_to_file(path)
            generated.append(path)
        _merge_wav_files(generated, out)
    return str(out.relative_to(config.ROOT))
