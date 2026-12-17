# BSIW — Data

Dados de referência versionados junto com o código.

| Arquivo | O que tem |
|---|---|
| `seeds/dim_bank_seed.csv` | lista de bancos (cerca de 600 linhas) |
| `seeds/legado/dim_bank_seed.csv` | versão antiga e menor do seed, guardada só para consulta |

## dim_bank_seed.csv

| Coluna | O que é |
|---|---|
| `bank_code` | ticker na B3 (ex.: `ITUB4`); banco sem ação usa o CNPJ-8 |
| `cnpj_8` | 8 primeiros dígitos do CNPJ, a chave do IF.data |
| `nome_ifdata` | nome no cadastro do BCB |
| `nome_brapi` | nome ou ticker na brapi.dev |
| `segmento` | segmento no BCB (Banco Múltiplo, Comercial…) |
| `score` | nota da semelhança de nomes feita por `scripts/discovery_banks.py` |

Quem lê este arquivo:

- `collectors/micro_bcb`, para achar o CNPJ de cada banco;
- `src_analytics_api`, para traduzir o que o usuário digita (`itau`) em ticker e CNPJ;
- o `BSIW-Frontend`, para a lista de bancos da busca.

As imagens Docker da Analytics API e do Frontend copiam o seed no build: se ele mudar, refaça o build.
