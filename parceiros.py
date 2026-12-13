"""
Identifica o parceiro de cada post pelo rodapé da arte.

Os posts de parceria têm uma faixa no rodapé com "Vi.Ca + <logo do parceiro>"
e o @ do parceiro em fonte limpa (ex.: @budz.app). O OCR lê essa faixa e procura
o nome ou o @ de cada parceiro.
"""

import io
import re

import requests
from PIL import Image, ImageOps

PARCEIROS = [
    {
        "slug": "budz",
        "nome": "Budz",
        "padrao": re.compile(r"budz", re.IGNORECASE),
    },
    {
        "slug": "longevdog",
        "nome": "Longevdog",
        "padrao": re.compile(r"longevdog|fauzipet|fauzi\s*pet", re.IGNORECASE),
    },
    {
        "slug": "petfood_solution",
        "nome": "Petfood Solution",
        # O OCR às vezes lê o logo como "PEPFOOD" ou "SSolution"
        "padrao": re.compile(r"pe[tp]\s*f[o0]{2}d|solution", re.IGNORECASE),
    },
]

# Fração da altura da imagem lida no rodapé
RODAPE = 0.16

# Quantas imagens de um carrossel tentar antes de desistir
MAX_IMAGENS_POR_POST = 2


def parceiro_no_texto(texto):
    """Slug do parceiro citado no texto, ou None."""
    texto = " ".join((texto or "").split())

    for parceiro in PARCEIROS:
        if parceiro["padrao"].search(texto):
            return parceiro["slug"]

    return None


def _ocr(imagem):
    import pytesseract

    return pytesseract.image_to_string(imagem, lang="eng", config="--psm 11")


def _preparar(imagem, recorte):
    imagem = imagem.convert("RGB")

    if recorte is not None:
        largura, altura = imagem.size
        imagem = imagem.crop((0, int(altura * (1 - recorte)), largura, altura))

    # Ampliar e passar para tons de cinza melhora a leitura de textos pequenos
    imagem = imagem.resize((imagem.width * 2, imagem.height * 2), Image.LANCZOS)
    return ImageOps.autocontrast(ImageOps.grayscale(imagem))


def parceiro_na_imagem(conteudo, recorte=RODAPE):
    imagem = Image.open(io.BytesIO(conteudo))
    return parceiro_no_texto(_ocr(_preparar(imagem, recorte)))


def identificar_parceiro(urls):
    """
    Devolve (slug, bytes da imagem) ou (None, None).

    Lê o rodapé das primeiras imagens do post; se nada for encontrado,
    lê a primeira imagem inteira.
    """
    baixadas = []

    for url in urls[:MAX_IMAGENS_POR_POST]:
        try:
            response = requests.get(url, timeout=60)
            response.raise_for_status()
        except requests.RequestException as e:
            print(f"Erro ao baixar imagem: {e}")
            continue

        baixadas.append(response.content)

        slug = parceiro_na_imagem(response.content)
        if slug:
            return slug, response.content

    if baixadas:
        slug = parceiro_na_imagem(baixadas[0], recorte=None)
        if slug:
            return slug, baixadas[0]

    return None, None
