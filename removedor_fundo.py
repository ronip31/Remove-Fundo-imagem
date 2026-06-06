"""
Removedor de fundo de imagens em Python.

Recursos:
- Mantém a resolução original.
- Salva PNG transparente sem recompressão com perda.
- Suporta lote/pastas.
- Suporta alpha matting para melhorar bordas.
- Preserva DPI e perfil ICC quando possível.

Exemplos:
python removedor_fundo.py imagem.jpg saida.png
python removedor_fundo.py imagem.jpg saida.png --alpha-matting
python removedor_fundo.py ./entrada ./saida --recursive --alpha-matting
python removedor_fundo.py imagem.jpg saida.png --background "#FFFFFF"
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Tuple

import sys
import typer
from PIL import Image, ImageOps, UnidentifiedImageError
from rembg import remove, new_session
from tqdm import tqdm


app = typer.Typer(
    help="Remove fundo de imagens mantendo a resolução original e exportando em alta qualidade."
)

SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
}

OUTPUT_FORMATS = {"png", "webp", "jpeg", "jpg"}


@dataclass(frozen=True)
class RemoveOptions:
    model: str
    alpha_matting: bool
    foreground_threshold: int
    background_threshold: int
    erode_size: int
    post_process_mask: bool
    background: Optional[Tuple[int, int, int, int]]
    output_format: str
    quality: int
    recursive: bool


def parse_hex_color(value: Optional[str]) -> Optional[Tuple[int, int, int, int]]:
    """
    Converte "#RRGGBB", "RRGGBB", "#RRGGBBAA" ou "transparent" para RGBA.
    Retorna None para fundo transparente.
    """
    if value is None:
        return None

    clean = value.strip().lower()

    if clean in {"transparent", "transparente", "none", "null"}:
        return None

    if clean.startswith("#"):
        clean = clean[1:]

    if len(clean) not in {6, 8}:
        raise typer.BadParameter(
            "Cor inválida. Use formato '#RRGGBB', '#RRGGBBAA' ou 'transparent'."
        )

    try:
        r = int(clean[0:2], 16)
        g = int(clean[2:4], 16)
        b = int(clean[4:6], 16)
        a = int(clean[6:8], 16) if len(clean) == 8 else 255
        return (r, g, b, a)
    except ValueError as exc:
        raise typer.BadParameter(
            "Cor inválida. Use apenas caracteres hexadecimais, exemplo: '#FFFFFF'."
        ) from exc


def normalize_output_format(format_value: str, output_path: Path) -> str:
    """
    Define o formato de saída. Se o usuário não informou, tenta inferir pela extensão.
    """
    value = format_value.lower().strip()

    if value == "auto":
        suffix = output_path.suffix.lower().replace(".", "")
        value = suffix if suffix else "png"

    if value == "jpg":
        value = "jpeg"

    if value not in OUTPUT_FORMATS:
        raise typer.BadParameter("Formato inválido. Use png, webp, jpeg ou auto.")

    return value


def list_images(input_path: Path, recursive: bool) -> Iterable[Path]:
    """
    Lista imagens suportadas em arquivo único ou pasta.
    """
    if input_path.is_file():
        if input_path.suffix.lower() in SUPPORTED_EXTENSIONS:
            yield input_path
        return

    pattern = "**/*" if recursive else "*"

    for file in input_path.glob(pattern):
        if file.is_file() and file.suffix.lower() in SUPPORTED_EXTENSIONS:
            yield file


def build_output_path(
    input_file: Path,
    input_root: Path,
    output_target: Path,
    output_format: str,
) -> Path:
    """
    Monta o caminho de saída preservando subpastas quando a entrada é diretório.
    """
    extension = ".jpg" if output_format == "jpeg" else f".{output_format}"

    if input_root.is_file():
        if output_target.suffix:
            return output_target
        return output_target / f"{input_file.stem}_sem_fundo{extension}"

    relative_parent = input_file.parent.relative_to(input_root)
    return output_target / relative_parent / f"{input_file.stem}_sem_fundo{extension}"


def open_image_without_resizing(path: Path) -> tuple[Image.Image, dict]:
    """
    Abre a imagem sem redimensionar.
    Aplica orientação EXIF para evitar imagem girada incorretamente.
    """
    image = Image.open(path)
    info = dict(image.info)
    image = ImageOps.exif_transpose(image)

    # Garante modo compatível com o rembg e com canal alpha.
    if image.mode not in {"RGB", "RGBA"}:
        image = image.convert("RGBA")

    return image, info


def apply_background(
    image: Image.Image,
    background: Optional[Tuple[int, int, int, int]],
) -> Image.Image:
    """
    Se background for informado, remove transparência e coloca cor sólida.
    """
    image = image.convert("RGBA")

    if background is None:
        return image

    canvas = Image.new("RGBA", image.size, background)
    canvas.alpha_composite(image)
    return canvas.convert("RGB")


def save_high_quality(
    image: Image.Image,
    output_path: Path,
    output_format: str,
    original_info: dict,
    quality: int,
) -> None:
    """
    Salva a imagem tentando preservar qualidade e metadados básicos.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    save_kwargs = {}

    icc_profile = original_info.get("icc_profile")
    dpi = original_info.get("dpi")

    if icc_profile:
        save_kwargs["icc_profile"] = icc_profile

    if dpi:
        save_kwargs["dpi"] = dpi

    if output_format == "png":
        # PNG é lossless. compress_level afeta tamanho/tempo, não qualidade.
        save_kwargs.update(
            {
                "format": "PNG",
                "optimize": True,
                "compress_level": 6,
            }
        )
        image.save(output_path, **save_kwargs)
        return

    if output_format == "webp":
        save_kwargs.update(
            {
                "format": "WEBP",
                "lossless": True,
                "quality": 100,
                "method": 6,
            }
        )
        image.save(output_path, **save_kwargs)
        return

    if output_format == "jpeg":
        if image.mode == "RGBA":
            raise ValueError(
                "JPEG não suporta transparência. Informe --background '#FFFFFF' "
                "ou use PNG para preservar transparência sem perda."
            )

        save_kwargs.update(
            {
                "format": "JPEG",
                "quality": quality,
                "subsampling": 0,
                "optimize": True,
            }
        )
        image.save(output_path, **save_kwargs)
        return

    raise ValueError(f"Formato de saída não suportado: {output_format}")


