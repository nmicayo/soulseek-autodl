import sys
import tomllib
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class DiscogsConfig:
    token: str
    username: str


@dataclass
class SlskdConfig:
    url: str
    username: str
    password: str


@dataclass
class PreferencesConfig:
    formats: list[str] = field(default_factory=lambda: ["flac", "mp3"])
    min_bitrate: int = 320
    prefer_albums: bool = True
    min_match_score: float = 0.6
    max_retries: int = 3
    sync_interval_hours: int = 6


@dataclass
class Config:
    discogs: DiscogsConfig
    slskd: SlskdConfig
    preferences: PreferencesConfig


def load(path: str = "config.toml") -> Config:
    config_path = Path(path)
    if not config_path.exists():
        print(f"[erro] config.toml não encontrado em {config_path.resolve()}")
        sys.exit(1)

    with open(config_path, "rb") as f:
        raw = tomllib.load(f)

    return Config(
        discogs=DiscogsConfig(**raw["discogs"]),
        slskd=SlskdConfig(**raw["slskd"]),
        preferences=PreferencesConfig(**raw.get("preferences", {})),
    )
