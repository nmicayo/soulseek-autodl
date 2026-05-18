from rich.console import Console
from rich.table import Table

from .database import WantedRelease, init as db_init

console = Console()

STATUS_COLOR = {
    "pending":     "white",
    "searching":   "cyan",
    "found":       "blue",
    "downloading": "yellow",
    "done":        "green",
    "failed":      "red",
    "skipped":     "dim",
}


def show_status():
    db_init()

    table = Table(title="Soulseek AutoDL — Status da Wantlist", show_lines=True)
    table.add_column("ID Discogs", style="dim", width=12)
    table.add_column("Artista", min_width=20)
    table.add_column("Título", min_width=25)
    table.add_column("Ano", width=6)
    table.add_column("Status", width=12)
    table.add_column("Tentativas", width=10)
    table.add_column("Score", width=7)

    for r in WantedRelease.select().order_by(WantedRelease.status, WantedRelease.artist):
        color = STATUS_COLOR.get(r.status, "white")
        score = f"{r.score:.2f}" if r.score else "—"
        table.add_row(
            str(r.discogs_id),
            r.artist,
            r.title,
            str(r.year or "—"),
            f"[{color}]{r.status}[/{color}]",
            str(r.retries),
            score,
        )

    console.print(table)

    counts = {}
    for r in WantedRelease.select():
        counts[r.status] = counts.get(r.status, 0) + 1

    summary = " | ".join(
        f"[{STATUS_COLOR.get(s, 'white')}]{s}: {n}[/{STATUS_COLOR.get(s, 'white')}]"
        for s, n in sorted(counts.items())
    )
    console.print(f"\nResumo: {summary}\n")
