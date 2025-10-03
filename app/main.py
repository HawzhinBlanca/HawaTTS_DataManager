import click
from .config import load_config
from .pipeline import process

@click.command()
@click.option("-i","--input", required=True, help="Input audio file (≤3h)")
@click.option("-o","--output", required=True, help="Output directory")
@click.option("-c","--config", default="config.yaml", show_default=True, help="Config YAML")
def cli(input, output, config):
    cfg = load_config(config)
    process(input, output, cfg)

if __name__ == "__main__":
    cli()
