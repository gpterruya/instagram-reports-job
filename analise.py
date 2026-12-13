"""
Números e frases do relatório de um parceiro.

As frases seguem o handoff do relatório: só afirmam o que os números mostram,
não criam taxa de engajamento e tratam alcance total como soma dos alcances.
"""

from collections import OrderedDict

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
               "sexta-feira", "sábado", "domingo"]
DIAS_SEMANA_PLURAL = ["segundas-feiras", "terças-feiras", "quartas-feiras",
                      "quintas-feiras", "sextas-feiras", "sábados", "domingos"]

# (artigo + nome, plural) por tipo de mídia
TIPOS = {
    "IMAGE": ("Imagem", "A imagem", "imagens"),
    "CAROUSEL_ALBUM": ("Carrossel", "O carrossel", "carrosséis"),
    "VIDEO": ("Vídeo", "O vídeo", "vídeos"),
}

FAIXAS_IDADE = ["13-17", "18-24", "25-34", "35-44", "45-54", "55-64", "65+"]


def num(n):
    return f"{round(n):,}".replace(",", ".")


def pct(parte, total):
    if not total:
        return "0,0%"
    return f"{parte / total * 100:.1f}%".replace(".", ",")


def lista(itens):
    itens = list(itens)
    if len(itens) <= 1:
        return "".join(itens)
    return ", ".join(itens[:-1]) + " e " + itens[-1]


def tipo_nome(post):
    return TIPOS.get(post["tipo"], (post["tipo"].title(),) * 2 + ("posts",))[0]


def post_id(post):
    return f"{post['dia']} · nº {post['ordem']}"


def post_desc(post, inicio=True):
    """Ex.: 'A imagem nº 13 de 20/11' (ou 'a imagem ...' no meio da frase)."""
    artigo = TIPOS.get(post["tipo"], ("", "O post", ""))[1]
    if not inicio:
        artigo = artigo[0].lower() + artigo[1:]
    return f"{artigo} nº {post['ordem']} de {post['dia']}"


def ordinal(n):
    return {1: "maior", 2: "segundo maior", 3: "terceiro maior"}.get(n, f"{n}º maior")


def descrever_dias(datas):
    """'às sextas-feiras' quando todas as datas caem no mesmo dia da semana."""
    dias_semana = {d.weekday() for d in datas}
    if len(dias_semana) == 1:
        indice = dias_semana.pop()
        artigo = "aos" if indice >= 5 else "às"
        return f"{artigo} {DIAS_SEMANA_PLURAL[indice]}", DIAS_SEMANA_PLURAL[indice]
    return "nas datas da parceria", "datas"


def montar_posts(posts):
    """Numera os posts por dia (nº 1 = mais antigo do dia)."""
    por_dia = OrderedDict()

    for post in sorted(posts, key=lambda p: p["data"]):
        por_dia.setdefault(post["data"].date(), []).append(post)

    for lista_dia in por_dia.values():
        for i, post in enumerate(lista_dia, start=1):
            post["ordem"] = i
            post["dia"] = post["data"].strftime("%d/%m")

    return por_dia


def resumo_demografia(demografia):
    total = sum(l["quantidade"] for l in demografia)

    sexo = {}
    idade = {faixa: 0 for faixa in FAIXAS_IDADE}

    for l in demografia:
        sexo[l["sexo"]] = sexo.get(l["sexo"], 0) + l["quantidade"]
        idade[l["idade"]] = idade.get(l["idade"], 0) + l["quantidade"]

    ordem_sexo = ["Feminino", "Masculino", "Não informado"]
    sexo = [(s, sexo.get(s, 0)) for s in ordem_sexo if sexo.get(s)]
    idade = [(faixa, n) for faixa, n in idade.items() if n]

    sexo_top = max(sexo, key=lambda s: s[1]) if sexo else ("", 0)
    idade_top = max(idade, key=lambda i: i[1]) if idade else ("", 0)

    return {
        "total": total,
        "sexo": sexo,
        "idade": idade,
        "sexo_top": sexo_top,
        "idade_top": idade_top,
    }


