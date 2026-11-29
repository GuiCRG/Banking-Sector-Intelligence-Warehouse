<h1 align="center">🏦 Banking Sector Intelligence Platform</h1>

<p align="center">
  <strong>Arquitetura orientada a APIs, com coleta sob demanda e mensageria</strong><br>
  <em>Inteligência sobre o setor bancário brasileiro — macroeconomia, balanços, mercado e notícias em um só lugar.</em>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white">
  <img alt="Pydantic" src="https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white">
  <img alt="Redpanda / Kafka" src="https://img.shields.io/badge/Redpanda%20%2F%20Kafka-E2401B?style=for-the-badge&logo=apachekafka&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white">
</p>

<p align="center">
  <img alt="status" src="https://img.shields.io/badge/status-em%20desenvolvimento-yellow?style=flat-square">
  <img alt="fase" src="https://img.shields.io/badge/roadmap-Fase%201%20%7C%20Funda%C3%A7%C3%A3o-blue?style=flat-square">
  <img alt="dados" src="https://img.shields.io/badge/dados-100%25%20p%C3%BAblicos%20e%20reais-success?style=flat-square">
</p>

---

## 📌 Sobre o projeto

Este projeto constrói uma **plataforma de inteligência sobre o setor bancário brasileiro**, combinando dados
macroeconômicos oficiais, dados financeiros de instituições, cotações de mercado e sentimento de notícias.

O produto final é **um conjunto de APIs próprias**, projetadas e versionadas, que buscam os dados nas fontes
oficiais **no momento em que são chamadas**. Não há banco de dados nem carga periódica: cada requisição dispara
a coleta, valida e normaliza o resultado e o publica no Kafka.

> **Pergunta de negócio**
> Como indicadores macroeconômicos (Selic, IPCA, câmbio) e o sentimento de notícias se relacionam com o
> desempenho financeiro e a percepção de risco de cada banco listado na B3 ao longo do tempo?

**Público-alvo simulado:** analistas de risco de crédito, áreas de investimento e fintechs que precisam de um
*health score* consolidado por instituição financeira.

---

## 🗂️ Fontes de dados

Todas as fontes são **públicas, oficiais ou de acesso gratuito** — o que garante dado real e verificável.

| Fonte | Fornece | Acesso |
|---|---|---|
| **BCB SGS API** | Selic, CDI, IPCA, câmbio PTAX, inadimplência agregada, spread, PDD | Pública, sem chave |
| **BCB IF.data** | Dados individuais por instituição: ativos, lucro, ROE, Basileia | Pública, sem chave |
| **Brapi.dev** | Cotação, volume e múltiplos de ações de bancos listados na B3 | Gratuita, chave opcional |
| **NewsAPI** | Notícias sobre o setor bancário | Free tier, chave obrigatória |

---

## 🧭 Princípio arquitetural: *APIs como produto, dados sob demanda*

A decisão central do projeto é **não manter uma cópia dos dados**. Em vez de um pipeline batch que alimenta um
warehouse, **cada chamada de API busca o dado direto na fonte**, com contrato, validação e documentação OpenAPI.
O Kafka registra cada coleta como evento, para quem quiser consumir ou reprocessar depois.

```mermaid
flowchart LR
    CLI["👤 Cliente<br/>notebook · app · curl"]

    subgraph API["⚡ FastAPI"]
        B["POST /v1/ingest/*<br/>validação Pydantic"]
        F["APIs de consumo<br/>Query · Health Score · Alerts<br/>(planejadas)"]
    end

    subgraph EXT["🌐 Fontes externas"]
        A1["BCB SGS"]
        A2["BCB IF.data"]
        A3["Brapi.dev"]
        A4["NewsAPI"]
    end

    subgraph MSG["📨 Kafka / Redpanda"]
        C1["raw.macro_indicators"]
        C2["raw.bank_financials"]
        C3["raw.stock_prices"]
        C4["raw.news"]
    end

    CLI -->|requisição| B & F
    B -->|coleta na hora| A1 & A2 & A3 & A4
    F -->|coleta na hora| A1 & A2 & A3 & A4
    B -->|publica evento| C1 & C2 & C3 & C4
```

**Por que sob demanda:**
- **Dado sempre atual:** a resposta reflete o que a fonte tem no momento da chamada.
- **Menos infraestrutura:** sem banco, sem orquestrador e sem rotina de carga para manter.
- **Custo proporcional ao uso:** nada roda enquanto ninguém chama a API.

