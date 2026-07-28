"""CLI wiring: encode (file -> paper text) and decode (scanned text -> file)."""

import click

from . import base58_custom, crypto, ecc, paper


@click.group()
@click.version_option()
def main():
    """Encrypted, error-corrected, OCR-friendly paper backups."""


@main.command()
@click.option("-i", "--input", "input_path", required=True,
              type=click.Path(exists=True, dir_okay=False), help="Path to the raw file.")
@click.option("-o", "--output", "output_path", required=True,
              type=click.Path(dir_okay=False, writable=True),
              help="Path to save the encoded text file.")
@click.option("-p", "--password", prompt=True, hide_input=True, confirmation_prompt=True,
              help="Password for AES encryption.")
@click.option("-s", "--seed", required=True, help="Seed for the Base58 dictionary shuffle.")
def encode(input_path, output_path, password, seed):
    """Encode a file for printing: AES -> Reed-Solomon -> seeded Base58."""
    with open(input_path, "rb") as fh:
        data = fh.read()
    encrypted = crypto.encrypt(data, password)
    armored = ecc.encode(encrypted)
    text = base58_custom.encode(armored, seed)
    with open(output_path, "w", encoding="ascii") as fh:
        fh.write(paper.format_paper(text))
    click.echo(f"Encoded {len(data)} bytes -> {len(text)} Base58 characters -> {output_path}")


@main.command()
@click.option("-i", "--input", "input_path", required=True,
              type=click.Path(exists=True, dir_okay=False),
              help="Path to the OCR-scanned text file.")
@click.option("-o", "--output", "output_path", required=True,
              type=click.Path(dir_okay=False, writable=True),
              help="Path to save the decrypted file.")
@click.option("-p", "--password", prompt=True, hide_input=True,
              help="Password for AES decryption.")
@click.option("-s", "--seed", required=True, help="Seed for the Base58 dictionary shuffle.")
def decode(input_path, output_path, password, seed):
    """Decode a scanned backup: seeded Base58 -> Reed-Solomon -> AES."""
    with open(input_path, "r", encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    _recover(raw, seed, password, output_path)


@main.command()
@click.option("-i", "--image", "image_path", required=True,
              type=click.Path(exists=True, dir_okay=False),
              help="Path to the photographed or scanned backup image.")
@click.option("-o", "--output", "output_path", required=True,
              type=click.Path(dir_okay=False, writable=True),
              help="Path to save the decrypted file.")
@click.option("-p", "--password", prompt=True, hide_input=True,
              help="Password for AES decryption.")
@click.option("-s", "--seed", required=True, help="Seed for the Base58 dictionary shuffle.")
def scan(image_path, output_path, password, seed):
    """OCR a photographed backup and decode it in one step."""
    from . import ocr  # deferred: keeps cv2's import cost out of encode/decode

    try:
        raw = ocr.scan_image(image_path)
    except ocr.OCRError as exc:
        raise click.ClickException(str(exc)) from exc
    _recover(raw, seed, password, output_path)


def _recover(raw: str, seed: str, password: str, output_path: str) -> None:
    """Shared tail of the pipeline: paper text -> Base58 -> ECC -> AES -> file."""
    try:
        text = paper.parse_paper(raw)
        data, erasures = base58_custom.decode(text, seed)
        if erasures:
            click.echo(f"Note: {len(erasures)} unreadable character pair(s); "
                       "relying on error correction.", err=True)
        blob = ecc.decode(data, erase_pos=erasures)
        recovered = crypto.decrypt(blob, password)
    except (paper.PaperError, base58_custom.Base58Error, ecc.ECCError,
            crypto.DecryptionError) as exc:
        raise click.ClickException(str(exc)) from exc
    with open(output_path, "wb") as fh:
        fh.write(recovered)
    click.echo(f"Recovered {len(recovered)} bytes -> {output_path}")


if __name__ == "__main__":
    main()
