# Contrato de Frontend — Busca de Banco + Coleta ao Vivo

> **Versão do contrato:** `v1` · **Status:** proposta (rascunho para implementação)
> **Base URL:** `http://127.0.0.1:8000` · **Prefixo:** `/v1`

Este documento define o acordo entre o **frontend** e a **API FastAPI** para a jornada principal:

> O usuário digita o nome de um banco → escolhe na lista → a tela mostra **cada API sendo baixada em tempo
> real** (BCB SGS, BCB IF.data, Brapi, NewsAPI) → ao fim, exibe os dados consolidados.

O frontend **só depende deste contrato**. Como o backend busca os dados (httpx, asyncio, Kafka) é detalhe
interno e pode mudar sem quebrar a tela.

---

## 1. Visão geral do fluxo

```mermaid
sequenceDiagram
    autonumber
    participant U as Usuário
    participant F as Frontend
    participant A as API
    participant S as Fontes (SGS / IF.data / Brapi / NewsAPI)

    U->>F: digita "itau"
    F->>A: GET /v1/banks/search?q=itau   (debounce 250 ms)
    A-->>F: 200 [ {institution_id, name, tickers...} ]
    U->>F: escolhe "Itaú Unibanco"
    F->>A: POST /v1/collections { institution_id, period }
    A-->>F: 202 { job_id, events_url, snapshot_url }
    F->>A: GET /v1/collections/{job_id}/events  (SSE)
    par 4 coletas em paralelo
        A->>S: SGS (28 séries)
        A->>S: IF.data (balanços)
        A->>S: Brapi (cotações)
        A->>S: NewsAPI (notícias)
    end
    A-->>F: event: source.progress (n vezes)
    A-->>F: event: source.completed / source.failed
    A-->>F: event: job.completed
    F->>A: GET /v1/collections/{job_id}/results
    A-->>F: 200 { macro, financials, stock, news }
```

Três fases, três tipos de chamada:

| Fase | Chamada | Natureza |
|---|---|---|
| **1. Busca** | `GET /v1/banks/search` | síncrona, rápida (< 100 ms, só lê o seed local) |
| **2. Disparo** | `POST /v1/collections` | cria um *job* e responde na hora com `202` |
| **3. Acompanhamento** | `GET /v1/collections/{id}/events` | **stream SSE** com o progresso de cada fonte |
| **4. Resultado** | `GET /v1/collections/{id}/results` | síncrona, dados finais |

> **Por que job + SSE e não um `POST` que devolve tudo?** A coleta completa leva vários segundos (28 séries
> do SGS + IF.data são as mais lentas). Um `POST` bloqueante deixaria a tela congelada sem feedback. Com um job
> assíncrono, o frontend recebe eventos à medida que cada fonte avança e pode desenhar as barras de progresso.
> SSE foi escolhido em vez de WebSocket porque a comunicação é **unidirecional** (servidor → cliente), funciona
> sobre HTTP comum, tem reconexão nativa no `EventSource` do navegador e o FastAPI suporta via
> `StreamingResponse`.

---

## 2. Endpoint 1 — Busca de banco (autocomplete)

```http
GET /v1/banks/search?q={texto}&limit={n}
```

| Parâmetro | Tipo | Obrigatório | Regra |
|---|---|---|---|
| `q` | string | sim | mínimo **2** caracteres; sem acento e case-insensitive (`"itau"` casa `"ITAÚ"`) |
| `limit` | int | não | padrão `8`, máximo `20` |

**Onde busca:** colunas `bank_code`, `nome_ifdata` e `nome_brapi` de `src/data/seeds/dim_bank_seed.csv`.

**Agrupamento:** o seed tem uma linha por **ticker** (ITUB3 e ITUB4 apontam para o mesmo CNPJ). A resposta
agrupa por `cnpj_8` → uma **instituição** com vários tickers, para o usuário não ver "Itaú" duas vezes.

### Resposta `200`

```json
{
  "query": "itau",
  "results": [
    {
      "institution_id": "60872504",
      "name": "Itaú Unibanco Holding S.A.",
      "segment": "Banco Múltiplo",
      "tickers": ["ITUB4", "ITUB3"],
      "primary_ticker": "ITUB4",
      "logo_url": null,
      "match": { "field": "nome_ifdata", "score": 96 }
    }
  ]
}
```