**O que se perde:** histórico próprio e consultas rápidas sobre dado já coletado. O Kafka cobre parte disso
(replay dos eventos), e um cache em Redis está planejado para as consultas mais frequentes.

---

## 🔌 APIs

### 1️⃣ Ingestion API ✅
Busca os dados brutos de cada fonte externa (via coletores assíncronos), valida, normaliza e publica no Kafka.

```http
POST /v1/ingest/macro-indicators
POST /v1/ingest/bank-financials
POST /v1/ingest/stock-prices
POST /v1/ingest/news-api
```

- Validação de payload com **Pydantic**
- Coleta concorrente com **`asyncio.gather` + `httpx`**
- **Versionamento de rota** (`/v1/...`) para evolução do contrato

### 2️⃣ Query / Analytics API (planejada)
Responde consultas analíticas buscando e combinando os dados das fontes no momento da chamada.

```http
GET /v1/banks/{bank_code}/performance?from=2026-01-01&to=2026-09-01
GET /v1/banks/compare?codes=ITUB4,BBDC4,BBAS3&metric=roe
GET /v1/macro-indicators/selic?period=daily
```

- Filtros combináveis (período, métrica, instituição)
- Cache em **Redis** para não repetir chamadas às fontes
- Status codes corretos: `404` banco inexistente, `422` filtro inválido

### 3️⃣ Health Score API (planejada)
Calcula na hora um índice próprio de saúde financeira por instituição, combinando rentabilidade, risco de
inadimplência, exposição macroeconômica e sentimento de notícias.

```jsonc
// GET /v1/banks/ITUB4/health-score
{
  "bank_code": "ITUB4",
  "score": 78,
  "components": {
    "profitability":  82,
    "default_risk":   71,
    "macro_exposure": 75,
    "news_sentiment": 80
  },
  "as_of": "2026-09-01"
}
```

### 4️⃣ Alerts API (planejada)
Gerencia inscrições de webhook para notificação quando uma condição de negócio é atingida.

```jsonc
// POST /v1/subscriptions
{
  "bank_code": "ITUB4",
  "trigger": "health_score_drop",
  "threshold": 10,
  "webhook_url": "https://..."
}
```

- Padrão de callback HTTP **com retry**
- Garantia de **idempotência** na entrega de eventos

---

## 📨 Mensageria — Kafka

Cada fonte publica em um tópico próprio. O Kafka é o **registro de eventos** do projeto: guarda o resultado de
cada coleta e permite **replay** sem nova chamada às APIs externas.

- Producer com `acks="all"` e **idempotência** habilitada
- **Particionamento por chave** (`bank_code`, `ticker`, `term`): eventos da mesma entidade ficam em ordem
- Com `KAFKA_ENABLED=false`, o producer vira um *stub* que só loga os eventos — dá para desenvolver sem broker

---

## 🧰 Stack tecnológica

| Camada | Tecnologia |
|---|---|
| APIs | **FastAPI** (Python) + **Pydantic** |
| Mensageria | **Apache Kafka** (Redpanda no ambiente local) |
| Cache (planejado) | **Redis** |
| Infraestrutura local | **Docker Compose** |
| Documentação de API | **OpenAPI / Swagger** (gerado pelo FastAPI) |
| HTTP assíncrono / Logs | **httpx + asyncio** / **loguru** |

---

## 📁 Estrutura do repositório

```
Banking Sector Intelligence Warehouse/
├── docker/
│   └── docker-compose.yml          # Redpanda (Kafka) + Redpanda Console
├── src/
│   ├── main.py                     # App FastAPI: lifespan do Kafka + routers
│   ├── core/
│   │   ├── config.py               # Settings via Pydantic Settings (.env)
│   │   ├── http_client.py          # Cliente httpx assíncrono compartilhado
│   │   └── kafka_producer.py       # Producer real (aiokafka) ou stub por flag
│   ├── collectors/                 # Camada de acesso às fontes externas
│   │   ├── macro_bcb/              # BCB SGS — 29 séries macro
│   │   ├── micro_bcb/              # BCB IF.data — balanços por instituição
│   │   ├── brapi_api/              # Brapi.dev — cotações B3
│   │   └── news_api/               # NewsAPI — notícias do setor
│   ├── services/                   # Orquestração: coleta → normalização → Kafka
│   ├── schemas/                    # Contratos Pydantic de request/response
│   ├── data/seeds/                 # dim_bank_seed.csv (código B3 ↔ CNPJ ↔ IF.data)
│   ├── scripts/                    # discovery_banks.py e utilitários
│   └── utils/                      # logging, timing, helpers de API
├── requirements.txt
└── pyproject.toml
```

