# Instagram Reports Job

Job mensal que gera as apresentações de pós-venda do Instagram (@adotevica) para cada parceiro — **Budz**, **Longevdog** e **Petfood Solution** — e envia os PPTX por e-mail.

Roda todo dia 1 e analisa sempre o mês anterior (em janeiro, os números de dezembro).

## O que faz

1. Busca todos os posts do mês anterior na Instagram Graph API.
2. Identifica o parceiro de cada post lendo, com OCR (Tesseract), o rodapé da arte, onde aparecem o logo e o @ do parceiro (`@budz.app`, `@fauzipet`, `@petfoodsolutioneco`). Se o rodapé não resolver, lê a imagem inteira.
3. Busca o alcance de cada post de parceiro e o perfil atual dos seguidores.
4. Gera um PPTX por parceiro no layout do deck "Pós-venda Instagram": capa, visão geral, publicações por data, destaques, alcance de cada publicação, ranking, engajamento, perfil dos seguidores, aprendizados, conclusão e anexos por data.
5. Envia as apresentações por e-mail e, se `BUCKET_NAME` estiver definido, guarda uma cópia no Cloud Storage em `instagram/AAAA-MM/`.

Os textos de aprendizados e conclusão são frases fixas preenchidas com os números. Elas seguem as regras do handoff: nada de taxa de engajamento inventada, nem de afirmações causais, e o alcance total é sempre tratado como soma dos alcances.

## Estrutura

- `main.py`: orquestra o job (entrada do container)
- `instagram.py`: chamadas à Graph API
- `parceiros.py`: cadastro dos parceiros e identificação por OCR
- `analise.py`: totais, rankings e frases do relatório
- `deck.py`: montagem do PPTX
- `assets/`: fundos, texturas, ilustrações e logo do deck
- `tests/`: testes (`pytest`)

Para adicionar ou trocar um parceiro, edite a lista `PARCEIROS` em `parceiros.py`, informando o nome e o padrão de texto do rodapé.

## Variáveis de ambiente

| Variável | Descrição |
|---|---|
| `ACCESS_TOKEN` | Token da Graph API com `instagram_basic`, `instagram_manage_insights` e `pages_read_engagement` (ver abaixo) |
| `INSTAGRAM_ACCOUNT_ID` | ID da conta do Instagram (@adotevica) |
| `EMAIL_ORIGEM` | Gmail que envia o e-mail |
| `EMAIL_SENHA_APP` | Senha de app desse Gmail |
| `EMAIL_DESTINO` | Quem recebe as apresentações |
| `BUCKET_NAME` | (opcional) bucket para guardar os PPTX |
| `MES_REFERENCIA` | (opcional) `AAAA-MM` para reprocessar um mês específico |

### Token do Instagram

Tokens de usuário expiram (curtos em horas, longos em 60 dias), e aí o job para de funcionar. Para rodar sozinho todo mês, use um **token de usuário do sistema** do Business Manager, que não expira:

Business Manager → Configurações do negócio → Usuários do sistema → adicionar (Admin) → atribuir a Página e a conta do Instagram → Gerar token, com as permissões acima e validade "Nunca".

## Rodar localmente

Precisa do [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) instalado.

```bash
pip install -r requirements.txt
cp .env.example .env   # preencha os valores
python main.py --mes 2026-11 --saida output --sem-email
```

## Deploy

O push na `main` roda os testes e publica o job no Cloud Run (`.github/workflows/deploy.yml`). O build usa o `Dockerfile`, que instala o Tesseract.

Configuração feita uma vez só (projeto `petin-418419`, região `southamerica-east1`):

```bash
# Secrets
printf '%s' 'TOKEN' | gcloud secrets create instagram-access-token --data-file=-
printf '%s' 'SENHA_APP' | gcloud secrets create instagram-email-senha --data-file=-

gcloud secrets add-iam-policy-binding instagram-access-token \
  --member=serviceAccount:func-service@petin-418419.iam.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor
gcloud secrets add-iam-policy-binding instagram-email-senha \
  --member=serviceAccount:func-service@petin-418419.iam.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor

# Primeiro deploy, já com variáveis e secrets (os seguintes, pelo GitHub Actions, mantêm esses valores)
gcloud run jobs deploy instagram-reports \
  --source=. --region=southamerica-east1 \
  --service-account=func-service@petin-418419.iam.gserviceaccount.com \
  --memory=2Gi --cpu=2 --task-timeout=3600s --max-retries=0 \
  --set-env-vars=INSTAGRAM_ACCOUNT_ID=...,EMAIL_ORIGEM=...,EMAIL_DESTINO=...,BUCKET_NAME=... \
  --set-secrets=ACCESS_TOKEN=instagram-access-token:latest,EMAIL_SENHA_APP=instagram-email-senha:latest

# Agendamento: todo dia 1, às 8h
gcloud scheduler jobs create http instagram-reports-mensal \
  --location=southamerica-east1 \
  --schedule="0 8 1 * *" --time-zone="America/Sao_Paulo" \
  --uri="https://run.googleapis.com/v2/projects/petin-418419/locations/southamerica-east1/jobs/instagram-reports:run" \
  --http-method=POST \
  --oauth-service-account-email=func-service@petin-418419.iam.gserviceaccount.com
```

A conta `func-service` precisa de `roles/run.invoker` no job para o Scheduler conseguir disparar. A `github-actions-deployer` precisa poder fazer deploy no Cloud Run com `--source`: `roles/run.developer`, `roles/cloudbuild.builds.editor`, `roles/artifactregistry.writer` e `roles/iam.serviceAccountUser` na `func-service`. O provider do Workload Identity também precisa aceitar este repositório.

Para reprocessar um mês:

```bash
gcloud run jobs execute instagram-reports --region=southamerica-east1 --update-env-vars=MES_REFERENCIA=2026-11
```
