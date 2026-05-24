from __future__ import annotations

from pathlib import Path

import typer

from policy_agent.config import load_config
from policy_agent.crawler import PolicyCrawler
from policy_agent.discovery import PolicyDiscoverer
from policy_agent.extractor import PolicyExtractor
from policy_agent.report import write_json, write_markdown

app = typer.Typer(help="Government support policy discovery and briefing agent.")


@app.command()
def run(
    config: Path = typer.Option(..., "--config", "-c", help="YAML configuration file."),
    out_dir: Path = typer.Option(Path("out"), "--out-dir", "-o", help="Output directory."),
) -> None:
    """Discover policies, crawl pages, extract structured fields, and write briefings."""
    cfg = load_config(config)
    out_dir.mkdir(parents=True, exist_ok=True)

    discoverer = PolicyDiscoverer(cfg)
    crawler = PolicyCrawler(cfg)
    try:
        candidates = discoverer.discover()
        typer.echo(f"discovered candidates: {len(candidates)}")
        pages = crawler.fetch_many(candidates, cfg.max_pages)
        typer.echo(f"crawled pages: {len(pages)}")
    finally:
        discoverer.close()
        crawler.close()

    extractor = PolicyExtractor(cfg.sources)
    briefs = extractor.extract_many(pages)
    write_json(briefs, out_dir / "policy_briefing.json")
    write_markdown(briefs, out_dir / "policy_briefing.md")
    typer.echo(f"written: {out_dir / 'policy_briefing.md'}")


if __name__ == "__main__":
    app()
