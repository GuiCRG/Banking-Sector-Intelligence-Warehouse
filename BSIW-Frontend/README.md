# BSIW — Frontend

Tela única para o usuário final: ele digita um banco e vê o balanço (Banco Central), a ação na bolsa (B3) e as
notícias (imprensa), com a origem de cada número. HTML, CSS e JavaScript básicos, sem bibliotecas.

| Arquivo | O que tem |
|---|---|
| `index.html` | estrutura da tela |
| `styles.css` | visual |
| `app.js` | busca, consulta e preenchimento dos cartões |
| `server.py` | serve a tela e conversa com a Analytics API (só biblioteca padrão do Python) |

## Subir com Docker

Precisa da infra (`docker-compose.yml`) e da Analytics API (`docker-compose-analytics.yml`) no ar.

```powershell
docker compose -f docker/docker-compose-frontend.yml up -d --build
```

Abra http://127.0.0.1:5173. A lista de bancos (`src/data/seeds/dim_bank_seed.csv`) é copiada para a imagem no
build: se o seed mudar, rode o comando de novo.

## Subir sem Docker

```powershell
python BSIW-Frontend/server.py
```

Usa a Analytics API em `http://127.0.0.1:8001` e lê o seed direto de `src/data/seeds/`.

## Rotas

O navegador só fala com o `server.py`, que é quem conhece o backend:

| Rota | O que faz |
|---|---|
| `/bancos` | lista de instituições, lida do seed |
| `/estado` | diz se a Analytics API está no ar |
| `/consulta?banco=…&novo=0\|1` | dados do banco; `novo=1` busca nas fontes o que faltar (`GET /all-sync/` da Analytics API) |

Qualquer outro caminho dá 404. As respostas saem sem os campos internos (Kafka, Redis).