| Campo | Descrição |
|---|---|
| `institution_id` | `cnpj_8` — **chave usada em todas as chamadas seguintes** |
| `primary_ticker` | ticker mais líquido (preferência: ON/PN de maior volume; na falta, o primeiro do seed) |
| `match.score` | 0–100, para o frontend destacar ou ordenar; já vem ordenado desc |

### Erros

| Status | Quando | Frontend faz |
|---|---|---|
| `422` | `q` com menos de 2 caracteres | não chama — validar antes no cliente |
| `200` com `results: []` | nada encontrado | mostrar "Nenhum banco encontrado para *x*" |
| `503` | seed ausente | mostrar erro global "Base de bancos indisponível" |

### Regras de UI

- **Debounce de 250 ms** e cancelar a requisição anterior (`AbortController`) a cada tecla.
- Navegação por teclado: ↑ ↓ Enter Esc.
- Exibir `name` em destaque e `tickers` como *chips* ao lado.

---

## 3. Endpoint 2 — Disparar a coleta

```http
POST /v1/collections
Content-Type: application/json
Idempotency-Key: <uuid gerado pelo frontend>   (opcional)
```

### Request

```json
{
  "institution_id": "60872504",
  "period": { "start": "2024-01", "end": "2024-12" },
  "sources": ["macro", "financials", "stock", "news"],
  "options": {
    "macro_months": 12,
    "ifdata_scope": "prudencial",
    "news_page_size": 50
  }
}
```

| Campo | Tipo | Obrigatório | Padrão | Regra |
|---|---|---|---|---|
| `institution_id` | string | sim | — | precisa existir no seed → senão `404` |
| `period.start` / `period.end` | `YYYY-MM` | não | últimos 12 meses | `start <= end`, máx. 60 meses |
| `sources` | string[] | não | as 4 | subconjunto de `macro`, `financials`, `stock`, `news` |
| `options.macro_months` | int | não | `12` | 1–120 |
| `options.ifdata_scope` | enum | não | `prudencial` | `individual` \| `prudencial` \| `financeiro` |
| `options.news_page_size` | int | não | `50` | 1–100 |

### Resposta `202 Accepted`

```json
{
  "job_id": "col_01JF8Z3K6Q9W2N4R7T5V8X0Y1A",
  "status": "queued",
  "institution": { "institution_id": "60872504", "name": "Itaú Unibanco Holding S.A.", "primary_ticker": "ITUB4" },
  "sources": [
    { "source": "macro",      "label": "Indicadores macro (BCB SGS)", "total_steps": 28 },
    { "source": "financials", "label": "Balanços (BCB IF.data)",      "total_steps": 2  },
    { "source": "stock",      "label": "Cotações (Brapi)",            "total_steps": 2  },
    { "source": "news",       "label": "Notícias (NewsAPI)",          "total_steps": 3  }
  ],
  "events_url":   "/v1/collections/col_01JF8Z3K6Q9W2N4R7T5V8X0Y1A/events",
  "snapshot_url": "/v1/collections/col_01JF8Z3K6Q9W2N4R7T5V8X0Y1A",
  "results_url":  "/v1/collections/col_01JF8Z3K6Q9W2N4R7T5V8X0Y1A/results",
  "created_at": "2026-12-06T14:03:11Z"
}
```

> O frontend **já pode desenhar os 4 cartões** com a resposta do `POST` (label + `total_steps`), antes do
> primeiro evento chegar.

### Idempotência

Se chegar outro `POST` com o mesmo `institution_id` + `period` + `sources` enquanto um job igual ainda estiver
rodando (ou terminou há menos de **5 min**), a API devolve **o mesmo `job_id`** com `200 OK` em vez de `202`.
Isso evita duplo clique gerar duas coletas e duplicar eventos no Kafka.

### Erros

