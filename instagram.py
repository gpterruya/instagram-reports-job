import os
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

BASE_URL = "https://graph.facebook.com/v23.0"
TZ = ZoneInfo("America/Sao_Paulo")

SEXO = {"F": "Feminino", "M": "Masculino", "U": "Não informado"}


def _token():
    return os.getenv("ACCESS_TOKEN", "").strip().strip('"').strip("'")


def _get(url, params=None):
    response = requests.get(url, params=params, timeout=60)
    data = response.json()

    if "error" in data:
        raise RuntimeError(f"Erro na API do Instagram: {data['error']}")

    response.raise_for_status()
    return data


def parse_timestamp(timestamp):
    return datetime.strptime(
        timestamp.replace("Z", "+0000"),
        "%Y-%m-%dT%H:%M:%S%z"
    ).astimezone(TZ)


def get_posts(account_id, inicio, fim):
    """Posts publicados entre inicio e fim (datetimes com fuso), do mais antigo ao mais recente."""
    url = f"{BASE_URL}/{account_id}/media"
    params = {
        "fields": "id,timestamp,media_type,permalink,like_count,comments_count,"
                  "media_url,thumbnail_url,children{media_type,media_url,thumbnail_url}",
        "limit": 100,
        "access_token": _token(),
    }

    posts = []

    while url:
        data = _get(url, params)

        for post in data.get("data", []):
            post["data"] = parse_timestamp(post["timestamp"])

            # A API devolve do mais recente para o mais antigo
            if post["data"] < inicio:
                return sorted(posts, key=lambda p: p["data"])

            if post["data"] <= fim:
                posts.append(post)

        url = data.get("paging", {}).get("next")
        params = None

    return sorted(posts, key=lambda p: p["data"])


def urls_imagens(post):
    """Imagem do post; em carrossel, as imagens de cada item; em vídeo, a capa."""
    itens = post.get("children", {}).get("data") or [post]
    urls = []

    for item in itens:
        if item.get("media_type") == "VIDEO":
            url = item.get("thumbnail_url")
        else:
            url = item.get("media_url")

        if url:
            urls.append(url)

    return urls


def get_post_reach(media_id):
    try:
        data = _get(
            f"{BASE_URL}/{media_id}/insights",
            {"metric": "reach", "access_token": _token()}
        )
    except RuntimeError as e:
        print(f"Erro no alcance do post {media_id}: {e}")
        return 0

    for metric in data.get("data", []):
        if metric["name"] == "reach":
            return metric["values"][0]["value"]

    return 0


def get_demografia(account_id):
    """Lista de {sexo, idade, quantidade} dos seguidores atuais."""
    data = _get(
        f"{BASE_URL}/{account_id}/insights",
        {
            "metric": "follower_demographics",
            "period": "lifetime",
            "metric_type": "total_value",
            "breakdown": "age,gender",
            "access_token": _token(),
        }
    )

    linhas = []

    for metric in data.get("data", []):
        for breakdown in metric.get("total_value", {}).get("breakdowns", []):
            for item in breakdown.get("results", []):
                idade, sexo = item["dimension_values"][:2]
                linhas.append({
                    "sexo": SEXO.get(sexo, sexo),
                    "idade": idade,
                    "quantidade": item["value"],
                })

    return linhas
