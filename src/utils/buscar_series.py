import requests
import pandas as pd

def buscar_series_bcb(termo_busca, max_resultados=10):
    url = "https://dadosabertos.bcb.gov.br/api/3/action/package_search"
    params = {
        "q": termo_busca,
        "rows": max_resultados
    }
    
    response = requests.get(url, params=params)
    response.raise_for_status()
    dados = response.json()
    
    resultados = []
    for item in dados["result"]["results"]:
        # Extrai os metadados principais de cada conjunto
        resultados.append({
            "titulo": item.get("title"),
            "id_pacote": item.get("name"),
            "notas": item.get("notes"),
            "periodicidade": item.get("frequency", "N/A"),
            "atualizado_em": item.get("metadata_modified")
        })
        
    return pd.DataFrame(resultados)




# Exemplo de consulta por "inflação" ou "selic"
df_meta = buscar_series_bcb("selic", max_resultados=10)
print(df_meta[["titulo", "periodicidade"]])