| Status | `error.code` | Quando |
|---|---|---|
| `404` | `INSTITUTION_NOT_FOUND` | `institution_id` não está no seed |
| `422` | `VALIDATION_ERROR` | período inválido, fonte desconhecida etc. |
| `429` | `TOO_MANY_JOBS` | mais de 3 jobs simultâneos por cliente |
| `503` | `SEED_UNAVAILABLE` | seed ausente |

---

## 4. Endpoint 3 — Stream de progresso (SSE)

```http
GET /v1/collections/{job_id}/events
Accept: text/event-stream
Last-Event-ID: <opcional, para retomar>
```

Resposta: `200` com `Content-Type: text/event-stream`, conexão mantida aberta até `job.completed`.

### Formato de cada mensagem

```
id: 17
event: source.progress
data: {"job_id":"col_01JF...","source":"macro","seq":17,"ts":"2026-12-06T14:03:12.481Z", ...}

```

- `id` = número sequencial do evento dentro do job (`seq`). Permite retomar com `Last-Event-ID`.
- `event` = um dos tipos abaixo.
- `data` = JSON de uma linha. **Todo evento** tem `job_id`, `seq`, `ts`.
- A cada **15 s** sem eventos o servidor manda um comentário `: ping` para manter a conexão viva (proxies).

### Catálogo de eventos

| `event` | Quando | Campos extras em `data` |
|---|---|---|
| `job.started` | job saiu da fila | `sources: string[]` |
| `source.started` | uma fonte começou | `source`, `label`, `total_steps` |
| `source.progress` | um passo da fonte terminou | `source`, `step`, `total_steps`, `percent`, `item`, `item_status`, `message` |
| `source.completed` | fonte terminou (com ou sem falhas parciais) | `source`, `status`, `stats`, `duration_ms` |
| `source.failed` | fonte falhou inteira | `source`, `error`, `duration_ms` |
| `job.completed` | todas as fontes terminaram | `status`, `summary`, `duration_ms`, `results_url` |
| `job.failed` | erro inesperado no job todo | `error` |

### Exemplos reais por fonte

**`macro`** — 1 passo por série do SGS (28 séries de `DEFAULT_SERIES_MAP`):

```json
{"job_id":"col_01JF...","seq":9,"ts":"2026-12-06T14:03:12.481Z","source":"macro",
 "step":7,"total_steps":28,"percent":25,
 "item":"taxa_tlp_mensal","item_status":"ok",
 "message":"Série 7805 coletada (12 pontos)"}
```

```json
{"job_id":"col_01JF...","seq":14,"ts":"...","source":"macro",
 "step":12,"total_steps":28,"percent":43,
 "item":"taxa_cambio_euro_compra_diario","item_status":"error",
 "message":"Source BCB - timeout"}
```

**`financials`** — 2 passos: faixa estável (`< 2025-01`) e faixa instável (`>= 2025-01`):

```json
{"source":"financials","step":1,"total_steps":2,"percent":50,
 "item":"range_estavel:2024-01..2024-12","item_status":"ok","message":"48 registros"}
```

```json
{"source":"financials","step":2,"total_steps":2,"percent":100,
 "item":"range_instavel","item_status":"skipped","message":"Sem competências >= 2025-01 no período"}
```

**`stock`** — passo 1 = cotação atual, passo 2 = histórico:

```json
{"source":"stock","step":1,"total_steps":2,"percent":50,"item":"ITUB4","item_status":"ok","message":"R$ 34,12"}
```

**`news`** — 1 passo por termo de busca derivado do banco (ex.: `"Itaú"`, `"Itaú Unibanco"`, `"ITUB4"`):

```json
{"source":"news","step":2,"total_steps":3,"percent":67,"item":"Itaú Unibanco","item_status":"ok","message":"37 artigos"}
```

**Fim de uma fonte:**

```json
{"source":"macro","status":"partial","duration_ms":4120,
 "stats":{"ok":27,"error":1,"skipped":0}}
```

**Fim do job:**

```json
{"status":"partial","duration_ms":6890,
 "summary":{"macro":"partial","financials":"succeeded","stock":"succeeded","news":"succeeded"},
 "results_url":"/v1/collections/col_01JF.../results"}
```

### Máquinas de estado