---

## 🚀 Como rodar

### Pré-requisitos
- Python **3.9+**
- Docker + Docker Compose (opcional, só para o broker local)

### 1. Ambiente e dependências

```bash
python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
```

### 2. Variáveis de ambiente

Crie um `.env` na raiz do projeto:

```dotenv
ENVIRONMENT=development
URL_IPCA_ACUM_12=https://api.bcb.gov.br/dados/serie/bcdata.sgs.13522/dados/ultimos/12?formato=json
URL_SELIC_LAST12=https://api.bcb.gov.br/dados/serie/bcdata.sgs.11/dados/ultimos/12?formato=json
EXTERNAL_API_TIMEOUT=5.0

BRAPI_TOKEN=seu_token_opcional
NEWS_KEY=sua_chave_newsapi

KAFKA_ENABLED=false
KAFKA_BOOTSTRAP_SERVERS=localhost:19092
KAFKA_CLIENT_ID=bsiw-ingestion-api
```

> 💡 Com `KAFKA_ENABLED=false` a API roda sem broker: o producer vira um *stub* que apenas loga os eventos.

### 3. Subir o broker (opcional)

```bash
docker compose -f docker/docker-compose.yml up -d
```

| Serviço | URL |
|---|---|
| Kafka API (Redpanda) | `localhost:19092` |
| Redpanda Console | <http://localhost:8090> |
| Schema Registry | `localhost:18081` |

### 4. Subir a API

```bash
cd src && uvicorn main:app --reload
```

| Recurso | URL |
|---|---|
| API | <http://127.0.0.1:8000> |
| Swagger UI | <http://127.0.0.1:8000/docs> |
| ReDoc | <http://127.0.0.1:8000/redoc> |

### 5. Acionar a coleta

Cada chamada busca o dado na fonte naquele momento. O corpo vai sempre em **JSON** (`POST`).

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/macro-indicators -H "Content-Type: application/json" -d "{\"meses\": 12}"
```

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/stock-prices -H "Content-Type: application/json" -d "{\"tickers\": [\"ITUB4\", \"BBDC4\", \"BBAS3\"]}"
```

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/bank-financials -H "Content-Type: application/json" -d "{\"identifiers\": [\"ITUB4\"], \"start\": \"2024-01\", \"end\": \"2024-12\", \"escopo\": \"prudencial\"}"
```

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/news-api -H "Content-Type: application/json" -d "{\"termos\": [\"Itaú\"]}"
```

---

## 📡 Endpoints implementados

| Método | Rota | Fonte | Tópico Kafka | Resposta | Status |
|---|---|---|---|---|---|
| `POST` | `/v1/ingest/macro-indicators` | BCB SGS | `raw.macro_indicators` | dados + status | ✅ |
| `POST` | `/v1/ingest/bank-financials` | BCB IF.data | `raw.bank_financials` | só status | ✅ |
| `POST` | `/v1/ingest/stock-prices` | Brapi.dev | `raw.stock_prices` | só status | ✅ |
| `POST` | `/v1/ingest/news-api` | NewsAPI | `raw.news` | só status | ✅ |

---

## 🗺️ Roadmap

- [x] **Fase 1 — Fundação:** Ingestion API + tópicos Kafka + coletores das 4 fontes
- [ ] **Fase 2 — Consumo:** Query/Analytics API sob demanda, com filtros e cache em Redis
- [ ] **Fase 3 — Diferencial:** Health Score API com lógica de agregação própria
- [ ] **Fase 4 — Assíncrono:** Alerts API com webhooks e retry
- [ ] **Fase 5 — Polimento:** Testes automatizados, OpenAPI completo, dashboard de observabilidade

---

## 🎯 Objetivo de portfólio

Demonstrar competência simultânea em:

**Engenharia de dados** — ingestão concorrente (`asyncio.gather` + `httpx`), mensageria com particionamento por
chave e idempotência, e tratamento de fontes externas instáveis ou incompletas.

**Design de APIs REST** — contratos tipados, validação, versionamento, códigos de status corretos, webhooks com
retry e documentação OpenAPI automática.

---

<p align="center">
  <sub>📄 Documento de arquitetura completo: <code>banking_sector_intelligence.docx</code></sub>
</p>
