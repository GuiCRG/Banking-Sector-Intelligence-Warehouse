# BSIW — Scripts (Hub)

Scripts avulsos, rodados à mão.

| Arquivo | O que faz |
|---|---|
| `discovery_banks.py` | monta o seed de bancos (`dim_bank_seed.csv`) cruzando a brapi.dev com o cadastro do IF.data |

## discovery_banks.py

1. Busca na brapi.dev os tickers do setor financeiro.
2. Procura cada nome no cadastro do IF.data por semelhança de texto (fuzzy match) e pega o CNPJ-8.
3. Opcionalmente, fica só com Banco Múltiplo, Comercial e de Investimento.
4. Grava o CSV ordenado pela nota (`score`) da semelhança.

```powershell
python src/scripts/discovery_banks.py --somente-bancos --min-score 80
```

| Opção | Padrão | O que é |
|---|---|---|
| `--sector` | `Finance` | setor na brapi |
| `--limit` | `100` | quantos tickers buscar |
| `--min-score` | `80` | nota mínima da semelhança para aceitar |
| `--competencia` | `2024-12` | mês do cadastro do BCB |
| `--brapi-token` | nenhum | token da brapi, se o setor ou o limite exigirem |
| `--somente-bancos` | desligado | filtra pelos segmentos bancários |

A semelhança de nomes pode casar o banco errado: revise as linhas de `score` baixo antes de usar o CSV.
Itaú, Bradesco, Banco do Brasil e Santander têm o CNPJ fixo no script (`CNPJ_CONHECIDOS`). O script grava em
`data/seeds/` na raiz do projeto; o seed que a aplicação lê fica em `src/data/seeds/`, então copie o arquivo para
lá depois de revisar.