def analisar(parceiro, posts, demografia, ano, mes):
    por_dia = montar_posts(posts)
    datas = list(por_dia.keys())
    n = len(posts)

    alcance_total = sum(p["alcance"] for p in posts)
    likes_total = sum(p["likes"] for p in posts)
    comentarios_total = sum(p["comentarios"] for p in posts)

    media_alcance = alcance_total / n
    media_likes = likes_total / n
    media_comentarios = comentarios_total / n

    por_alcance = sorted(posts, key=lambda p: p["alcance"], reverse=True)
    por_likes = sorted(posts, key=lambda p: p["likes"], reverse=True)
    por_comentarios = sorted(posts, key=lambda p: p["comentarios"], reverse=True)

    acima_media = sum(1 for p in posts if p["alcance"] > media_alcance)

    dias = []
    for data, lista_dia in por_dia.items():
        tipos = OrderedDict()
        for p in lista_dia:
            tipos[p["tipo"]] = tipos.get(p["tipo"], 0) + 1
        dias.append({
            "data": data,
            "rotulo": data.strftime("%d/%m"),
            "posts": lista_dia,
            "alcance": sum(p["alcance"] for p in lista_dia),
            "likes": sum(p["likes"] for p in lista_dia),
            "comentarios": sum(p["comentarios"] for p in lista_dia),
            "tipos": tipos,
        })

    nome_mes = MESES[mes - 1]
    texto_dias, plural_dias = descrever_dias(datas)

    dados = {
        "parceiro": parceiro,
        "ano": ano,
        "mes": mes,
        "nome_mes": nome_mes,
        "mes_ano": f"{nome_mes.capitalize()} de {ano}",
        "rodape": f"Relatório de Redes Sociais — Vi.Ca x {parceiro['nome']} | "
                  f"{nome_mes.capitalize()}/{ano}",
        "texto_dias": texto_dias,
        "plural_dias": plural_dias,
        "datas_curtas": lista([d.strftime("%d") for d in datas[:-1]]
                              + [datas[-1].strftime("%d/%m/%Y")]),
        "posts": posts,
        "dias": dias,
        "n": n,
        "alcance_total": alcance_total,
        "likes_total": likes_total,
        "comentarios_total": comentarios_total,
        "media_alcance": media_alcance,
        "media_likes": media_likes,
        "media_comentarios": media_comentarios,
        "por_alcance": por_alcance,
        "por_likes": por_likes,
        "por_comentarios": por_comentarios,
        "acima_media": acima_media,
        "demografia": resumo_demografia(demografia),
    }

    dados["aprendizados"] = aprendizados(dados)
    dados["conclusao"] = conclusao(dados)
    return dados


