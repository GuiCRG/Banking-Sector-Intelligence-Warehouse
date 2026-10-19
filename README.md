<h1 align="center">🏦 Banking Sector Intelligence Platform</h1>

<p align="center">
  <strong>Arquitetura orientada a APIs com ingestão em tempo real, mensageria e orquestração batch</strong><br>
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

O diferencial da arquitetura é que o produto final entregue **não é apenas um data warehouse ou um dashboard,
mas um conjunto de APIs próprias**, projetadas e versionadas, que servem os dados processados para consumidores
externos.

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
| **NewsAPI / GDELT** | Notícias sobre o setor bancário com tom/sentimento | Free tier / gratuita |

---

## 🧭 Princípio arquitetural: *APIs como produto*

A decisão central do projeto é **inverter a ordem usual de um pipeline de dados**. Em vez de tratar a API como
uma camada fina sobre o warehouse, **cada estágio do pipeline é exposto e mediado por uma API própria**, com
contrato, validação e documentação OpenAPI.

```mermaid
flowchart LR
    subgraph EXT["🌐 Fontes externas"]
        A1["BCB SGS"]
        A2["BCB IF.data"]
        A3["Brapi.dev"]
        A4["NewsAPI"]
    end

    subgraph ING["⚡ Ingestion API · FastAPI"]
        B["POST /v1/ingest/*<br/>validação Pydantic"]
    end

    subgraph MSG["📨 Kafka / Redpanda"]
        C1["raw.macro_indicators"]
        C2["raw.bank_financials"]
        C3["raw.stock_prices"]
        C4["raw.news"]
    end

    subgraph BATCH["🔄 Airflow + dbt"]
        D["staging → star schema"]
    end

    subgraph WH["🗄️ Warehouse"]
        E["fct_bank_performance_daily<br/>dim_bank · dim_date<br/>dim_macro_indicator<br/>dim_news_sentiment"]
    end

    subgraph SERVE["🚀 APIs de consumo"]
        F1["Query / Analytics API"]
        F2["Health Score API"]
        F3["Alerts API · webhooks"]
    end

    A1 & A2 & A3 & A4 --> B --> C1 & C2 & C3 & C4 --> D --> E --> F1 & F2 & F3
```


## Como rodar local

uvicorn main:app --reload
## 



### 1️⃣ Ingestion API
Recebe os dados brutos de cada fonte externa (via coletores assíncronos) e os publica no Kafka após validação
e normalização.

```http
POST /v1/ingest/macro-indicators
POST /v1/ingest/bank-financials
POST /v1/ingest/stock-prices
POST /v1/ingest/news
```

- Validação de payload com **Pydantic**
- Autenticação via **API key interna** entre serviços
- **Versionamento de rota** (`/v1/...`) para evolução do contrato

### 2️⃣ Query / Analytics API
Serve os dados já processados e modelados no warehouse, depois do ciclo Airflow + dbt.

```http
GET /v1/banks/{bank_code}/performance?from=2026-01-01&to=2026-09-01
GET /v1/banks/compare?codes=ITUB4,BBDC4,BBAS3&metric=roe
GET /v1/macro-indicators/selic?period=daily
```

- Paginação e filtros combináveis (período, métrica, instituição)
- Cache em **Redis** para consultas frequentes
- Status codes corretos: `404` banco inexistente, `422` filtro inválido

### 3️⃣ Health Score API
Endpoint de síntese que calcula um índice próprio de saúde financeira por instituição, combinando
rentabilidade, risco de inadimplência, exposição macroeconômica e sentimento de notícias.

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

### 4️⃣ Alerts API
Gerencia inscrições de webhook para notificação assíncrona quando uma condição de negócio é atingida.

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

## 🏗️ Infraestrutura de dados

Kafka, Airflow e dbt são **infraestrutura de suporte às APIs**, não o produto final entregue.

<table>
<tr><td width="33%" valign="top">

**📨 Mensageria — Kafka**

Cada fonte publica em um tópico próprio. O Kafka desacopla a Ingestion API da camada batch e permite
**replay** de dados históricos sem nova chamada às APIs externas.

</td><td width="33%" valign="top">