def remove_background_from_file(
    input_file: Path,
    output_file: Path,
    session,
    options: RemoveOptions,
) -> None:
    """
    Remove o fundo de uma imagem e salva mantendo resolução e qualidade.
    """
    original_image, original_info = open_image_without_resizing(input_file)

    result = remove(
        original_image,
        session=session,
        alpha_matting=options.alpha_matting,
        alpha_matting_foreground_threshold=options.foreground_threshold,
        alpha_matting_background_threshold=options.background_threshold,
        alpha_matting_erode_size=options.erode_size,
        post_process_mask=options.post_process_mask,
    )

    if not isinstance(result, Image.Image):
        raise TypeError("O rembg não retornou uma imagem PIL. Verifique a instalação.")

    final_image = apply_background(result, options.background)

    if final_image.size != original_image.size:
        raise RuntimeError(
            f"A imagem de saída mudou de tamanho: entrada={original_image.size}, "
            f"saída={final_image.size}"
        )

    save_high_quality(
        image=final_image,
        output_path=output_file,
        output_format=options.output_format,
        original_info=original_info,
        quality=options.quality,
    )


@app.command()
def main(
    input_path: Path = typer.Argument(
        ...,
        help="Arquivo de imagem ou pasta de entrada.",
        exists=True,
        file_okay=True,
        dir_okay=True,
        readable=True,
    ),
    output_path: Path = typer.Argument(
        ...,
        help="Arquivo ou pasta de saída.",
    ),
    model: str = typer.Option(
        "u2net",
        "--model",
        "-m",
        help=(
            "Modelo do rembg. Exemplos: u2net, isnet-general-use, "
            "u2net_human_seg, u2netp."
        ),
    ),
    alpha_matting: bool = typer.Option(
        False,
        "--alpha-matting",
        "-a",
        help="Melhora bordas finas, cabelo, pelos e regiões semitransparentes.",
    ),
    foreground_threshold: int = typer.Option(
        240,
        "--foreground-threshold",
        min=0,
        max=255,
        help="Threshold de primeiro plano usado no alpha matting.",
    ),
    background_threshold: int = typer.Option(
        10,
        "--background-threshold",
        min=0,
        max=255,
        help="Threshold de fundo usado no alpha matting.",
    ),
    erode_size: int = typer.Option(
        10,
        "--erode-size",
        min=0,
        max=50,
        help="Tamanho de erosão da máscara no alpha matting.",
    ),
    post_process_mask: bool = typer.Option(
        False,
        "--post-process-mask",
        help="Aplica pós-processamento na máscara. Pode ajudar em algumas imagens.",
    ),
    background: Optional[str] = typer.Option(
        None,
        "--background",
        "-b",
        help="Cor de fundo: '#FFFFFF', '#000000' ou 'transparent'. Padrão: transparente.",
    ),
    format: str = typer.Option(
        "auto",
        "--format",
        "-f",
        help="Formato de saída: auto, png, webp ou jpeg. Recomendado: png.",
    ),
    quality: int = typer.Option(
        100,
        "--quality",
        min=1,
        max=100,
        help="Qualidade para JPEG. PNG e WebP lossless não usam perda de qualidade.",
    ),
    recursive: bool = typer.Option(
        False,
        "--recursive",
        "-r",
        help="Processa subpastas quando a entrada é uma pasta.",
    ),
) -> None:
    """
    Remove o fundo de uma imagem ou de uma pasta inteira.
    """
    try:
        input_path = input_path.resolve()
        output_path = output_path.resolve()

        output_format = normalize_output_format(format, output_path)
        parsed_background = parse_hex_color(background)

        if output_format == "jpeg" and parsed_background is None:
            raise typer.BadParameter(
                "JPEG não suporta transparência. Use --background '#FFFFFF' "
                "ou escolha --format png."
            )

        if input_path.is_dir() and output_path.suffix:
            raise typer.BadParameter(
                "Quando a entrada é uma pasta, a saída também deve ser uma pasta."
            )

        options = RemoveOptions(
            model=model,
            alpha_matting=alpha_matting,
            foreground_threshold=foreground_threshold,
            background_threshold=background_threshold,
            erode_size=erode_size,
            post_process_mask=post_process_mask,
            background=parsed_background,
            output_format=output_format,
            quality=quality,
            recursive=recursive,
        )

        images = list(list_images(input_path, recursive=recursive))

        if not images:
            typer.echo("Nenhuma imagem suportada foi encontrada.", err=True)
            raise typer.Exit(code=1)

        typer.echo(f"Modelo: {model}")
        typer.echo(f"Imagens encontradas: {len(images)}")
        typer.echo(f"Formato de saída: {output_format.upper()}")
        typer.echo("Carregando modelo de IA...")

        session = new_session(model)

        for image_file in tqdm(images, desc="Removendo fundo", unit="img"):
            final_output = build_output_path(
                input_file=image_file,
                input_root=input_path,
                output_target=output_path,
                output_format=output_format,
            )

            try:
                remove_background_from_file(
                    input_file=image_file,
                    output_file=final_output,
                    session=session,
                    options=options,
                )
            except (UnidentifiedImageError, OSError, ValueError, RuntimeError, TypeError) as exc:
                typer.echo(f"\nErro ao processar {image_file}: {exc}", err=True)

        typer.echo("Processamento concluído.")

    except typer.BadParameter:
        raise
    except KeyboardInterrupt:
        typer.echo("\nProcessamento cancelado pelo usuário.", err=True)
        raise typer.Exit(code=130)
    except Exception as exc:
        typer.echo(f"Erro inesperado: {exc}", err=True)
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
