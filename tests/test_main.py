import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pptx import Presentation

from analise import analisar, num, pct
from deck import gerar_deck
from instagram import TZ, parse_timestamp, urls_imagens
from main import mes_referencia, periodo
from parceiros import parceiro_no_texto


# ------------------------------------------------------------ datas

def test_mes_referencia_padrao_e_mes_anterior():
    assert mes_referencia(hoje=datetime(2027, 1, 1, 8, tzinfo=TZ)) == (2026, 12)
    assert mes_referencia(hoje=datetime(2026, 12, 1, 8, tzinfo=TZ)) == (2026, 11)


def test_mes_referencia_informado():
    assert mes_referencia("2026-10") == (2026, 10)


def test_periodo_cobre_o_mes_inteiro():
    inicio, fim = periodo(2026, 12)
    assert inicio == datetime(2026, 12, 1, tzinfo=TZ)
    assert fim == datetime(2026, 12, 31, 23, 59, 59, tzinfo=TZ)


def test_parse_timestamp_converte_para_sao_paulo():
    data = parse_timestamp("2026-11-02T00:04:09+0000")
    assert (data.day, data.hour) == (1, 21)


# ------------------------------------------------------------ parceiros

def test_identifica_parceiros_pelo_rodape():
    assert parceiro_no_texto("vi.ca + budz @budz.app") == "budz"
    assert parceiro_no_texto("LONGEVDOG Mais anos de carinho @fauzipet") == "longevdog"
    assert parceiro_no_texto("PETFOOD solution PFS @petfoodsolutioneco") == "petfood_solution"
    assert parceiro_no_texto("Pet Food\nSolution") == "petfood_solution"
    assert parceiro_no_texto("VCR x PEPFOOD BS SSolution kg de racao") == "petfood_solution"


def test_post_sem_parceiro():
    assert parceiro_no_texto("quem adota muda vidas @adotevica") is None
    assert parceiro_no_texto("") is None


def test_urls_imagens_por_tipo():
    assert urls_imagens({"media_type": "IMAGE", "media_url": "a"}) == ["a"]
    assert urls_imagens({"media_type": "VIDEO", "thumbnail_url": "capa"}) == ["capa"]
    carrossel = {"media_type": "CAROUSEL_ALBUM", "children": {"data": [
        {"media_type": "IMAGE", "media_url": "1"},
        {"media_type": "VIDEO", "thumbnail_url": "2"},
    ]}}
    assert urls_imagens(carrossel) == ["1", "2"]


# ------------------------------------------------------------ análise

def _post(dia, minuto, tipo, alcance, likes, comentarios):
    return {
        "data": datetime(2026, 11, dia, 10, tzinfo=TZ) + timedelta(minutes=minuto),
        "tipo": tipo,
        "alcance": alcance,
        "likes": likes,
        "comentarios": comentarios,
        "link": f"https://www.instagram.com/p/{dia}{minuto}/",
        "imagem": None,
    }


POSTS = [
    _post(6, 0, "IMAGE", 20000, 500, 10),
    _post(6, 5, "CAROUSEL_ALBUM", 60000, 3000, 80),
    _post(13, 0, "IMAGE", 15000, 300, 0),
    _post(13, 5, "IMAGE", 900000, 50000, 400),
    _post(20, 0, "VIDEO", 30000, 900, 25),
    _post(20, 5, "CAROUSEL_ALBUM", 45000, 1200, 30),
    _post(27, 0, "IMAGE", 12000, 200, 3),
]

DEMOGRAFIA = [
    {"sexo": "Feminino", "idade": "25-34", "quantidade": 700},
    {"sexo": "Feminino", "idade": "35-44", "quantidade": 300},
    {"sexo": "Masculino", "idade": "25-34", "quantidade": 200},
    {"sexo": "Não informado", "idade": "18-24", "quantidade": 100},
]


def _dados():
    posts = [dict(p) for p in POSTS]
    return analisar({"slug": "budz", "nome": "Budz"}, posts, DEMOGRAFIA, 2026, 11)


def test_formatos_numericos():
    assert num(4924480) == "4.924.480"
    assert num(57261.4) == "57.261"
    assert pct(1, 3) == "33,3%"


def test_totais_e_medias():
    d = _dados()
    assert d["n"] == 7
    assert d["alcance_total"] == 1082000
    assert d["likes_total"] == 56100
    assert d["comentarios_total"] == 548
    assert d["acima_media"] == 1
    assert [dia["rotulo"] for dia in d["dias"]] == ["06/11", "13/11", "20/11", "27/11"]


def test_numera_posts_dentro_do_dia():
    d = _dados()
    assert [(p["dia"], p["ordem"]) for p in d["dias"][1]["posts"]] == [("13/11", 1), ("13/11", 2)]


def test_descreve_dias_da_semana():
    d = _dados()
    assert d["texto_dias"] == "às sextas-feiras"
    assert d["datas_curtas"] == "06, 13, 20 e 27/11/2026"


def test_aprendizados_citam_o_post_certo():
    d = _dados()
    textos = dict(d["aprendizados"])
    assert textos["Alcance"].startswith("A imagem nº 2 de 13/11 registrou 900.000 de alcance")
    assert textos["Likes"].startswith("A mesma publicação recebeu 50.000 likes")
    assert "também liderou em alcance" in textos["Comentários"]
    assert "25–34 anos" in textos["Seguidores"]
    assert "mulheres representam 76,9%" in textos["Seguidores"]


def test_nao_cria_taxa_de_engajamento():
    d = _dados()
    todos = " ".join(t for _, t in d["aprendizados"] + d["conclusao"]).lower()
    assert "taxa" not in todos
    assert "engajamento" not in todos


# ------------------------------------------------------------ deck

def test_gera_deck(tmp_path):
    caminho = gerar_deck(_dados(), str(tmp_path / "deck.pptx"))
    slides = Presentation(caminho).slides

    # capa, visão geral, por dia, alcance, ranking, engajamento, perfil,
    # aprendizados, conclusão e 4 anexos (sem imagens, não há slide de destaques)
    assert len(slides) == 13

    textos = " ".join(
        shape.text_frame.text
        for slide in slides for shape in slide.shapes if shape.has_text_frame
    )
    assert "Budz —" in textos
    assert "1.082.000" in textos
    assert "Conclusão executiva" in textos
