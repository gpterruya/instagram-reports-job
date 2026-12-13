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

Configuração atual (projeto `petin-418419`, região `southamerica-east1`), feita uma vez só:

- **Job** `instagram-reports`: roda com a conta `func-service`, 2 vCPU, 2 GiB e limite de 1h. Novembro/2026 levou cerca de 9 minutos.
- **Variáveis e secrets do job:** `INSTAGRAM_ACCOUNT_ID` (variável) e os secrets `INSTAGRAM_ACCESS_TOKEN`, `EMAIL_ORIGEM`, `EMAIL_SENHA_APP` e `EMAIL_DESTINO`. Os três de e-mail são os mesmos do zapsign. Os deploys pelo GitHub Actions mantêm esses valores.
- **Agendamento** `instagram-reports-mensal` (Cloud Scheduler): todo dia 1 às 8h (America/Sao_Paulo), chamando o job com a conta `func-service`, que tem `roles/run.invoker` no job.
- **Deploy:** a conta `github-actions-deployer` tem `roles/run.sourceDeveloper` e `roles/serviceusage.serviceUsageConsumer`, e o provider `github` do Workload Identity aceita este repositório e o `zapsign-reports-function`.

Para trocar o token do Instagram:

```bash
printf '%s' 'NOVO_TOKEN' | gcloud secrets versions add INSTAGRAM_ACCESS_TOKEN --data-file=-
```

Para mudar quem recebe os e-mails sem afetar o zapsign, crie um secret próprio e aponte o job para ele:

```bash
printf '%s' 'email@vitoecarmela.com' | gcloud secrets create INSTAGRAM_EMAIL_DESTINO --data-file=-
gcloud run jobs update instagram-reports --region=southamerica-east1 \
  --update-secrets=EMAIL_DESTINO=INSTAGRAM_EMAIL_DESTINO:latest
```

Para reprocessar um mês:

```bash
gcloud run jobs execute instagram-reports --region=southamerica-east1 --update-env-vars=MES_REFERENCIA=2026-11
```

Para testar sem enviar e-mail (os PPTX são gerados e descartados; o log mostra quantos posts cada parceiro teve):

```bash
gcloud run jobs execute instagram-reports --region=southamerica-east1 --args=python,main.py,--mes,2026-11,--sem-email
```
