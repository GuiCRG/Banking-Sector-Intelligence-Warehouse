
from loguru import logger

from core.kafka_producer import kafka_producer 
from collectors.news_api.collector import fetch_news_for_terms, expandir_termos
from schemas.news_schema import IngestNewsResponse, NewsTermResult, IngestNewsRequest



def _extract_article_fields(article: dict) -> dict:
    """JSON da NewsAPI (camelCase, source aninhado) → campos planos em snake_case."""
    return {
        "title": article.get("title"),
        "description": article.get("description"),
        "url": article.get("url"),
        "published_at": article.get("publishedAt"),
        "source_name": (article.get("source") or {}).get("name"),
        "author": article.get("author"),
        "content": article.get("content"),
    }



def _normalize_news_record(termo: str, total_results: int, artigos: list[dict]) -> dict:
    """Evento único por termo que vai pro Kafka (raw.news): todos os artigos juntos."""
    return {
        "source": "newsapi",
        "term": termo,
        "total_results": total_results,
        "article_count": len(artigos),
        "articles": [_extract_article_fields(a) for a in artigos],
    }


async def execute_news_ingestion(req: IngestNewsRequest) -> IngestNewsResponse:
    respostas = await fetch_news_for_terms(
        req.termos,
        sources=["info-money", "globo", "google-news-br", "blasting-news-br"], language=req.idioma, sort_by="publishedAt",
        page_size=req.page_size, buscar_apenas_no_titulo=req.buscar_apenas_no_titulo,
    )

    resultados = []

    for termo in req.termos:
        artigos, vistas, total = [], set(), 0
        for variante in expandir_termos([termo]):          # ["itau", "itaú"]
            payload = respostas.get(variante)
            if not payload:
                continue
            total += payload.get("totalResults", 0)
            for a in payload.get("articles", []):
                if a.get("title") == "[Removed]" or a.get("url") in vistas:
                    continue
                vistas.add(a.get("url"))
                artigos.append(a)

        publicados = 0        
        erro = None  

        if artigos:
            # Um único evento por termo, com todos os artigos dentro.
            try:
                await kafka_producer.send("raw.news", _normalize_news_record(termo, total, artigos))
                publicados = len(artigos)
            except Exception as exc:  # noqa: BLE001
                logger.error("Falha ao publicar notícias de {}: {}", termo, exc)
                erro = str(exc)

        status_termo = "failed" if erro else ("ok" if artigos else "empty")
        resultados.append(NewsTermResult(
            termo=termo, status=status_termo,
            total_results=total, published=publicados, error=erro,
        ))

    return IngestNewsResponse(status="accepted", results=resultados)
