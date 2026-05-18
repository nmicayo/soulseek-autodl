#!/usr/bin/env python3
"""
soulseek-autodl — download automático via Soulseek a partir da wantlist do Discogs

Uso:
  python main.py sync          — sincroniza wantlist do Discogs
  python main.py run           — processa downloads pendentes
  python main.py run --limit N — processa N releases
  python main.py status        — mostra status de todas as releases
  python main.py daemon        — loop automático (sync + run) no intervalo configurado
"""

import sys
import time
import argparse

from rich.console import Console

from src.config import load as load_config
from src.sync import sync_wantlist
from src.downloader import run_downloads
from src.status import show_status

console = Console()


def cmd_sync(cfg, _args):
    sync_wantlist(cfg)


def cmd_run(cfg, args):
    limit = getattr(args, "limit", None)
    run_downloads(cfg, limit=limit)


def cmd_status(_cfg, _args):
    show_status()


def cmd_daemon(cfg, _args):
    interval = cfg.preferences.sync_interval_hours * 3600
    console.print(f"[bold green]Daemon iniciado[/bold green] — sync a cada {cfg.preferences.sync_interval_hours}h\n")
    while True:
        try:
            sync_wantlist(cfg)
            run_downloads(cfg)
        except KeyboardInterrupt:
            console.print("\n[yellow]Daemon interrompido.[/yellow]")
            break
        except Exception as e:
            console.print(f"[red]Erro no ciclo: {e}[/red]")

        console.print(f"\n[dim]Próximo ciclo em {cfg.preferences.sync_interval_hours}h. Ctrl+C para parar.[/dim]")
        try:
            time.sleep(interval)
        except KeyboardInterrupt:
            console.print("\n[yellow]Daemon interrompido.[/yellow]")
            break


def main():
    parser = argparse.ArgumentParser(
        description="soulseek-autodl",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--config", default="config.toml", help="Caminho para config.toml")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("sync", help="Sincroniza wantlist do Discogs")

    run_parser = subparsers.add_parser("run", help="Processa downloads pendentes")
    run_parser.add_argument("--limit", type=int, default=None, help="Limitar a N releases")

    subparsers.add_parser("status", help="Mostra status de todas as releases")
    subparsers.add_parser("daemon", help="Loop automático de sync + download")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    cfg = load_config(args.config)

    commands = {
        "sync":   cmd_sync,
        "run":    cmd_run,
        "status": cmd_status,
        "daemon": cmd_daemon,
    }
    commands[args.command](cfg, args)


if __name__ == "__main__":
    main()
