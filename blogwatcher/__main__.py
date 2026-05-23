"""CLI entrypoint for BlogWatcher."""

from __future__ import annotations

import asyncio
import logging
import sys

import click

from .config import load_config
from .core import BlogWatcher


@click.command()
@click.option("--feeds", "-f", default="feeds.yaml", help="Path to feeds YAML config file.")
@click.option("--interval", "-i", default=300, type=int, help="Polling interval in seconds.")
@click.option("--db", default=None, help="SQLite database path (overrides config).")
@click.option("--once", is_flag=True, help="Run a single fetch cycle and exit.")
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging.")
def cli(feeds: str, interval: int, db: str | None, once: bool, verbose: bool):
    """MiMo BlogWatcher — RSS monitoring with AI summaries."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        config = load_config(feeds, interval=interval, db_path=db)
    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    if not config.feeds:
        click.echo("Error: No feeds configured in config file.", err=True)
        sys.exit(1)

    click.echo(f"Loaded {len(config.feeds)} feeds from {feeds}")
    click.echo(f"Interval: {interval}s | DB: {config.db_path}")
    click.echo(f"Delivery — Telegram: {config.delivery.telegram.enabled}, Discord: {config.delivery.discord.enabled}")

    watcher = BlogWatcher(config)

    if once:
        count = asyncio.run(watcher.run_once())
        click.echo(f"Done. Processed {count} new entries.")
    else:
        try:
            asyncio.run(watcher.run_loop())
        except KeyboardInterrupt:
            click.echo("\nShutting down...")


if __name__ == "__main__":
    cli()