**Item (`item_status`)**: `ok` · `error` · `skipped` · `empty`

**Fonte:**

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: source.started
    running --> running: source.progress
    running --> succeeded: source.completed (0 erros)
    running --> partial: source.completed (alguns erros)
    running --> failed: source.failed
    queued --> skipped: fonte não pedida / não aplicável
    succeeded --> [*]
    partial --> [*]
    failed --> [*]
    skipped --> [*]
```

**Job:** `queued` → `running` → `succeeded` | `partial` | `failed`

| Status do job | Regra |
|---|---|
| `succeeded` | todas as fontes `succeeded` ou `skipped` |
| `partial` | ao menos uma `partial` ou `failed`, mas ao menos uma com dados |
| `failed` | nenhuma fonte trouxe dados, ou `job.failed` |

### Garantias

1. Eventos de **uma mesma fonte** chegam em ordem (`step` crescente). Fontes diferentes se intercalam.
2. `source.started` sempre antes de qualquer `source.progress` daquela fonte.
3. Todo `source.started` termina em exatamente um `source.completed` **ou** `source.failed`.
4. `job.completed` / `job.failed` é sempre o **último** evento; depois dele o servidor fecha o stream.
5. `percent` = `round(step / total_steps * 100)`, nunca diminui.
6. O servidor guarda os eventos do job por **10 min** após o fim: reconectar com `Last-Event-ID: 14` reenvia
   do `seq` 15 em diante; conectar sem o header reenvia tudo desde o `seq` 1 (o frontend pode entrar atrasado).

### Timeouts por fonte

| Fonte | Timeout total | Ao estourar |
|---|---|---|
| `macro` | 20 s | séries pendentes viram `item_status: error`, fonte termina `partial` |
| `financials` | 45 s | `source.failed` com `SOURCE_TIMEOUT` |
| `stock` | 10 s | `source.failed` com `SOURCE_TIMEOUT` |
| `news` | 15 s | termos pendentes viram `error`, fonte `partial` |

---

## 5. Endpoint 4 — Snapshot (fallback por polling)

```http
GET /v1/collections/{job_id}
```

Para quando SSE não estiver disponível (proxy corporativo) ou a aba voltou do segundo plano.

```json
{
  "job_id": "col_01JF...",
  "status": "running",
  "last_seq": 21,
  "institution": { "institution_id": "60872504", "name": "Itaú Unibanco Holding S.A.", "primary_ticker": "ITUB4" },
  "sources": [
    { "source": "macro",      "status": "running",   "step": 19, "total_steps": 28, "percent": 68, "stats": {"ok":18,"error":1,"skipped":0} },
    { "source": "financials", "status": "running",   "step": 1,  "total_steps": 2,  "percent": 50 },
    { "source": "stock",      "status": "succeeded", "step": 2,  "total_steps": 2,  "percent": 100, "duration_ms": 812 },
    { "source": "news",       "status": "queued",    "step": 0,  "total_steps": 3,  "percent": 0 }
  ],
  "created_at": "2026-12-06T14:03:11Z",
  "finished_at": null
}
```

Polling recomendado: a cada **1 s** enquanto `status` for `queued`/`running`.

`DELETE /v1/collections/{job_id}` → cancela (`204`). As fontes em andamento terminam como `failed` com
`error.code = "CANCELLED"` e o stream emite `job.completed` com `status: "failed"`.

---

## 6. Endpoint 5 — Resultados

```http
GET /v1/collections/{job_id}/results
```

| Status | Quando |
|---|---|
| `200` | job terminado (`succeeded` ou `partial`) |
| `409` `JOB_NOT_FINISHED` | ainda rodando — esperar `job.completed` |
| `404` `JOB_NOT_FOUND` | id inexistente ou expirado (TTL 1 h) |

```json
{
  "job_id": "col_01JF...",
  "institution": { "institution_id": "60872504", "name": "Itaú Unibanco Holding S.A.", "primary_ticker": "ITUB4" },
  "period": { "start": "2024-01", "end": "2024-12" },
  "macro": {
    "status": "partial",
    "series": [
      { "key": "taxa_selic_efetiva_diaria", "code": 11, "group": "juros",
        "unit": "% a.d.", "points": [ { "date": "2024-12-02", "value": 0.0414 } ], "error": null },
      { "key": "taxa_cambio_euro_compra_diario", "code": 21620, "group": "cambio",
        "unit": "R$", "points": [], "error": "timeout" }
    ]
  },
  "financials": {
    "status": "succeeded",
    "scope": "prudencial",
    "data_quality": { "stable_until": "2024-12", "unstable_status": "skipped_no_range" },
    "records": [
      { "competencia": "2024-12", "conta": "lucro_liquido", "valor": 10213000000.0 }
    ]
  },
  "stock": {
    "status": "succeeded",
    "ticker": "ITUB4",
    "quote": {
      "price": 34.12, "change_percent": -0.84, "currency": "BRL",
      "day_low": 33.9, "day_high": 34.5, "volume": 18234500,
      "market_cap": 334000000000, "price_earnings": 8.7,
      "fifty_two_week_low": 28.1, "fifty_two_week_high": 37.9,
      "market_time": "2026-12-06T13:59:00Z", "logo_url": "https://..."
    },
    "history": [ { "date": "2026-12-05", "close": 34.41 } ]
  },
  "news": {
    "status": "succeeded",
    "terms": ["Itaú", "Itaú Unibanco", "ITUB4"],
    "articles": [
      { "title": "...", "url": "https://...", "source_name": "InfoMoney",
        "published_at": "2026-12-05T18:20:00Z", "term": "Itaú", "sentiment": null }
    ]
  }
}
```

Uma fonte `failed` ou `skipped` vem como `{ "status": "failed", "error": {...} }` sem os demais campos — o
frontend **nunca** deve assumir que todas as chaves de dados existem.

---

## 7. Formato de erro (todas as rotas)

```json
{
  "error": {
    "code": "INSTITUTION_NOT_FOUND",
    "message": "Instituição 99999999 não encontrada no seed de bancos.",
    "details": { "institution_id": "99999999" },
    "request_id": "req_7f3a1c"
  }
}
```

| `code` | HTTP | Mensagem sugerida na UI |
|---|---|---|
| `VALIDATION_ERROR` | 422 | destacar o campo inválido (`details.fields`) |
| `INSTITUTION_NOT_FOUND` | 404 | "Banco não encontrado." |
| `JOB_NOT_FOUND` | 404 | "Essa coleta expirou. Inicie de novo." |
| `JOB_NOT_FINISHED` | 409 | (interno — não mostrar) |
| `TOO_MANY_JOBS` | 429 | "Aguarde as coletas em andamento terminarem." |
| `SEED_UNAVAILABLE` | 503 | "Base de bancos indisponível." |
| `SOURCE_TIMEOUT` | — (em evento) | "A fonte X demorou demais para responder." |
| `SOURCE_HTTP_ERROR` | — (em evento) | "A fonte X respondeu com erro (HTTP n)." |
| `SOURCE_UNAVAILABLE` | — (em evento) | "A fonte X está fora do ar." |
| `CANCELLED` | — (em evento) | "Coleta cancelada." |

---

## 8. Tipos TypeScript (copiar para o frontend)

```ts
// ---------- comum ----------
export type SourceKey = "macro" | "financials" | "stock" | "news";
export type SourceStatus = "queued" | "running" | "succeeded" | "partial" | "failed" | "skipped";
export type JobStatus = "queued" | "running" | "succeeded" | "partial" | "failed";
export type ItemStatus = "ok" | "error" | "skipped" | "empty";

