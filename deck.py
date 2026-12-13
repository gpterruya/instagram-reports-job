"""
Gera o deck de pós-venda de um parceiro em PPTX.

Reproduz o template "Pós-venda Instagram" do Design (1920x1080): fundo creme,
faixas de textura colorida, títulos em Rockwell, números em Gill Sans Ultra Bold.
As medidas abaixo estão em pixels do template; px() converte para EMU.
"""

import io
import math
import os
import re

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

from analise import DIAS_SEMANA, DIAS_SEMANA_PLURAL, TIPOS, num, pct, post_id, tipo_nome

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

LARGURA, ALTURA = 1920, 1080
MARGEM_X = 96
CONTEUDO_W = LARGURA - 2 * MARGEM_X
TOPO_CONTEUDO = 282
FIM_CONTEUDO = 970
RODAPE_Y = 1006

TINTA = "4D4D4D"
SUAVE = "5E5353"
CREME = "F9F2E4"
VERDE_ESCURO = "416847"
LINHA_CLARA = "D3CE92"

CORPO = "Calibri"
TITULO = "Rockwell"
DISPLAY = "Gill Sans Ultra Bold"
SCRIPT = "Segoe Script"

# Largura média de um caractere, em fração do tamanho da fonte
LARGURA_FONTE = {CORPO: 0.47, TITULO: 0.55, DISPLAY: 0.8, SCRIPT: 0.62}

# Textura e cor sólida de cada data, na ordem
CORES_DIAS = [
    ("tx-verde.png", "25AA94"),
    ("tx-azul.png", "547193"),
    ("tx-ocre.png", "996D17"),
    ("tx-lilas.png", "9871AF"),
    ("tx-laranja.png", "F05A23"),
]


def px(valor):
    return Emu(int(round(valor * 6350)))


def ajustar(texto, base, largura, fonte=DISPLAY):
    """Maior tamanho (até base) em que o texto cabe numa linha."""
    estimado = LARGURA_FONTE[fonte] * max(len(texto), 1)
    return min(base, largura / estimado)


def ajustar_paragrafo(texto, base, largura, altura, fonte=CORPO, entrelinha=1.4):
    """Maior tamanho (até base) em que o texto cabe na caixa."""
    tamanho = base
    while tamanho > 16:
        por_linha = max(1, int(largura / (LARGURA_FONTE[fonte] * tamanho)))
        linhas = math.ceil(len(texto) / por_linha)
        if linhas * tamanho * entrelinha <= altura:
            break
        tamanho -= 1
    return tamanho


def asset(nome):
    return os.path.join(ASSETS, nome)


def contar_tipo(tipo, quantidade):
    """Ex.: '12 imagens', '1 carrossel'."""
    nome, _, plural = TIPOS.get(tipo, (tipo.title(), "", tipo.lower()))
    return f"{quantidade} {plural if quantidade > 1 else nome.lower()}"


