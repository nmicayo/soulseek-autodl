import os
import re
from dataclasses import dataclass

from Levenshtein import ratio

from .slskd_client import SearchResponse, SearchFile


AUDIO_EXTENSIONS = {".flac", ".mp3", ".ogg", ".wav", ".aac", ".opus", ".m4a", ".ape", ".wv"}

FORMAT_SCORE = {
    "flac": 1.0,
    "ape":  0.95,
    "wv":   0.90,
    "wav":  0.85,
    "mp3":  0.70,
    "ogg":  0.60,
    "opus": 0.60,
    "aac":  0.55,
    "m4a":  0.55,
}


@dataclass
class MatchResult:
    username: str
    files: list[SearchFile]
    score: float
    is_album: bool


def _normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\(.*?\)|\[.*?\]", "", text)   # remove parênteses/colchetes
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\bthe\b|\ba\b|\ban\b", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _ext(filename: str) -> str:
    return os.path.splitext(filename)[1].lower()


def _fmt_score(filename: str) -> float:
    ext = _ext(filename).lstrip(".")
    return FORMAT_SCORE.get(ext, 0.3)


def _name_similarity(artist: str, title: str, filename: str) -> float:
    base = os.path.splitext(os.path.basename(filename))[0]
    target = _normalize(f"{artist} {title}")
    candidate = _normalize(base)
    return ratio(target, candidate)


def _folder_similarity(artist: str, title: str, filename: str) -> float:
    parts = filename.replace("\\", "/").split("/")
    folder = _normalize(parts[-2]) if len(parts) >= 2 else ""
    target = _normalize(f"{artist} {title}")
    return ratio(target, folder)


def find_best_match(
    artist: str,
    title: str,
    responses: list[SearchResponse],
    prefer_albums: bool = True,
    min_score: float = 0.6,
    allowed_formats: list[str] | None = None,
) -> MatchResult | None:
    # se allowed_formats definido, filtrar apenas essas extensões
    if allowed_formats:
        allowed_exts = {f".{fmt.lower().lstrip('.')}" for fmt in allowed_formats}
    else:
        allowed_exts = AUDIO_EXTENSIONS

    candidates: list[MatchResult] = []

    for response in responses:
        audio_files = [f for f in response.files if _ext(f.filename) in allowed_exts]
        if not audio_files:
            continue

        # agrupar por pasta
        folders: dict[str, list[SearchFile]] = {}
        for f in audio_files:
            parts = f.filename.replace("\\", "/").split("/")
            folder = "/".join(parts[:-1])
            folders.setdefault(folder, []).append(f)

        for folder, files in folders.items():
            if not files:
                continue

            # score de formato (baseado no arquivo mais comum da pasta)
            fmt_scores = [_fmt_score(f.filename) for f in files]
            avg_fmt = sum(fmt_scores) / len(fmt_scores)

            # similaridade do nome da pasta com "artista - título"
            folder_sim = _folder_similarity(artist, title, files[0].filename)

            # similaridade média dos arquivos (para faixas avulsas)
            file_sims = [_name_similarity(artist, title, f.filename) for f in files]
            avg_file_sim = sum(file_sims) / len(file_sims)

            name_sim = max(folder_sim, avg_file_sim)

            # bônus por ser álbum completo (>= 4 faixas na pasta)
            album_bonus = 0.1 if (prefer_albums and len(files) >= 4) else 0.0

            # penalidade por fila longa
            queue_penalty = min(0.1, response.queue_length / 100_000)

            total = name_sim * 0.6 + avg_fmt * 0.3 + album_bonus - queue_penalty

            if total >= min_score:
                candidates.append(MatchResult(
                    username=response.username,
                    files=files,
                    score=total,
                    is_album=len(files) >= 4,
                ))

    if not candidates:
        return None

    # preferir álbum completo com maior score
    if prefer_albums:
        albums = [c for c in candidates if c.is_album]
        pool = albums if albums else candidates
    else:
        pool = candidates

    return max(pool, key=lambda c: c.score)