export interface ApiError {
  code: string;
  message: string;
  details?: Record<string, unknown>;
  request_id?: string;
}

export interface InstitutionRef {
  institution_id: string; // cnpj_8
  name: string;
  primary_ticker: string | null;
}

// ---------- busca ----------
export interface BankSearchResult extends InstitutionRef {
  segment: string;
  tickers: string[];
  logo_url: string | null;
  match: { field: "bank_code" | "nome_ifdata" | "nome_brapi"; score: number };
}
export interface BankSearchResponse { query: string; results: BankSearchResult[] }

// ---------- disparo ----------
export interface CreateCollectionRequest {
  institution_id: string;
  period?: { start: string; end: string }; // "YYYY-MM"
  sources?: SourceKey[];
  options?: {
    macro_months?: number;
    ifdata_scope?: "individual" | "prudencial" | "financeiro";
    news_page_size?: number;
  };
}
export interface CreateCollectionResponse {
  job_id: string;
  status: JobStatus;
  institution: InstitutionRef;
  sources: { source: SourceKey; label: string; total_steps: number }[];
  events_url: string;
  snapshot_url: string;
  results_url: string;
  created_at: string;
}

// ---------- eventos SSE ----------
interface BaseEvent { job_id: string; seq: number; ts: string }

export type CollectionEvent =
  | ({ type: "job.started"; sources: SourceKey[] } & BaseEvent)
  | ({ type: "source.started"; source: SourceKey; label: string; total_steps: number } & BaseEvent)
  | ({ type: "source.progress"; source: SourceKey; step: number; total_steps: number;
       percent: number; item: string; item_status: ItemStatus; message: string } & BaseEvent)
  | ({ type: "source.completed"; source: SourceKey; status: "succeeded" | "partial";
       stats: { ok: number; error: number; skipped: number }; duration_ms: number } & BaseEvent)
  | ({ type: "source.failed"; source: SourceKey; error: ApiError; duration_ms: number } & BaseEvent)
  | ({ type: "job.completed"; status: Exclude<JobStatus, "queued" | "running">;
       summary: Record<SourceKey, SourceStatus>; duration_ms: number; results_url: string } & BaseEvent)
  | ({ type: "job.failed"; error: ApiError } & BaseEvent);