**🔄 Orquestração — Airflow**

Uma DAG por fonte, disparando a leitura periódica dos tópicos e a carga em staging; uma DAG de agregação
final dispara o dbt. **Sensores de dependência** garantem consistência.

</td><td width="33%" valign="top">

**🧱 Transformação — dbt**

Modelagem dimensional em **esquema estrela**, otimizada para as consultas da Query API, com testes
`not_null`, `unique` e `relationships`.

</td></tr>
</table>

### Modelo dimensional

| Tabela | Tipo | Descrição |
|---|---|---|
| `fct_bank_performance_daily` | Fato | Preço da ação, volume, lucro trimestral, inadimplência, ROE |
| `dim_bank` | Dimensão | Nome, código B3, tipo de instituição (público/privado) |
| `dim_date` | Dimensão | Calendário completo com atributos de período fiscal |
| `dim_macro_indicator` | Dimensão | Selic, IPCA e câmbio vigentes na data |
| `dim_news_sentiment` | Dimensão | Volume de notícias e tom médio por banco e dia |

> Dado de API externa costuma chegar sujo ou incompleto — os testes dbt demonstram prática de
> **qualidade de dado em produção**.

---

## 🧰 Stack tecnológica

| Camada | Tecnologia |
|---|---|
| APIs | **FastAPI** (Python) + **Pydantic** |
| Mensageria | **Apache Kafka** (Redpanda no ambiente local) |
| Orquestração | **Apache Airflow** |
| Transformação | **dbt** |
| Armazenamento analítico | **Postgres**  |
| Cache | **Redis** |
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
- Docker + Docker Compose (para o broker local)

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
> Ideal para desenvolver os coletores antes de subir a infraestrutura.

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

### 5. Testar a ingestão

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/macro-indicators -H "Content-Type: application/json" -d "{\"meses\": 12}"
```

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/stock-prices -H "Content-Type: application/json" -d "{\"tickers\": [\"ITUB4\", \"BBDC4\", \"BBAS3\"]}"
```

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/bank-financials -H "Content-Type: application/json" -d "{\"identifiers\": [\"ITUB4\"], \"start\": \"2024-01\", \"end\": \"2024-12\", \"escopo\": \"prudencial\"}"
```

---

## 📡 Endpoints implementados

| Método | Rota | Fonte | Tópico Kafka | Status |
|---|---|---|---|---|
| `POST` | `/v1/ingest/macro-indicators` | BCB SGS | `raw.macro_indicators` | ✅ |
| `POST` | `/v1/ingest/bank-financials` | BCB IF.data | `raw.bank_financials` | ✅ |
| `POST` | `/v1/ingest/stock-prices` | Brapi.dev | `raw.stock_prices` | ✅ |
| `POST` | `/v1/ingest/news` | NewsAPI | `raw.news` | 🚧 coletor pronto, rota pendente |

---

## 🗺️ Roadmap

- [x] **Fase 1 — Fundação:** Ingestion API + tópicos Kafka + coletores das 4 fontes
- [ ] **Fase 2 — Pipeline batch:** DAGs do Airflow + modelos dbt + carga no warehouse
- [ ] **Fase 3 — Consumo:** Query/Analytics API com paginação, filtros e cache
- [ ] **Fase 4 — Diferencial:** Health Score API com lógica de agregação própria
- [ ] **Fase 5 — Assíncrono:** Alerts API com webhooks e retry
- [ ] **Fase 6 — Polimento:** Testes automatizados, OpenAPI completo, dashboard de observabilidade

---

## 🎯 Objetivo de portfólio

Demonstrar competência simultânea em:

**Engenharia de dados** — ingestão concorrente (`asyncio.gather` + `httpx`), mensageria com particionamento por
chave e idempotência, orquestração batch, modelagem dimensional e testes de qualidade de dado.

**Design de APIs REST** — contratos tipados, validação, versionamento, paginação, códigos de status corretos,
autenticação entre serviços, webhooks com retry e documentação OpenAPI automática.

---

<p align="center">
  <sub>📄 Documento de arquitetura completo: <code>banking_sector_intelligence.docx</code></sub>
</p>
