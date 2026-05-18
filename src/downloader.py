import json
from datetime import datetime

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .config import Config
from .database import WantedRelease, init as db_init
from .slskd_client import SlskdClient
from .matcher import find_best_match

console = Console()


def run_downloads(cfg: Config, limit: int | None = None):
    """Processa releases pendentes: busca no Soulseek e enfileira downloads."""
    db_init()

    query = (
        WantedRelease
        .select()
        .where(
            WantedRelease.status.in_(["pending", "failed"]),
            WantedRelease.retries < cfg.preferences.max_retries,
        )
        .order_by(WantedRelease.added_at)
    )
    if limit:
        query = query.limit(limit)

    pending = list(query)
    if not pending:
        console.print("[yellow]Nenhuma release pendente para processar.[/yellow]")
        return

    console.print(f"[bold cyan]Processando {len(pending)} release(s)...[/bold cyan]\n")

    slskd = SlskdClient(cfg.slskd.url, cfg.slskd.username, cfg.slskd.password)

    try:
        for release in pending:
            _process_release(release, slskd, cfg)
    finally:
        slskd.close()


def _process_release(release: WantedRelease, slskd: SlskdClient, cfg: Config):
    label = f"[bold]{release.artist}[/bold] — {release.title}"
    if release.year:
        label += f" ({release.year})"

    console.print(f"  Buscando: {label}")

    release.status = "searching"
    release.last_tried = datetime.now()
    release.retries += 1
    release.save()

    query = f"{release.artist} - {release.title}"

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("    [dim]{task.description}[/dim]"),
            transient=True,
        ) as progress:
            progress.add_task(f"slskd search: {query}", total=None)
            responses = slskd.search(query, timeout_seconds=25)
    except Exception as e:
        console.print(f"    [red]Erro no search: {e}[/red]")
        release.status = "failed"
        release.save()
        return

    match = find_best_match(
        artist=release.artist,
        title=release.title,
        responses=responses,
        prefer_albums=cfg.preferences.prefer_albums,
        min_score=cfg.preferences.min_match_score,
        allowed_formats=cfg.preferences.formats if cfg.preferences.formats else None,
    )

    if not match:
        console.print(f"    [yellow]Nenhum match encontrado (score mínimo: {cfg.preferences.min_match_score})[/yellow]")
        release.status = "failed"
        release.save()
        return

    score_fmt = f"{match.score:.2f}"
    album_tag = "[green]álbum[/green]" if match.is_album else "faixas"
    console.print(f"    Match: [green]{match.username}[/green] | {len(match.files)} arquivo(s) | score {score_fmt} | {album_tag}")

    # filtrar por bitrate mínimo (apenas MP3)
    files_to_dl = []
    for f in match.files:
        if f.filename.lower().endswith(".mp3") and f.bit_rate and f.bit_rate < cfg.preferences.min_bitrate:
            console.print(f"    [dim]Pulando {f.filename} (bitrate {f.bit_rate} < {cfg.preferences.min_bitrate})[/dim]")
            continue
        files_to_dl.append(f)

    if not files_to_dl:
        console.print("    [yellow]Nenhum arquivo passou no filtro de bitrate.[/yellow]")
        release.status = "failed"
        release.save()
        return

    ok = slskd.download(match.username, files_to_dl)
    if ok:
        release.status = "downloading"
        release.matched_files = json.dumps([f.filename for f in files_to_dl])
        release.score = match.score
        console.print(f"    [bold green]Enfileirado com sucesso![/bold green] ({len(files_to_dl)} arquivo(s))")
    else:
        release.status = "failed"
        console.print("    [red]Falha ao enfileirar no slskd.[/red]")

    release.save()
