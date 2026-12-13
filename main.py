"""
Relatório mensal de pós-venda do Instagram por parceiro.

Roda todo dia 1 (Cloud Run Job + Cloud Scheduler) e analisa o mês anterior:
  1. busca os posts do @adotevica no mês;
  2. identifica o parceiro de cada post pelo rodapé da arte (OCR);
  3. busca o alcance dos posts de parceiros e o perfil dos seguidores;
  4. gera uma apresentação PPTX por parceiro;
  5. envia as apresentações por e-mail (e guarda no bucket, se configurado).

Variáveis de ambiente: ver README.md.
"""

import argparse
import os
import smtplib
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email.message import EmailMessage

from analise import MESES, analisar, num
from deck import gerar_deck
from instagram import (TZ, get_demografia, get_post_reach, get_posts,
                       urls_imagens)
from parceiros import PARCEIROS, identificar_parceiro

PPTX = ("application", "vnd.openxmlformats-officedocument.presentationml.presentation")

TRABALHADORES = int(os.getenv("TRABALHADORES", "4"))


def mes_referencia(texto=None, hoje=None):
    """(ano, mes) informado como 'AAAA-MM' ou, por padrão, o mês anterior."""
    if texto:
        ano, mes = texto.split("-")
        return int(ano), int(mes)

    hoje = hoje or datetime.now(TZ)
    ultimo_dia_anterior = hoje.replace(day=1) - timedelta(days=1)
    return ultimo_dia_anterior.year, ultimo_dia_anterior.month


def periodo(ano, mes):
    inicio = datetime(ano, mes, 1, tzinfo=TZ)
    proximo = datetime(ano + (mes == 12), mes % 12 + 1, 1, tzinfo=TZ)
    return inicio, proximo - timedelta(seconds=1)


def classificar(posts):
    """Separa os posts por parceiro. Devolve ({slug: [posts]}, não identificados)."""

    def identificar(post):
        slug, imagem = identificar_parceiro(urls_imagens(post))
        return post, slug, imagem

    por_parceiro = {p["slug"]: [] for p in PARCEIROS}
    sem_parceiro = 0

    with ThreadPoolExecutor(TRABALHADORES) as executor:
        for i, (post, slug, imagem) in enumerate(executor.map(identificar, posts), start=1):
            if i % 50 == 0:
                print(f"  {i}/{len(posts)} posts lidos")

            if slug:
                post["imagem"] = imagem
                por_parceiro[slug].append(post)
            else:
                sem_parceiro += 1

    return por_parceiro, sem_parceiro


def preparar_posts(posts):
    with ThreadPoolExecutor(TRABALHADORES) as executor:
        alcances = list(executor.map(lambda p: get_post_reach(p["id"]), posts))

    return [{
        "data": post["data"],
        "tipo": post.get("media_type", ""),
        "alcance": alcance,
        "likes": post.get("like_count", 0),
        "comentarios": post.get("comments_count", 0),
        "link": post.get("permalink", ""),
        "imagem": post.get("imagem"),
    } for post, alcance in zip(posts, alcances)]


def enviar_email(arquivos, assunto, corpo):
    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = os.getenv("EMAIL_ORIGEM")
    msg["To"] = os.getenv("EMAIL_DESTINO")
    msg.set_content(corpo)

    for caminho in arquivos:
        with open(caminho, "rb") as f:
            msg.add_attachment(f.read(), maintype=PPTX[0], subtype=PPTX[1],
                               filename=os.path.basename(caminho))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(os.getenv("EMAIL_ORIGEM"), os.getenv("EMAIL_SENHA_APP"))
        smtp.send_message(msg)


def enviar_bucket(arquivos, ano, mes):
    bucket_nome = os.getenv("BUCKET_NAME")
    if not bucket_nome:
        return

    from google.cloud import storage

    bucket = storage.Client().bucket(bucket_nome)
    for caminho in arquivos:
        blob = bucket.blob(f"instagram/{ano}-{mes:02d}/{os.path.basename(caminho)}")
        blob.upload_from_filename(caminho)
        print(f"Enviado para gs://{bucket_nome}/{blob.name}")


def gerar_relatorios(ano, mes, pasta):
    account_id = os.getenv("INSTAGRAM_ACCOUNT_ID")
    inicio, fim = periodo(ano, mes)

    print(f"Buscando posts de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}...")
    posts = get_posts(account_id, inicio, fim)
    print(f"{len(posts)} posts encontrados. Identificando parceiros...")

    por_parceiro, sem_parceiro = classificar(posts)
    for parceiro in PARCEIROS:
        print(f"  {parceiro['nome']}: {len(por_parceiro[parceiro['slug']])} posts")
    print(f"  Sem parceiro identificado: {sem_parceiro}")

    demografia = get_demografia(account_id)

    arquivos, resumo = [], []
    for parceiro in PARCEIROS:
        posts_parceiro = por_parceiro[parceiro["slug"]]
        if not posts_parceiro:
            resumo.append(f"- {parceiro['nome']}: nenhum post identificado no mês.")
            continue

        print(f"Buscando alcance dos posts de {parceiro['nome']}...")
        dados = analisar(parceiro, preparar_posts(posts_parceiro), demografia, ano, mes)

        nome = parceiro["nome"].replace(" ", "_")
        caminho = os.path.join(
            pasta, f"{nome}_Pos_Venda_Instagram_{dados['nome_mes'].capitalize()}_{ano}.pptx")
        gerar_deck(dados, caminho)
        arquivos.append(caminho)
        print(f"Apresentação salva em {caminho}")

        resumo.append(
            f"- {parceiro['nome']}: {dados['n']} posts em {len(dados['dias'])} "
            f"data(s) ({', '.join(d['rotulo'] for d in dados['dias'])}), "
            f"alcance somado de {num(dados['alcance_total'])}."
        )

    return arquivos, resumo, len(posts), sem_parceiro


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--mes", default=os.getenv("MES_REFERENCIA"),
                        help="mês no formato AAAA-MM (padrão: mês anterior)")
    parser.add_argument("--saida", help="pasta onde salvar os PPTX (padrão: temporária)")
    parser.add_argument("--sem-email", action="store_true",
                        help="só gera os arquivos, sem enviar e-mail nem bucket")
    args = parser.parse_args()

    ano, mes = mes_referencia(args.mes)
    pasta = args.saida or tempfile.mkdtemp()
    os.makedirs(pasta, exist_ok=True)

    arquivos, resumo, total, sem_parceiro = gerar_relatorios(ano, mes, pasta)

    if args.sem_email:
        return

    enviar_bucket(arquivos, ano, mes)

    nome_mes =f"{MESES[mes - 1]} de {ano}"
    corpo = (
        f"Olá!\n\n"
        f"Seguem as apresentações de pós-venda do Instagram referentes a {nome_mes}.\n\n"
        + "\n".join(resumo) +
        f"\n\nForam analisados {total} posts do mês; {sem_parceiro} não tinham a marca de "
        f"nenhum parceiro no rodapé.\n\n"
        f"Atenciosamente,\n"
        f"Equipe Automação"
    )
    enviar_email(arquivos, f"Pós-venda Instagram - {nome_mes}", corpo)
    print("E-mail enviado.")


if __name__ == "__main__":
    main()