def aprendizados(d):
    n = d["n"]
    top = d["por_alcance"][0]
    top_likes = d["por_likes"][0]
    top_coment = d["por_comentarios"][0]
    itens = []

    vezes = top["alcance"] / d["media_alcance"] if d["media_alcance"] else 0
    texto = (f"{post_desc(top)} registrou {num(top['alcance'])} de alcance, "
             f"o maior entre as {n} publicações")
    if vezes >= 1.5:
        texto += f" e {vezes:.1f} vezes a média do período.".replace(".", ",", 1)
    else:
        texto += "."
    itens.append(("Alcance", texto))

    k = min(3, n)
    soma_top = sum(p["alcance"] for p in d["por_alcance"][:k])
    itens.append(("Concentração", (
        f"Os {k} maiores alcances somaram {num(soma_top)}, "
        f"{pct(soma_top, d['alcance_total'])} do total. "
        f"{d['acima_media']} das {n} publicações ficaram acima da média de "
        f"{num(d['media_alcance'])}."
    )))

    if top_likes is top:
        segundo = d["por_likes"][1] if n > 1 else None
        texto = (f"A mesma publicação recebeu {num(top_likes['likes'])} likes, "
                 f"{pct(top_likes['likes'], d['likes_total'])} do total.")
        if segundo:
            texto += f" {post_desc(segundo)} veio em seguida, com {num(segundo['likes'])}."
    else:
        texto = (f"{post_desc(top_likes)} recebeu {num(top_likes['likes'])} likes, "
                 f"o maior número do mês ({pct(top_likes['likes'], d['likes_total'])} do total).")
    itens.append(("Likes", texto))

    posicao = d["por_alcance"].index(top_coment) + 1
    texto = (f"{post_desc(top_coment)} recebeu {num(top_coment['comentarios'])} comentários, "
             f"o maior número do mês ({pct(top_coment['comentarios'], d['comentarios_total'])} do total)")
    if top_coment is top:
        texto += " e também liderou em alcance."
    elif posicao <= 3:
        texto += f", e teve o {ordinal(posicao)} alcance ({num(top_coment['alcance'])})."
    else:
        texto += "."
    itens.append(("Comentários", texto))

    demo = d["demografia"]
    if demo["total"]:
        faixa, qtd = demo["idade_top"]
        sexo, qtd_sexo = demo["sexo_top"]
        grupo = {"Feminino": "mulheres", "Masculino": "homens"}.get(sexo, "seguidores sem gênero informado")
        itens.append(("Seguidores", (
            f"A faixa de {faixa.replace('-', '–')} anos é predominante na base atual "
            f"({pct(qtd, demo['total'])}), e {grupo} representam "
            f"{pct(qtd_sexo, demo['total'])} dos seguidores."
        )))

    return itens


def conclusao(d):
    top = d["por_alcance"][0]
    top_likes = d["por_likes"][0]
    top_coment = d["por_comentarios"][0]

    dia_top = max(d["dias"], key=lambda x: x["alcance"])
    qtd_dias = len(d["dias"])
    if d["plural_dias"] == "datas":
        unidade = f"{qtd_dias} data" + ("s" if qtd_dias > 1 else "")
    else:
        indice = DIAS_SEMANA_PLURAL.index(d["plural_dias"])
        singular = DIAS_SEMANA[indice] if qtd_dias == 1 else d["plural_dias"]
        unidade = f"{qtd_dias} {singular}"

    mes = (f"{d['nome_mes'].capitalize()} somou {d['n']} publicações em {unidade}.")
    if qtd_dias > 1:
        mes += (f" {dia_top['rotulo']} concentrou {pct(dia_top['alcance'], d['alcance_total'])} "
                f"do alcance somado.")

    lideres = []
    if top_likes is top:
        lideres.append(f"{post_desc(top)} liderou em alcance e em likes.")
    else:
        lideres.append(f"{post_desc(top)} liderou em alcance; "
                       f"{post_desc(top_likes, inicio=False)}, em likes.")
    if top_coment is top:
        lideres.append("A mesma publicação também liderou em comentários.")
    else:
        lideres.append(f"{post_desc(top_coment)} liderou em comentários.")

    demo = d["demografia"]
    seguidores = ""
    if demo["total"]:
        sexo, qtd_sexo = demo["sexo_top"]
        faixa, qtd = demo["idade_top"]
        adjetivo = {"Feminino": "feminina", "Masculino": "masculina"}.get(sexo)
        if adjetivo:
            seguidores = (f"A base atual é majoritariamente {adjetivo} "
                          f"({pct(qtd_sexo, demo['total'])}), ")
        else:
            seguidores = "Na base atual, "
        seguidores += (f"com predominância da faixa de {faixa.replace('-', '–')} anos "
                       f"({pct(qtd, demo['total'])}).")

    return [("O mês", mes), ("Destaques", " ".join(lideres)), ("Seguidores", seguidores)]
