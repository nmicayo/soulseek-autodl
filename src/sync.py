import json
from datetime import datetime

from rich.console import Console

from .config import Config
from .database import WantedRelease, init as db_init
from .discogs_client import DiscogsClient, Release

console = Console()


def sync_wantlist(cfg: Config) -> tuple[int, int]:
    """Sincroniza wantlist do Discogs com o banco local.
    Retorna (novos, total)."""
    db_init()
    client = DiscogsClient(cfg.discogs.token, cfg.discogs.username)

    console.print("[bold cyan]Buscando wantlist no Discogs...[/bold cyan]")
    releases = client.get_wantlist()
    console.print(f"  {len(releases)} itens encontrados na wantlist")

    new_count = 0
    for r in releases:
        _, created = WantedRelease.get_or_create(
            discogs_id=r.discogs_id,
            defaults={
                "artist": r.artist,
                "title": r.title,
                "year": r.year,
                "formats": json.dumps(r.formats),
                "genres": json.dumps(r.genres),
                "notes": r.notes,
                "status": "pending",
            },
        )
        if created:
            new_count += 1

    console.print(f"  [green]{new_count} novos[/green] adicionados ao banco local")
    return new_count, len(releases)
