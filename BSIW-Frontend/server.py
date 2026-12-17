"""
Servidor do frontend BSIW (fica FORA do projeto do backend e so le arquivos dele).

O navegador so enxerga rotas neutras deste servidor; os enderecos e detalhes internos do backend ficam aqui dentro:

  /bancos      lista de instituicoes (lida, somente leitura, do seed dim_bank_seed.csv)
  /estado      {"ok": true|false}  -> o servico de dados esta no ar?
  /consulta    ?banco=<nome>&novo=0|1 -> dados do banco (novo=1 busca nas fontes o que faltar)
  arquivos     apenas os da lista PUBLICOS (nada de server.py, README, backups)

Uso:
    python server.py                    # http://127.0.0.1:5173, API em http://127.0.0.1:8001
    python server.py --host 0.0.0.0 --api http://bsiw-analytics:8001 --seed /app/dim_bank_seed.csv   # no container
"""

import argparse
import csv
import json
import urllib.error
import urllib.parse
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUBLICOS = {"/", "/index.html", "/styles.css", "/app.js", "/data.js", "/backdrop.js", "/favicon.ico"}
OCULTAR = ("kafka", "redis", "offset", "partition")      # chaves internas que nao vao para o navegador
CAMPOS_SEED = ("bank_code", "cnpj_8", "nome_ifdata", "nome_brapi", "segmento", "score")
SEED_REL = Path("src") / "data" / "seeds" / "dim_bank_seed.csv"
# onde procurar o seed quando --seed nao e informado: ao lado do server.py (imagem Docker),
# na raiz do projeto (pasta BSIW-Frontend dentro dele) ou no projeto vizinho
SEEDS = [HERE / "dim_bank_seed.csv", HERE.parent / SEED_REL, HERE.parent / "Banking Sector Intelligence Warehouse" / SEED_REL]


def limpar(v):
    """Remove detalhes internos do backend e abre os itens que chegam como texto JSON."""
    if isinstance(v, dict):
        return {k: limpar(x) for k, x in v.items() if not any(t in k.lower() for t in OCULTAR)}
    if isinstance(v, list):
        return [limpar(x) for x in v]
    if isinstance(v, str) and v[:1] in "{[":
        try:
            return limpar(json.loads(v))
        except ValueError:
            return v
    return v


class Handler(SimpleHTTPRequestHandler):
    api_base = "http://127.0.0.1:8001"
    seed = next((p for p in SEEDS if p.exists()), SEEDS[0])
    server_version = "BSIW"
    sys_version = ""

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, fmt, *args):  # log curto
        print("  ", self.address_string(), fmt % args)

    def _json(self, code: int, payload) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(url.query)
        if url.path == "/bancos":
            return self._bancos()
        if url.path == "/estado":
            return self._estado()
        if url.path == "/consulta":
            return self._consulta((q.get("banco") or [""])[0], (q.get("novo") or ["0"])[0] == "1")
        if url.path in PUBLICOS or (url.path.startswith("/fonts/") and ".." not in url.path):
            return super().do_GET()
        return self._json(404, {"erro": "nao encontrado"})

    def do_HEAD(self):
        self.send_error(405)

    def _bancos(self):
        path = self.seed
        if not path.exists():
            return self._json(503, {"erro": "indisponivel"})
        with open(path, newline="", encoding="utf-8-sig") as f:  # somente leitura
            rows = [{k: r.get(k, "") for k in CAMPOS_SEED} for r in csv.DictReader(f)]
        return self._json(200, {"rows": rows})

    def _api(self, caminho: str, timeout: float):
        req = urllib.request.Request(self.api_base.rstrip("/") + caminho, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"null")
            except ValueError:
                return e.code, None
        except Exception:  # servico fora do ar
            return 0, None

    def _estado(self):
        code, body = self._api("/openapi.json", 4)
        return self._json(200, {"ok": code == 200 and "/all-sync/" in ((body or {}).get("paths") or {})})

    def _consulta(self, banco: str, novo: bool):
        if not banco.strip() or len(banco) > 120:
            return self._json(400, {"erro": "banco invalido"})
        qs = urllib.parse.urlencode({"banco": banco, "coletar": "true" if novo else "false"})
        code, body = self._api("/all-sync/?" + qs, 90)
        if code in (200, 202) and isinstance(body, dict):
            return self._json(code, limpar(body))
        if code == 0:
            return self._json(503, {"erro": "indisponivel"})
        return self._json(code if code in (404, 422) else 502, {"erro": "sem dados" if code == 404 else "falha"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5173)
    ap.add_argument("--api", default="http://127.0.0.1:8001")
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 dentro de container")
    ap.add_argument("--seed", default=None, help="caminho do dim_bank_seed.csv")
    args = ap.parse_args()

    Handler.api_base = args.api
    if args.seed:
        Handler.seed = Path(args.seed)
    server = ThreadingHTTPServer((args.host, args.port), partial(Handler, directory=str(HERE)))
    print(f"BSIW frontend em http://{args.host}:{args.port}  (seed: {Handler.seed})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