// ---------- snapshot ----------
export interface SourceSnapshot {
  source: SourceKey;
  status: SourceStatus;
  step: number;
  total_steps: number;
  percent: number;
  stats?: { ok: number; error: number; skipped: number };
  duration_ms?: number;
  error?: ApiError;
}
export interface CollectionSnapshot {
  job_id: string;
  status: JobStatus;
  last_seq: number;
  institution: InstitutionRef;
  sources: SourceSnapshot[];
  created_at: string;
  finished_at: string | null;
}
```

### Exemplo de consumo

```ts
const EVENT_TYPES = [
  "job.started", "source.started", "source.progress",
  "source.completed", "source.failed", "job.completed", "job.failed",
] as const;

export function watchCollection(eventsUrl: string, onEvent: (e: CollectionEvent) => void) {
  const es = new EventSource(eventsUrl); // reconecta sozinho e reenvia Last-Event-ID
  for (const type of EVENT_TYPES) {
    es.addEventListener(type, (msg) => {
      const data = JSON.parse((msg as MessageEvent).data);
      onEvent({ type, ...data } as CollectionEvent);
      if (type === "job.completed" || type === "job.failed") es.close();
    });
  }
  return () => es.close();
}
```

---

## 9. Mapeamento evento → tela

```
┌─────────────────────────────────────────────────────────────┐
│  🔍  [ itau                                          ]      │
│      ┌─────────────────────────────────────────────┐        │
│      │ Itaú Unibanco Holding S.A.   ITUB4  ITUB3   │        │
│      └─────────────────────────────────────────────┘        │
├─────────────────────────────────────────────────────────────┤
│  Itaú Unibanco · ITUB4 · 2024-01 → 2024-12      [Cancelar]  │
│                                                             │
│  ✅ Cotações (Brapi)              ██████████ 100%   0,8 s   │
│  ⏳ Indicadores macro (BCB SGS)   ██████▌░░░  68%  19/28    │
│     └ taxa_cambio_euro_compra_diario  ⚠ timeout             │
│  ⏳ Balanços (BCB IF.data)        █████░░░░░  50%   1/2     │
│  ⏸ Notícias (NewsAPI)             ░░░░░░░░░░   0%  na fila  │
│                                                             │
│  ▸ log ao vivo (últimos `message`)                          │
└─────────────────────────────────────────────────────────────┘
```

| Evento | Efeito na UI |
|---|---|
| resposta do `POST` | cria os 4 cartões em `queued` (⏸) |
| `source.started` | cartão vira `running` (⏳), barra animada |
| `source.progress` | atualiza barra (`percent`), contador `step/total_steps`; se `item_status = error`, adiciona linha ⚠ embaixo; joga `message` no log |
| `source.completed` `succeeded` | ✅ + `duration_ms` |
| `source.completed` `partial` | ⚠ amarelo + "27 de 28 séries" (de `stats`) |
| `source.failed` | ❌ vermelho + `error.message` + botão "Tentar só esta fonte" (novo `POST` com `sources: [x]`) |
| `job.completed` | busca `results_url` e troca para o painel de resultados (fontes que falharam aparecem como cartão de erro, não somem) |
| erro do `EventSource` | após 3 reconexões falhas → cai para polling no `snapshot_url` |

---

## 10. O que já existe no backend × o que falta construir

O backend atual expõe **apenas rotas de ingestão síncronas** (`POST /v1/ingest/*`) que coletam, publicam no
Kafka e devolvem só um resumo. Elas são a base, mas não atendem este contrato sozinhas.

| Peça do contrato | Situação hoje | O que precisa |
|---|---|---|
| `GET /v1/banks/search` | não existe; o seed existe (`src/data/seeds/dim_bank_seed.csv`) | router novo lendo o seed, normalização sem acento, agrupar por `cnpj_8` |
| `POST /v1/collections` | não existe | registro de jobs em memória (dict ou Redis), `asyncio.create_task` rodando os 4 services |
| SSE `/events` | não existe | fila de eventos por job (`asyncio.Queue` + lista para replay) e `StreamingResponse` |
| Progresso por série (macro) | `execute_macro_ingestion` usa `asyncio.gather` → só sabe o fim de tudo | trocar por `asyncio.as_completed` (ou callback) para emitir um evento por série |
| Progresso IF.data | `fetch_one_bank` já separa faixa estável/instável | emitir um evento ao fim de cada faixa |
| Progresso Brapi / News | services já iteram por ticker / termo | emitir um evento por iteração |
| `/results` | os schemas de resposta foram enxugados (`StockPriceResult` sem preço, `IngestMacroResponse` sem `resultados`) | guardar o payload completo no job e servir aqui, mantendo `/v1/ingest/*` enxutas |
| Termos de notícia | `IngestNewsRequest.termos` vem do cliente | derivar do seed: `nome_ifdata` simplificado + `primary_ticker` |
| CORS | não configurado em `main.py` | `CORSMiddleware` liberando a origem do frontend (ex.: `http://localhost:5173`) |

### Pontos encontrados no código que afetam este fluxo

Itens observados durante a leitura — **não foram alterados**:

1. **Seed com CNPJ errado para o Banco do Brasil** — `BBAS3` e `BBAS3F` apontam para `10690848`
   (*Banco da China Brasil S.A.*). A busca por "banco do brasil" traria balanços de outra instituição.
2. **`services/micro_services.py`** — o `await kafka_producer.send(...)` está **fora** do `for registro`,
   então só o último registro de cada banco é publicado, embora `events_published` conte todos.
3. **`route_macro.py`** — o `meses` do request é lido mas não repassado a `execute_macro_ingestion`
   (sempre coleta 12 meses); `options.macro_months` deste contrato depende disso.
4. **`DEFAULT_SERIES_MAP` duplicado** em `route_macro.py` e `services/macro_services.py` (este último com
   encoding quebrado nos comentários). O `total_steps` de `macro` deve vir de uma única fonte.
5. **`IngestBankFinancialsRequest`** calcula o padrão com `datetime.now().month - 6`, que dá mês `00` ou
   negativo de janeiro a junho.

---

## 11. Versionamento deste contrato

- Campos **novos** em respostas/eventos podem ser adicionados sem aviso → o frontend deve **ignorar campos
  desconhecidos**.
- Tipos de evento **novos** podem surgir → o frontend deve ignorar `event` que não conhece.
- Remover/renomear campo, mudar tipo ou semântica → nova versão de rota (`/v2/...`), com `/v1` mantida por
  pelo menos uma fase do roadmap.