class Deck:

    def __init__(self, dados):
        self.d = dados
        self.prs = Presentation()
        self.prs.slide_width = px(LARGURA)
        self.prs.slide_height = px(ALTURA)
        self._vazio = self.prs.slide_layouts[6]
        self._cor_links(TINTA)

    def _cor_links(self, cor):
        """O PowerPoint pinta links com a cor de hyperlink do tema; usa a cor do texto."""
        tema = self.prs.slide_master.part.part_related_by(RT.THEME)
        xml = tema.blob.decode("utf-8")
        for tag in ("hlink", "folHlink"):
            xml = re.sub(rf"<a:{tag}>.*?</a:{tag}>",
                         f'<a:{tag}><a:srgbClr val="{cor}"/></a:{tag}>', xml, flags=re.S)
        tema._blob = xml.encode("utf-8")

    # ------------------------------------------------------------ primitivas

    def novo_slide(self, fundo="bg-creme.jpg"):
        slide = self.prs.slides.add_slide(self._vazio)
        slide.shapes.add_picture(asset(fundo), 0, 0, px(LARGURA), px(ALTURA))
        return slide

    def texto(self, slide, x, y, w, h, conteudo, tam=28, cor=TINTA, fonte=CORPO,
              negrito=False, alinhar="l", ancora="t", entrelinha=None, link=None,
              fundo=None):
        caixa = slide.shapes.add_textbox(px(x), px(y), px(w), px(h))
        quadro = caixa.text_frame
        quadro.word_wrap = True
        quadro.margin_left = quadro.margin_right = 0
        quadro.margin_top = quadro.margin_bottom = 0
        quadro.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE,
                                  "b": MSO_ANCHOR.BOTTOM}[ancora]

        if fundo:
            caixa.fill.solid()
            caixa.fill.fore_color.rgb = RGBColor.from_string(fundo)

        for i, linha in enumerate(str(conteudo).split("\n")):
            paragrafo = quadro.paragraphs[0] if i == 0 else quadro.add_paragraph()
            paragrafo.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER,
                                   "r": PP_ALIGN.RIGHT}[alinhar]
            if entrelinha:
                paragrafo.line_spacing = entrelinha

            run = paragrafo.add_run()
            run.text = linha
            run.font.size = Pt(tam / 2)
            run.font.name = fonte
            run.font.bold = negrito
            run.font.color.rgb = RGBColor.from_string(cor)
            if link:
                run.hyperlink.address = link

        return caixa

    def retangulo(self, slide, x, y, w, h, cor, forma=MSO_SHAPE.RECTANGLE):
        shape = slide.shapes.add_shape(forma, px(x), px(y), px(max(w, 1)), px(max(h, 1)))
        # Remove o estilo padrão do tema (sombra e contorno)
        estilo = shape._element.find(qn("p:style"))
        if estilo is not None:
            shape._element.remove(estilo)
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor.from_string(cor)
        shape.line.fill.background()
        return shape

    def circulo(self, slide, x, y, d, cor, rotulo="", cor_texto=CREME, tam=26):
        shape = self.retangulo(slide, x, y, d, d, cor, MSO_SHAPE.OVAL)
        if rotulo:
            quadro = shape.text_frame
            quadro.margin_left = quadro.margin_right = 0
            quadro.margin_top = quadro.margin_bottom = 0
            quadro.vertical_anchor = MSO_ANCHOR.MIDDLE
            paragrafo = quadro.paragraphs[0]
            paragrafo.alignment = PP_ALIGN.CENTER
            run = paragrafo.add_run()
            run.text = str(rotulo)
            run.font.size = Pt(tam / 2)
            run.font.bold = True
            run.font.name = CORPO
            run.font.color.rgb = RGBColor.from_string(cor_texto)
        return shape

    def textura(self, slide, nome, x, y, w, h):
        return slide.shapes.add_picture(asset(nome), px(x), px(y), px(w), px(h))

    def ilustracao(self, slide, nome, x, w, y=None, base=None):
        with Image.open(asset(nome)) as imagem:
            h = w * imagem.height / imagem.width
        if y is None:
            y = ALTURA - base - h
        return slide.shapes.add_picture(asset(nome), px(x), px(y), px(w), px(h))

    def linha_tracejada(self, slide, x1, x2, y, cor=TINTA, espessura=3):
        linha = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, px(x1), px(y), px(x2), px(y))
        linha.line.color.rgb = RGBColor.from_string(cor)
        linha.line.width = px(espessura)
        linha.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        return linha

    def cabecalho(self, slide, rotulo, titulo, subtitulo=None, largura=CONTEUDO_W, cor=TINTA,
                  cor_sub=SUAVE):
        self.texto(slide, MARGEM_X, 80, largura, 34, rotulo, 28, cor, negrito=True)
        self.texto(slide, MARGEM_X, 124, largura, 70, titulo,
                   ajustar(titulo, 60, largura, TITULO), cor, TITULO, negrito=True)
        if subtitulo:
            self.texto(slide, MARGEM_X, 200, largura, 34, subtitulo, 28, cor_sub)

    def rodape(self, slide, cor=SUAVE):
        numero = len(self.prs.slides)
        self.texto(slide, MARGEM_X, RODAPE_Y, 1400, 30, self.d["rodape"], 22, cor)
        self.texto(slide, LARGURA - MARGEM_X - 100, RODAPE_Y, 100, 30, numero, 22, cor,
                   negrito=True, alinhar="r")

    def cor_dia(self, indice):
        return CORES_DIAS[indice % len(CORES_DIAS)]

    # ------------------------------------------------------------ slides

    def capa(self):
        d = self.d
        s = self.novo_slide()

        self.ilustracao(s, "il-sol.png", 1000, 150, y=72)
        self.ilustracao(s, "il-coracao-rosa.png", 860, 120, base=96)
        self.ilustracao(s, "il-estrela-azul.png", 1110, 56, y=300)

        # Coluna da esquerda, centralizada na altura: logo, título, mês e datas
        x, largura = 128, 1000
        titulo = f"{d['parceiro']['nome']} —\nPós-venda Instagram"
        tam_titulo = ajustar(max(titulo.split("\n"), key=len), 76, largura, TITULO)
        tam_mes = ajustar(d["mes_ano"], 64, largura, SCRIPT)
        altura_logo = 560 * 680 / 2250
        total = altura_logo + 96 + 2 * tam_titulo * 1.08 + 20 + tam_mes * 1.4 + 28 + 40
        y = (ALTURA - total) / 2

        s.shapes.add_picture(asset("vica-logo.png"), px(x - 16), px(y), px(560))
        y += altura_logo + 96
        self.texto(s, x, y, largura, 2 * tam_titulo * 1.08, titulo, tam_titulo, fonte=TITULO,
                   negrito=True, entrelinha=1.08)
        y += 2 * tam_titulo * 1.08 + 20
        self.texto(s, x, y, largura, tam_mes * 1.4, d["mes_ano"], tam_mes, "547193", SCRIPT)
        y += tam_mes * 1.4 + 28
        self.texto(s, x, y, largura, 40,
                   f"Publicações {d['texto_dias']} · {d['datas_curtas']}", 30, SUAVE)

        dias = d["dias"]
        coluna_x, coluna_w = LARGURA - 128 - 600, 600
        h = min(150, (880 - 58 - (len(dias) - 1) * 24) / len(dias))
        total = 34 + 24 + len(dias) * h + (len(dias) - 1) * 24
        y = (ALTURA - total) / 2

        titulo_dias = d["plural_dias"].capitalize() + " analisad" + (
            "as" if d["plural_dias"].endswith(("feiras", "datas")) else "os")
        self.texto(s, coluna_x, y, coluna_w, 34, titulo_dias, 28, negrito=True)
        y += 58

        for i, dia in enumerate(dias):
            textura, _ = self.cor_dia(i)
            self.textura(s, textura, coluna_x, y, coluna_w, h)
            tam = ajustar(dia["rotulo"], 80 * h / 150, 330)
            self.texto(s, coluna_x + 44, y, 360, h, dia["rotulo"], tam, CREME, DISPLAY, ancora="m")
            qtd = len(dia["posts"])
            self.texto(s, coluna_x + coluna_w - 244, y, 200, h,
                       f"{qtd} post" + ("s" if qtd > 1 else ""), 28, CREME,
                       negrito=True, alinhar="r", ancora="m")
            y += h + 24

    def visao_geral(self):
        d = self.d
        s = self.novo_slide()
        self.cabecalho(s, "Resultados", "Visão geral do período",
                       f"Indicadores das {d['n']} publicações feitas {d['texto_dias']} "
                       f"de {d['nome_mes']}")

        topo, altura, gap = TOPO_CONTEUDO, FIM_CONTEUDO - TOPO_CONTEUDO, 28
        unidade = (CONTEUDO_W - 2 * gap) / 3.15
        largura_grande, largura = unidade * 1.15, unidade
        altura_linha = (altura - gap) / 2

        x = MARGEM_X
        self.textura(s, "tx-verde.png", x, topo, largura_grande, altura)
        self.texto(s, x + 64, topo + 60, largura_grande - 128, 42, "Alcance total", 34, CREME,
                   negrito=True)
        valor = num(d["alcance_total"])
        tam = ajustar(valor, 84, largura_grande - 128)
        self.texto(s, x + 64, topo + altura - 60 - 110 - 20 - tam, largura_grande - 128, tam * 1.1,
                   valor, tam, CREME, DISPLAY)
        self.texto(s, x + 64, topo + altura - 60 - 110, largura_grande - 128, 110,
                   "Soma do alcance das publicações. Não equivale necessariamente a "
                   "usuários únicos no período.", 27, CREME, negrito=True, entrelinha=1.3)

        cards = [
            ("tx-azul.png", "Posts analisados", num(d["n"]), None),
            ("tx-ocre.png", "Média de alcance por post", num(d["media_alcance"]), None),
            ("tx-lilas.png", "Likes", num(d["likes_total"]),
             f"média de {num(d['media_likes'])} por post"),
            ("tx-laranja.png", "Comentários", num(d["comentarios_total"]),
             f"média de {num(d['media_comentarios'])} por post"),
        ]
        for i, (textura, rotulo, valor, sub) in enumerate(cards):
            cx = x + largura_grande + gap + (i % 2) * (largura + gap)
            cy = topo + (i // 2) * (altura_linha + gap)
            self.textura(s, textura, cx, cy, largura, altura_linha)
            self.texto(s, cx + 52, cy + 44, largura - 104, 80, rotulo, 30, CREME, negrito=True)
            tam = ajustar(valor, 92, largura - 104)
            base = cy + altura_linha - 44
            if sub:
                self.texto(s, cx + 52, base - 32, largura - 104, 32, sub, 26, CREME, negrito=True)
                base -= 40
            self.texto(s, cx + 52, base - tam * 1.1, largura - 104, tam * 1.1, valor, tam, CREME,
                       DISPLAY, ancora="b")

        self.rodape(s)

    def por_dia(self):
        d = self.d
        dias = d["dias"]
        if d["plural_dias"] in DIAS_SEMANA_PLURAL:
            singular = DIAS_SEMANA[DIAS_SEMANA_PLURAL.index(d["plural_dias"])]
        else:
            singular = "data"

        for inicio in range(0, len(dias), 5):
            grupo = dias[inicio:inicio + 5]
            s = self.novo_slide()
            self.cabecalho(s, "Publicações", f"Publicações por {singular}",
                           "Análise complementar: soma das publicações de cada data. "
                           "Os rankings a seguir são por publicação.")

            y = 278
            self.texto(s, MARGEM_X, y, CONTEUDO_W, 32,
                       f"Participação no alcance total ({num(d['alcance_total'])})", 26,
                       negrito=True)
            y += 48
            livre = CONTEUDO_W - 4 * (len(dias) - 1)
            x = MARGEM_X
            for i, dia in enumerate(dias):
                _, cor = self.cor_dia(i)
                w = livre * dia["alcance"] / d["alcance_total"] if d["alcance_total"] else 0
                self.retangulo(s, x, y, w, 64, cor)
                if w >= 110:
                    self.texto(s, x + 20, y, w - 20, 64, pct(dia["alcance"], d["alcance_total"]),
                               28, CREME, negrito=True, ancora="m")
                x += w + 4

            y += 64 + 44
            colunas = len(grupo)
            largura = (CONTEUDO_W - (colunas - 1) * 36) / colunas
            for j, dia in enumerate(grupo):
                textura, _ = self.cor_dia(inicio + j)
                cx = MARGEM_X + j * (largura + 36)
                self.textura(s, textura, cx, y, largura, 150)
                self.texto(s, cx + 40, y, largura - 60, 150, dia["rotulo"],
                           ajustar(dia["rotulo"], 72, largura - 80), CREME, DISPLAY, ancora="m")

                qtd = len(dia["posts"])
                self.texto(s, cx + 8, y + 178, largura - 16, 40,
                           f"{qtd} publicaç" + ("ões" if qtd > 1 else "ão"), 32, negrito=True)
                tipos = " · ".join(contar_tipo(t, q) for t, q in dia["tipos"].items())
                self.texto(s, cx + 8, y + 218, largura - 16, 32, tipos, 26, SUAVE)

                self.texto(s, cx + 8, y + 278, largura - 16, 32, "Alcance somado", 26, SUAVE)
                self.texto(s, cx + 8, y + 312, largura - 16, 56, num(dia["alcance"]),
                           ajustar(num(dia["alcance"]), 48, largura - 16, TITULO), fonte=TITULO,
                           negrito=True)

                meia = (largura - 16) / 2
                for k, (rotulo, valor) in enumerate([("Likes", dia["likes"]),
                                                     ("Comentários", dia["comentarios"])]):
                    self.texto(s, cx + 8 + k * meia, y + 398, meia, 32, rotulo, 26, SUAVE)
                    self.texto(s, cx + 8 + k * meia, y + 432, meia, 46, num(valor),
                               ajustar(num(valor), 38, meia - 10, CORPO), negrito=True)

            self.rodape(s)

    def destaques(self):
        d = self.d
        com_imagem = [p for p in d["por_alcance"] if p.get("imagem")][:3]
        if not com_imagem:
            return

        s = self.novo_slide()
        self.cabecalho(s, "Publicações", "Destaques do mês",
                       f"As publicações com maior alcance entre as {d['n']} analisadas")

        altura = 600
        tamanhos = []
        for post in com_imagem:
            with Image.open(io.BytesIO(post["imagem"])) as imagem:
                tamanhos.append(altura * imagem.width / imagem.height)

        gap = 56
        x = (LARGURA - sum(tamanhos) - gap * (len(tamanhos) - 1)) / 2
        for post, largura in zip(com_imagem, tamanhos):
            posicao = d["por_alcance"].index(post) + 1
            s.shapes.add_picture(io.BytesIO(post["imagem"]), px(x), px(TOPO_CONTEUDO),
                                 px(largura), px(altura))
            rotulo = ("Maior alcance" if posicao == 1 else f"{posicao}º maior alcance")
            self.texto(s, x - 60, TOPO_CONTEUDO + altura + 18, largura + 120, 34,
                       f"{rotulo} · {post_id(post)}", 28, negrito=True, alinhar="c",
                       link=post["link"])
            self.texto(s, x - 60, TOPO_CONTEUDO + altura + 54, largura + 120, 30,
                       f"{num(post['alcance'])} de alcance · {num(post['likes'])} likes", 24, SUAVE,
                       alinhar="c")
            x += largura + gap

        self.rodape(s)

    def alcance_por_publicacao(self):
        d = self.d
        s = self.novo_slide()
        self.cabecalho(s, "Publicações", "Alcance de cada publicação",
                       f"{d['n']} publicações, em ordem de publicação dentro de cada data",
                       largura=900)

        maior, menor = d["por_alcance"][0], d["por_alcance"][-1]
        estatisticas = [
            ("Maior", num(maior["alcance"]), post_id(maior)),
            ("Menor", num(menor["alcance"]), post_id(menor)),
            ("Acima da média", f"{d['acima_media']} de {d['n']}",
             f"média {num(d['media_alcance'])}"),
        ]
        for i, (rotulo, valor, sub) in enumerate(estatisticas):
            x = LARGURA - MARGEM_X - (3 - i) * 240 - (2 - i) * 48
            self.texto(s, x, 124, 240, 30, rotulo, 24, SUAVE)
            self.texto(s, x, 156, 240, 50, valor, ajustar(valor, 42, 240, TITULO), fonte=TITULO,
                       negrito=True)
            self.texto(s, x, 208, 240, 30, sub, 24, SUAVE)

        eixo_y, altura_max, gap_grupo = 880, 520, 24
        dias = d["dias"]
        maximo = maior["alcance"] or 1
        livre = CONTEUDO_W - (len(dias) - 1) * gap_grupo
        gap_barra = 4 if (livre - (d["n"] - len(dias)) * 4) / d["n"] >= 6 else 2
        largura_barra = min(40, (livre - (d["n"] - len(dias)) * gap_barra) / d["n"])
        top3 = d["por_alcance"][:3]

        x = MARGEM_X
        inicios = []
        for i, dia in enumerate(dias):
            _, cor = self.cor_dia(i)
            inicios.append(x)
            posts = dia["posts"]
            for k, post in enumerate(posts):
                h = max(2, post["alcance"] / maximo * altura_max)
                self.retangulo(s, x, eixo_y - h, largura_barra, h, cor)
                vizinho_maior = any(abs(j - k) <= 3 and q["alcance"] > post["alcance"]
                                    for j, q in enumerate(posts))
                if post in top3 and not vizinho_maior:
                    self.texto(s, x + largura_barra / 2 - 90, eixo_y - h - 38, 180, 30,
                               num(post["alcance"]), 24, negrito=True, alinhar="c")
                x += largura_barra + gap_barra
            x += gap_grupo - gap_barra

        self.retangulo(s, MARGEM_X, eixo_y, CONTEUDO_W, 3, TINTA)
        media_y = eixo_y - d["media_alcance"] / maximo * altura_max
        self.linha_tracejada(s, MARGEM_X, LARGURA - MARGEM_X, media_y)
        rotulo_media = f"média {num(d['media_alcance'])}"
        self.texto(s, LARGURA - MARGEM_X - 190, media_y - 38, 190, 30, rotulo_media, 24,
                   negrito=True, alinhar="r", fundo=CREME)

        larguras = [len(dia["posts"]) * (largura_barra + gap_barra) for dia in dias]
        alinhado = min(larguras) >= 110
        x = MARGEM_X
        for i, dia in enumerate(dias):
            _, cor = self.cor_dia(i)
            lx = inicios[i] if alinhado else x
            self.retangulo(s, lx, eixo_y + 24, 18, 18, cor)
            self.texto(s, lx + 28, eixo_y + 14, 150, 36, dia["rotulo"], 28, negrito=True)
            qtd = len(dia["posts"])
            self.texto(s, lx, eixo_y + 52, 180, 30, f"{qtd} post" + ("s" if qtd > 1 else ""),
                       24, SUAVE)
            x += 200

        self.rodape(s)

    def ranking(self):
        d = self.d
        s = self.novo_slide()
        self.cabecalho(s, "Publicações", "Maiores e menores alcances",
                       f"Ranking por publicação individual, entre as {d['n']} analisadas")

        k_top = min(5, d["n"])
        k_baixo = min(5, d["n"] - k_top)
        colunas = [("5 maiores alcances" if k_top == 5 else f"{k_top} maiores alcances",
                    "25AA94", VERDE_ESCURO, CREME,
                    [(i + 1, p) for i, p in enumerate(d["por_alcance"][:k_top])])]
        if k_baixo:
            baixos = d["por_alcance"][-k_baixo:][::-1]
            colunas.append((f"{k_baixo} menores alcances", "A59A9A", LINHA_CLARA, TINTA,
                            [(d["n"] - i, p) for i, p in enumerate(baixos)]))

        largura = (CONTEUDO_W - 72) / 2
        for c, (titulo, cor_ponto, cor_circulo, cor_numero, itens) in enumerate(colunas):
            x = MARGEM_X + c * (largura + 72)
            y = 282
            self.circulo(s, x, y + 10, 20, cor_ponto)
            self.texto(s, x + 36, y, largura - 36, 40, titulo, 32, negrito=True)
            self.retangulo(s, x, y + 58, largura, 3, TINTA)

            altura_linha = (FIM_CONTEUDO - (y + 61)) / 5
            ly = y + 61
            for posicao, post in itens:
                self.circulo(s, x + 8, ly + (altura_linha - 60) / 2, 60, cor_circulo, posicao,
                             cor_numero)
                self.texto(s, x + 104, ly + altura_linha / 2 - 40, largura - 380, 38,
                           f"{post_id(post)} ↗", 30, negrito=True, link=post["link"])
                self.texto(s, x + 104, ly + altura_linha / 2 + 2, largura - 300, 32,
                           f"{tipo_nome(post)} · {num(post['likes'])} likes · "
                           f"{num(post['comentarios'])} comentários", 24, SUAVE)
                self.texto(s, x + largura - 268, ly, 260, altura_linha, num(post["alcance"]), 46,
                           fonte=TITULO, negrito=True, alinhar="r", ancora="m")
                self.retangulo(s, x, ly + altura_linha - 2, largura, 2, LINHA_CLARA)
                ly += altura_linha

        self.rodape(s)

    def engajamento(self):
        d = self.d
        s = self.novo_slide()
        self.cabecalho(s, "Engajamento", "Likes e comentários", "Valores absolutos por publicação")

        largura = (CONTEUDO_W - 80) / 2
        k = min(5, d["n"])

        menor_likes = d["por_likes"][-1]
        soma_likes = sum(p["likes"] for p in d["por_likes"][:k])
        nota_likes = (f"Juntas, as {k} somam {num(soma_likes)} likes, "
                      f"{pct(soma_likes, d['likes_total'])} do total. Menor valor do mês: "
                      f"{num(menor_likes['likes'])} likes ({post_id(menor_likes)}).")

        soma_coment = sum(p["comentarios"] for p in d["por_comentarios"][:k])
        sem_coment = sum(1 for p in d["posts"] if p["comentarios"] == 0)
        nota_coment = (f"Juntas, as {k} somam {num(soma_coment)} comentários, "
                       f"{pct(soma_coment, d['comentarios_total'])} do total. ")
        if sem_coment == 1:
            nota_coment += "1 publicação não recebeu comentários."
        elif sem_coment:
            nota_coment += f"{sem_coment} publicações não receberam comentários."
        else:
            nota_coment += ("Todas as publicações receberam comentários; o menor valor foi "
                            f"{num(d['por_comentarios'][-1]['comentarios'])}.")

        blocos = [
            (num(d["media_likes"]), VERDE_ESCURO, "likes por post, em média",
             f"{k} publicações com mais likes", d["por_likes"][:k], "likes", "77E0BD", "25AA94",
             nota_likes),
            (num(d["media_comentarios"]), "547193", "comentários por post, em média",
             f"{k} publicações com mais comentários", d["por_comentarios"][:k], "comentarios",
             "AFC4E2", "547193", nota_coment),
        ]

        for c, (media, cor_media, legenda, titulo, posts, campo, trilho, barra, nota) in enumerate(blocos):
            x = MARGEM_X + c * (largura + 80)
            y = 278
            tam = ajustar(media, 84, 300)
            self.texto(s, x, y, 320, 92, media, tam, cor_media, DISPLAY, ancora="b")
            self.texto(s, x + 20 + LARGURA_FONTE[DISPLAY] * tam * len(media), y + 40, 520, 52,
                       legenda, 30, SUAVE, ancora="b")
            self.retangulo(s, x, y + 116, largura, 3, TINTA)
            self.texto(s, x, y + 146, largura, 38, titulo, 30, negrito=True)

            maximo = posts[0][campo] or 1
            topo_linhas, fim_linhas = y + 210, FIM_CONTEUDO - 96
            altura_linha = (fim_linhas - topo_linhas) / 5
            trilho_x, trilho_w = x + 250, largura - 250 - 150
            for i, post in enumerate(posts):
                ly = topo_linhas + i * altura_linha + (altura_linha - 44) / 2
                self.texto(s, x, ly, 230, 44, post_id(post), 26, negrito=True, ancora="m",
                           link=post["link"])
                self.retangulo(s, trilho_x, ly, trilho_w, 44, trilho)
                self.retangulo(s, trilho_x, ly, trilho_w * post[campo] / maximo, 44, barra)
                self.texto(s, x + largura - 130, ly, 130, 44, num(post[campo]), 32, negrito=True,
                           alinhar="r", ancora="m")

            self.texto(s, x, FIM_CONTEUDO - 86, largura, 86, nota,
                       ajustar_paragrafo(nota, 27, largura, 86), entrelinha=1.3)

        self.rodape(s)

    def perfil(self):
        d = self.d
        demo = d["demografia"]
        if not demo["total"]:
            return

        s = self.novo_slide()
        self.cabecalho(s, "Seguidores", "Perfil atual dos seguidores",
                       f"{num(demo['total'])} seguidores com dados demográficos informados "
                       "pelo Instagram")

        unidade = (CONTEUDO_W - 88) / 2
        esquerda_w, direita_w = unidade * 0.85, unidade * 1.15
        x1, x2 = MARGEM_X, MARGEM_X + esquerda_w + 88
        y = 282

        cores_sexo = {"Feminino": "25AA94", "Masculino": "547193", "Não informado": "A59A9A"}
        self.texto(s, x1, y, esquerda_w, 38, "Gênero", 30, negrito=True)
        self.retangulo(s, x1, y + 52, esquerda_w, 3, TINTA)

        sexo_top, qtd_top = demo["sexo_top"]
        grupo = {"Feminino": "mulheres", "Masculino": "homens"}.get(sexo_top, "sem gênero informado")
        self.texto(s, x1, y + 84, esquerda_w, 104, pct(qtd_top, demo["total"]), 100, VERDE_ESCURO,
                   DISPLAY)
        self.texto(s, x1, y + 194, esquerda_w, 36, f"dos seguidores são {grupo}", 28)

        livre = esquerda_w - 4 * (len(demo["sexo"]) - 1)
        bx = x1
        for sexo, qtd in demo["sexo"]:
            w = livre * qtd / demo["total"]
            self.retangulo(s, bx, y + 252, w, 48, cores_sexo.get(sexo, "A59A9A"))
            bx += w + 4

        for i, (sexo, qtd) in enumerate(demo["sexo"]):
            ly = y + 330 + i * 52
            self.retangulo(s, x1, ly + 8, 20, 20, cores_sexo.get(sexo, "A59A9A"))
            self.texto(s, x1 + 40, ly, 300, 36, sexo, 28)
            self.texto(s, x1 + esquerda_w - 290, ly, 130, 36, pct(qtd, demo["total"]), 28,
                       negrito=True, alinhar="r")
            self.texto(s, x1 + esquerda_w - 140, ly, 140, 36, num(qtd), 28, SUAVE, alinhar="r")

        self.texto(s, x2, y, direita_w, 38, "Faixa etária", 30, negrito=True)
        self.retangulo(s, x2, y + 52, direita_w, 3, TINTA)

        maximo = max(q for _, q in demo["idade"])
        linhas = demo["idade"]
        passo = (860 - (y + 84)) / max(len(linhas), 1)
        trilho_x, trilho_w = x2 + 130, direita_w - 130 - 260
        for i, (faixa, qtd) in enumerate(linhas):
            ly = y + 84 + i * passo
            self.texto(s, x2, ly, 110, 40, faixa.replace("-", "–"), 28, negrito=True, ancora="m")
            self.retangulo(s, trilho_x, ly, trilho_w * qtd / maximo, 40,
                           "25AA94" if qtd == maximo else "77E0BD")
            self.texto(s, x2 + direita_w - 250, ly, 100, 40, pct(qtd, demo["total"]), 28,
                       negrito=True, alinhar="r", ancora="m")
            self.texto(s, x2 + direita_w - 140, ly, 140, 40, num(qtd), 28, SUAVE, alinhar="r",
                       ancora="m")

        self.retangulo(s, MARGEM_X, 896, CONTEUDO_W, 84, "AFC4E2")
        self.texto(s, MARGEM_X + 28, 896, CONTEUDO_W - 56, 84,
                   "Os dados demográficos representam a composição atual dos seguidores da conta "
                   f"e não necessariamente o público alcançado pelas publicações de {d['nome_mes']}.",
                   26, ancora="m")

        self.rodape(s)

    def aprendizados(self):
        d = self.d
        itens = d["aprendizados"]
        s = self.novo_slide()
        self.cabecalho(s, "Análise", "Principais aprendizados",
                       "O que os números do recorte permitem afirmar")

        texturas = ["tx-verde.png", "tx-azul.png", "tx-ocre.png", "tx-lilas.png", "tx-laranja.png"]
        primeira = 3 if len(itens) == 5 else 2
        linhas = [itens[:primeira], itens[primeira:]]
        altura_linha = (FIM_CONTEUDO - TOPO_CONTEUDO - 36) / 2

        n = 0
        for r, linha in enumerate(linhas):
            if not linha:
                continue
            largura = (CONTEUDO_W - (len(linha) - 1) * 56) / len(linha)
            y = TOPO_CONTEUDO + r * (altura_linha + 36)
            for c, (titulo, texto) in enumerate(linha):
                x = MARGEM_X + c * (largura + 56)
                self.retangulo(s, x, y, largura, 3, TINTA)
                self.textura(s, texturas[n % len(texturas)], x, y + 28, 120, 80)
                self.texto(s, x, y + 28, 120, 80, f"{n + 1:02d}", 44, CREME, DISPLAY,
                           alinhar="c", ancora="m")
                self.texto(s, x + 144, y + 28, largura - 144, 80, titulo, 34, negrito=True,
                           ancora="m")
                altura_texto = altura_linha - 130
                self.texto(s, x, y + 130, largura, altura_texto, texto,
                           ajustar_paragrafo(texto, 32, largura, altura_texto, entrelinha=1.42),
                           entrelinha=1.42)
                n += 1

        self.rodape(s)

    def conclusao(self):
        d = self.d
        s = self.novo_slide("bg-cinza.jpg")
        self.ilustracao(s, "il-estrela-sol.png", LARGURA - 110 - 170, 170, y=64)
        self.ilustracao(s, "il2-flor-rosa.png", LARGURA - 96 - 110, 110, base=150)
        self.cabecalho(s, d["mes_ano"], "Conclusão executiva", cor=CREME)

        cores = ["77E0BD", "EAB45E", "FCA4C8"]
        blocos = [b for b in d["conclusao"] if b[1]]
        largura = (CONTEUDO_W - 64 * (len(blocos) - 1)) / len(blocos)
        y = 340
        altura_texto = 940 - (y + 106)
        for i, (titulo, texto) in enumerate(blocos):
            x = MARGEM_X + i * (largura + 64)
            self.retangulo(s, x, y, largura, 6, cores[i])
            self.texto(s, x, y + 42, largura, 40, titulo, 32, cores[i], negrito=True)
            self.texto(s, x, y + 106, largura, altura_texto, texto,
                       ajustar_paragrafo(texto, 40, largura, altura_texto), CREME, entrelinha=1.4)

        self.texto(s, MARGEM_X, RODAPE_Y, 1100, 30, d["rodape"], 22, CREME)
        self.texto(s, LARGURA - MARGEM_X - 700, RODAPE_Y - 40, 700, 70, "quem adota muda vidas.",
                   40, CREME, SCRIPT, alinhar="r", ancora="b")

    def anexos(self):
        d = self.d
        dias = d["dias"]
        por_pagina = 30

        colunas = [("Nº", 64, "l"), ("Tipo", None, "l"), ("Alcance", 170, "r"),
                   ("Likes", 130, "r"), ("Coment.", 150, "r")]

        for i, dia in enumerate(dias):
            posts = dia["posts"]
            melhor = max(p["alcance"] for p in posts)
            # Divide por igual entre as páginas (ex.: 36 posts -> 18 + 18)
            qtd_paginas = math.ceil(len(posts) / por_pagina)
            tamanho = math.ceil(len(posts) / qtd_paginas)
            paginas = [posts[k:k + tamanho] for k in range(0, len(posts), tamanho)]

            for pagina, posts_pagina in enumerate(paginas):
                s = self.novo_slide()
                textura, _ = self.cor_dia(i)
                tam = ajustar(dia["rotulo"], 52, 220)
                self.textura(s, textura, MARGEM_X, 68, 64 + LARGURA_FONTE[DISPLAY] * tam * 5, 96)
                self.texto(s, MARGEM_X + 32, 68, 260, 96, dia["rotulo"], tam, CREME, DISPLAY,
                           ancora="m")
                tx = MARGEM_X + 64 + LARGURA_FONTE[DISPLAY] * tam * 5 + 28
                sufixo = " (cont.)" if pagina else ""
                self.texto(s, tx, 72, 600, 32, f"Anexo · {i + 1} de {len(dias)}{sufixo}", 26,
                           negrito=True)
                self.texto(s, tx, 106, 700, 56, f"Publicações de {dia['rotulo']}", 48, fonte=TITULO,
                           negrito=True)
                qtd = len(posts)
                self.texto(s, LARGURA - MARGEM_X - 760, 124, 760, 34,
                           f"{qtd} post{'s' if qtd > 1 else ''} · alcance {num(dia['alcance'])} · "
                           f"{num(dia['likes'])} likes · {num(dia['comentarios'])} comentários",
                           26, SUAVE, alinhar="r")

                largura = (CONTEUDO_W - 64) / 2
                meio = math.ceil(len(posts_pagina) / 2)
                metades = [posts_pagina[:meio], posts_pagina[meio:]]
                altura_linha = min(56, (990 - 255) / meio)

                for m, metade in enumerate(metades):
                    if not metade:
                        continue
                    x = MARGEM_X + m * (largura + 64)
                    fixas = sum(w for _, w, _ in colunas if w)
                    larguras = [w if w else largura - 24 - fixas - 12 * 4 for _, w, _ in colunas]

                    def linha(y, valores, h=56, cor=TINTA, negrito=False, link=None):
                        cx = x + 12
                        for (rotulo, _, alinhar), w, valor in zip(colunas, larguras, valores):
                            self.texto(s, cx, y, w, h, valor, 24, cor, negrito=negrito,
                                       alinhar=alinhar, ancora="m",
                                       link=link if rotulo == "Nº" else None)
                            cx += w + 12

                    linha(196, [c[0] for c in colunas], negrito=True)
                    self.retangulo(s, x, 252, largura, 3, TINTA)
                    y = 255
                    for post in metade:
                        destaque = post["alcance"] == melhor
                        linha(y, [post["ordem"], tipo_nome(post), num(post["alcance"]),
                                  num(post["likes"]), num(post["comentarios"])],
                              altura_linha, VERDE_ESCURO if destaque else TINTA, destaque,
                              post["link"])
                        self.retangulo(s, x, y + altura_linha - 1, largura, 1, LINHA_CLARA)
                        y += altura_linha

                self.rodape(s)

    # ------------------------------------------------------------ montagem

    def gerar(self, caminho):
        self.capa()
        self.visao_geral()
        self.por_dia()
        self.destaques()
        self.alcance_por_publicacao()
        self.ranking()
        self.engajamento()
        self.perfil()
        self.aprendizados()
        self.conclusao()
        self.anexos()
        self.prs.save(caminho)
        return caminho


def gerar_deck(dados, caminho):
    return Deck(dados).gerar(caminho)
