import asyncio
import httpx
from loguru import logger
from core.http_client import http_client
from utils.setup_logging import setup_logging
from utils.timed import timed
import functools 


setup_logging(level="DEBUG")



@timed('fetch_bcb_series')
async def fetch_bcb_series(dicionary_serie: dict, meses: int = 12) -> dict:
    """
    Busca qualquer série temporal do BCB (SGS) de forma dinâmica a partir de um dicionário.
    Ex: {'nome_serie': 'SELIC', 'codigo_serie': 12}
    """


    item = dicionary_serie['nome_serie']
    codigo_serie = dicionary_serie['codigo_serie']

    logger.info('--' * 60)
    logger.info(' ' * 60)
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo_serie}/dados/ultimos/{meses}?formato=json"
    logger.info(f"Connecting to BCB API - Collecting {item} [SERIE {codigo_serie}] in last {meses} months: {url}")

    try:

        timeout = httpx.Timeout(
                connect=3.9,   # socket + TLS
                read=0.7,      # entre chunks
                write=5.0, pool=5.0,
        )


        response = await http_client.client.get(url,timeout=timeout)
        response.raise_for_status()
        
        data = response.json()
        logger.success(f"Serie {item} ({codigo_serie}) collected with success. Items: {len(data)}")
        logger.success(data)

        
        return {
            "nome_serie": item,
            "codigo_serie": codigo_serie,
            "data": data,
            "error": None
        }


    except httpx.HTTPStatusError as exc:
        msg_erro = f"Source BCB - {item} (SERIE {codigo_serie}) returned HTTP error {exc.response.status_code}"
        logger.error(msg_erro)
        return {
            "nome_serie": item,
            "codigo_serie": codigo_serie,
            "data": None,
            "error": msg_erro
        }



    except httpx.RequestError as exc:
        msg_erro = f"Source BCB - {item} (SERIE {codigo_serie}) unavailable or Timeout: {exc}"
        logger.error(msg_erro)
        return {
            "nome_serie": item,
            "codigo_serie": codigo_serie,
            "data": None,
            "error": msg_erro
        }

    

#---------------------------------------------------------------------------------
# TESTE DA FUNCAO fetch_bcb_series
# async def main():


#     series = [
#         # --- 1. Juros e Política Monetária ---
#         {"nome_serie": "taxa_selic_efetiva_diaria", "codigo_serie": 11},
#         {"nome_serie": "taxa_cdi_diario", "codigo_serie": 12},
#         {"nome_serie": "meta_taxa_selic_copom_diaria", "codigo_serie": 432},
#         {"nome_serie": "taxa_selic_anualizada_base_252", "codigo_serie": 1178},
#         {"nome_serie": "taxa_selic_acumulada_mes", "codigo_serie": 4390},
#         {"nome_serie": "taxa_tr_diaria", "codigo_serie": 226},
#         {"nome_serie": "taxa_tlp_mensal", "codigo_serie": 7805},

#         # --- 2. Inflação (IPCA) ---
#         {"nome_serie": "ipca_variacao_mensal", "codigo_serie": 433},
#         {"nome_serie": "ipca_acumulado_12_meses", "codigo_serie": 13522},

#         # --- 3. Câmbio (Dólar e Euro PTAX) ---
#         {"nome_serie": "taxa_cambio_dolar_ptax_venda_diario", "codigo_serie": 1},
#         {"nome_serie": "taxa_cambio_dolar_ptax_compra_diario", "codigo_serie": 10813},
#         {"nome_serie": "taxa_cambio_euro_venda_diario", "codigo_serie": 21619},
#         {"nome_serie": "taxa_cambio_euro_compra_diario", "codigo_serie": 21620},

#         # --- 4. Atividade Econômica e Confiança ---
#         {"nome_serie": "ibc_br_indice_atividade_economica", "codigo_serie": 24363},
#         {"nome_serie": "emprego_formal_saldo_caged", "codigo_serie": 20541},
#         {"nome_serie": "comprometimento_renda_familias_divida", "codigo_serie": 19882},

#         # --- 5. Expectativas de Mercado (Focus) ---
#         {"nome_serie": "expectativa_ipca_12m_focus", "codigo_serie": 29043},
#         {"nome_serie": "expectativa_selic_fim_ano_focus", "codigo_serie": 29040},

#         # --- 6. Inadimplência e Risco de Crédito ---
#         {"nome_serie": "taxa_inadimplencia_carteira_total_sistema_financeiro", "codigo_serie": 21082},
#         {"nome_serie": "taxa_inadimplencia_carteira_pj", "codigo_serie": 21083},
#         {"nome_serie": "taxa_inadimplencia_carteira_pf", "codigo_serie": 21084},
#         {"nome_serie": "taxa_inadimplencia_pf_credito_livre", "codigo_serie": 21085},
#         {"nome_serie": "taxa_inadimplencia_pj_credito_livre", "codigo_serie": 21086},
#         {"nome_serie": "taxa_inadimplencia_credito_direcionado", "codigo_serie": 21101},

#         # --- 7. Margem, Crédito e Provisões (DRE Bancária) ---
#         {"nome_serie": "saldo_total_operacoes_credito_sistema_financeiro", "codigo_serie": 20631},
#         {"nome_serie": "margem_financeira_bruta_concessoes_spread_bancario", "codigo_serie": 20714},
#         {"nome_serie": "taxa_media_juros_operacoes_credito_livre", "codigo_serie": 20716},
#         {"nome_serie": "pdd_provisao_devedores_duvidosos_carteira_total", "codigo_serie": 21088}
#     ]


#     for serie in series:
#         response = await fetch_bcb_series(dicionary_serie=serie)

