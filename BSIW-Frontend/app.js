/* BSIW — JavaScript basico, sem bibliotecas.
 * O usuario escolhe um banco; a tela pede os dados ao servidor (/consulta) e preenche os tres cartoes. */

const $ = seletor => document.querySelector(seletor);
let bancos = [];      // instituicoes do cadastro
let atual = null;     // banco em exibicao
let pedido = 0;       // numero do ultimo pedido (descarta respostas atrasadas)

/* ---------- formatacao ---------- */
const limpo = t => String(t ?? "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
const seguro = t => String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const numero = (v, casas = 2) => Number(v).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
function grande(v) {
  const a = Math.abs(v);
  if (a >= 1e12) return numero(v / 1e12) + " tri";
  if (a >= 1e9) return numero(v / 1e9, 1) + " bi";
  if (a >= 1e6) return numero(v / 1e6, 1) + " mi";
  return numero(v, 0);
}
function data(v) {
  const s = String(v ?? ""), br = s.match(/^(\d{2})\/(\d{2})\/(\d{4})/);
  const d = br ? new Date(+br[3], +br[2] - 1, +br[1]) : new Date(s);
  return isNaN(d) ? null : d;
}
const dia = d => d ? d.toLocaleDateString("pt-BR") : "—";
const trimestre = d => d ? `${Math.floor(d.getMonth() / 3) + 1}º tri/${d.getFullYear()}` : "—";

/* ---------- cadastro de bancos ---------- */
function nomeCurto(nome) {
  const s = nome.replace(/S\.A\.?|HOLDING|\(BRASIL\)/g, "").replace(/^\s*(BANCO|BCO)\s+(DO |DA |DE )?/, "").replace(/\s+/g, " ").trim();
  return s.toLowerCase().replace(/(^|[\s-])(\p{L})/gu, (m, a, b) => a + b.toUpperCase()).replace(/\b(D[aeo]s?|E)\b/g, m => m.toLowerCase())
    .replace(/\b(Btg|Xp|Bmg|Abc|Brb|Br)\b/g, m => m.toUpperCase());
}
async function carregarBancos() {
  const linhas = (await (await fetch("/bancos")).json()).rows;
  const porCnpj = new Map();
  for (const l of linhas) {
    if (!porCnpj.has(l.cnpj_8)) porCnpj.set(l.cnpj_8, { cnpj: l.cnpj_8, nome: l.nome_ifdata, curto: nomeCurto(l.nome_ifdata), tipo: l.segmento, codigos: [], naBolsa: false });
    const b = porCnpj.get(l.cnpj_8);
    if (l.bank_code !== l.cnpj_8) { b.naBolsa = true; if (!/F$/.test(l.bank_code)) b.codigos.push(l.bank_code); }
  }
  bancos = [...porCnpj.values()];
  // termo enviado ao servidor: a primeira palavra do nome que so este banco tem; senao, o codigo
  for (const b of bancos) {
    const palavra = limpo(b.curto).split(" ").find(p => p.length > 2 && bancos.filter(o => limpo(o.nome).includes(p)).length === 1);
    b.termo = palavra || b.codigos[0] || b.cnpj;
  }
  $("#atalhos").innerHTML = bancos.filter(b => b.naBolsa).slice(0, 15)
    .map(b => `<button data-cnpj="${b.cnpj}">${seguro(b.curto)}</button>`).join("");
}

/* ---------- busca ---------- */
function procurar(texto) {
  const t = limpo(texto);
  if (t.length < 2) return [];
  return bancos.filter(b => limpo(b.nome).includes(t) || b.codigos.some(c => limpo(c).startsWith(t)) || b.cnpj.startsWith(t)).slice(0, 6);
}
function mostrarSugestoes() {
  const achados = procurar($("#campo").value), lista = $("#sugestoes");
  lista.hidden = $("#campo").value.trim().length < 2;
  lista.innerHTML = achados.length
    ? achados.map((b, i) => `<li data-cnpj="${b.cnpj}" class="${i ? "" : "sel"}">${seguro(b.curto)}<small>${seguro(b.codigos.slice(0, 2).join(" · "))}</small></li>`).join("")
    : `<li>Não encontramos esse banco.</li>`;
}
$("#campo").addEventListener("input", mostrarSugestoes);
$("#busca").addEventListener("submit", e => { e.preventDefault(); const b = procurar($("#campo").value)[0]; if (b) escolher(b); });
$("#sugestoes").addEventListener("click", e => { const li = e.target.closest("li[data-cnpj]"); if (li) escolher(bancos.find(b => b.cnpj === li.dataset.cnpj)); });
$("#atalhos").addEventListener("click", e => { const bt = e.target.closest("button"); if (bt) escolher(bancos.find(b => b.cnpj === bt.dataset.cnpj)); });
$("#denovo").addEventListener("click", () => atual && consultar(atual, true));
document.addEventListener("click", e => { if (!e.target.closest("#busca")) $("#sugestoes").hidden = true; });

function escolher(banco) {
  $("#campo").value = ""; $("#sugestoes").hidden = true;
  consultar(banco, true);
}

/* ---------- consulta ---------- */
// novo = true pede ao servico que busque nas fontes o que ainda nao tem guardado
async function consultar(banco, novo) {
  atual = banco;
  const meu = ++pedido;
  $("#codigo").textContent = [...banco.codigos.slice(0, 3), banco.tipo].join(" · ");
  $("#nome").textContent = banco.curto;
  $("#situacao").textContent = "Buscando no Banco Central, na bolsa e na imprensa…";
  $("#denovo").hidden = false; $("#denovo").disabled = true;
  document.querySelectorAll("#atalhos button").forEach(bt => bt.classList.toggle("sel", bt.dataset.cnpj === banco.cnpj));
  for (const id of ["#cBalanco", "#cAcao", "#cNoticias"]) $(id + " .corpo").innerHTML = `<p class="vazio">Buscando…</p>`;

  let resposta = null, codigo = 0;
  try {
    const r = await fetch(`/consulta?banco=${encodeURIComponent(banco.termo)}&novo=${novo ? 1 : 0}`);
    codigo = r.status; resposta = await r.json();
  } catch { /* sem conexao */ }
  if (meu !== pedido) return;             // o usuario ja escolheu outro banco

  const dados = codigo === 200 || codigo === 202 ? resposta : {};
  const itens = bloco => Object.values(dados[bloco] || {}).flatMap(x => x.items || []);
  const balanco = itens("bank_financials"), cotacoes = itens("stock_prices"), noticias = itens("news");
  mostrarBalanco(balanco); mostrarAcao(cotacoes); mostrarNoticias(noticias); mostrarEconomia(dados.macro_indicators);
  document.querySelectorAll(".cartao").forEach(c => { c.classList.remove("novo"); void c.offsetWidth; c.classList.add("novo"); });

  const completos = balanco.length && cotacoes.length && noticias.length;
  $("#situacao").textContent =
    codigo === 0 || codigo >= 500 ? "Não conseguimos falar com o serviço de dados. Tente de novo em instantes."
    : codigo === 404 ? "As fontes não têm dados deste banco no momento."
    : completos ? "Tudo o que encontramos, com a origem de cada número."
    : "Parte das fontes não respondeu agora. Mostramos o que já chegou.";
  $("#denovo").disabled = false;
}

const vazio = texto => `<p class="vazio">${texto}</p>`;
const NOMES_BALANCO = { lucro_liquido: "Lucro", ativo_total: "Tamanho (ativo total)", patrimonio_liquido: "Patrimônio", carteira_credito: "Empréstimos concedidos", indice_de_basileia: "Índice de Basileia" };
const chave = conta => limpo(conta).replace(/\s+/g, "_");
const valorBalanco = i => /indice|basileia/.test(chave(i.conta)) ? numero(i.valor * 100, 1) + "%" : "R$ " + grande(i.valor);

function mostrarBalanco(itens) {
  const corpo = $("#cBalanco .corpo");
  if (!itens.length) { corpo.innerHTML = vazio("O Banco Central ainda não nos entregou o balanço deste banco."); return; }
  const ultima = itens.map(i => i.date).sort().pop();                    // trimestre mais recente
  const doTrimestre = itens.filter(i => i.date === ultima);
  const principal = doTrimestre.find(i => chave(i.conta) === "lucro_liquido") || doTrimestre[0];
  const nome = i => NOMES_BALANCO[chave(i.conta)] || i.conta;
  corpo.innerHTML = `
    <div class="legenda"><span>${seguro(nome(principal))} no trimestre</span><span>${trimestre(data(ultima))}</span></div>
    <div class="numero">${valorBalanco(principal)}</div>
    <div class="linhas">${doTrimestre.filter(i => i !== principal).slice(0, 4).map(i => `<div><span>${seguro(nome(i))}</span><b>${valorBalanco(i)}</b></div>`).join("")}</div>`;
}

function mostrarAcao(itens) {
  const corpo = $("#cAcao .corpo");
  if (!itens.length) { corpo.innerHTML = vazio("Não há cotação na bolsa para esta instituição."); return; }
  const q = [...itens].sort((a, b) => data(a.market_time) - data(b.market_time)).pop();   // pregao mais recente
  const sobe = (q.change_percent ?? 0) >= 0;
  const linha = (rotulo, valor) => `<div><span>${rotulo}</span><b>${valor}</b></div>`;
  corpo.innerHTML = `
    <div class="legenda"><span>${seguro(q.ticker)} · preço da ação</span><span>${dia(data(q.market_time))}</span></div>
    <div class="numero">R$ ${numero(q.price)}${q.change_percent == null ? "" : `<small class="${sobe ? "sobe" : "desce"}">${sobe ? "▲" : "▼"} ${numero(Math.abs(q.change_percent))}%</small>`}</div>
    <div class="linhas">
      ${q.day_low == null ? "" : linha("Mínima e máxima do dia", `${numero(q.day_low)} – ${numero(q.day_high)}`)}
      ${q.volume == null ? "" : linha("Ações negociadas", grande(q.volume))}
      ${q.price_earnings == null ? "" : linha("Preço / lucro", numero(q.price_earnings, 1) + " anos")}
      ${q.market_cap == null ? "" : linha("Valor de mercado", "R$ " + grande(q.market_cap))}
    </div>`;
}

function mostrarNoticias(itens) {
  const corpo = $("#cNoticias .corpo");
  const vistos = new Set();                                                // a mesma materia pode vir repetida
  const unicas = itens.filter(n => n.title && !vistos.has(n.title) && vistos.add(n.title))
    .sort((a, b) => data(b.published_at) - data(a.published_at));
  if (!unicas.length) { corpo.innerHTML = vazio("Nenhuma notícia recente encontrada."); return; }
  const link = u => /^https?:\/\//i.test(u || "") ? seguro(u) : "#";
  corpo.innerHTML = `
    <div class="legenda"><span>Na imprensa</span><span>mais recente: ${dia(data(unicas[0].published_at))}</span></div>
    <div class="numero">${unicas.length}<small>matérias recentes</small></div>
    <div class="noticias">${unicas.slice(0, 4).map(n => `<a href="${link(n.url)}" target="_blank" rel="noopener">${seguro(n.title)}<small>${seguro(n.source_name || "imprensa")} · ${dia(data(n.published_at))}</small></a>`).join("")}</div>`;
}

const INDICADORES = [
  ["meta_taxa_selic_copom_diaria", "Selic (ao ano)", v => numero(v) + "%"],
  ["ipca_acumulado_12_meses", "Inflação em 12 meses", v => numero(v) + "%"],
  ["taxa_cambio_dolar_ptax_venda_diario", "Dólar", v => "R$ " + numero(v)],
  ["taxa_inadimplencia_carteira_total_sistema_financeiro", "Inadimplência", v => numero(v) + "%"],
  ["margem_financeira_bruta_concessoes_spread_bancario", "Spread bancário", v => numero(v) + " p.p."],
  ["taxa_media_juros_operacoes_credito_livre", "Juro médio dos empréstimos", v => numero(v) + "%"],
];
// todos os indicadores, por assunto: [serie, nome, unidade]
const TODOS = {
  "Juros": [["meta_taxa_selic_copom_diaria", "Selic (meta, ao ano)", "%"], ["taxa_selic_anualizada_base_252", "Selic efetiva (ao ano)", "%"], ["taxa_selic_acumulada_mes", "Selic no mês", "%"],
    ["taxa_selic_efetiva_diaria", "Selic efetiva (ao dia)", "%"], ["taxa_cdi_diario", "CDI (ao dia)", "%"], ["taxa_tr_diaria", "TR", "%"], ["taxa_tlp_mensal", "TLP (ao ano)", "%"]],
  "Inflação": [["ipca_variacao_mensal", "Inflação do mês (IPCA)", "%"], ["ipca_acumulado_12_meses", "Inflação em 12 meses (IPCA)", "%"]],
  "Câmbio": [["taxa_cambio_dolar_ptax_venda_diario", "Dólar (venda)", "R$"], ["taxa_cambio_dolar_ptax_compra_diario", "Dólar (compra)", "R$"],
    ["taxa_cambio_euro_venda_diario", "Euro (venda)", "R$"], ["taxa_cambio_euro_compra_diario", "Euro (compra)", "R$"]],
  "Atividade e emprego": [["ibc_br_indice_atividade_economica", "Atividade econômica (IBC-Br)", "índice"], ["emprego_formal_saldo_caged", "Empregos com carteira (saldo do mês)", "vagas"],
    ["comprometimento_renda_familias_divida", "Renda das famílias usada com dívidas", "%"]],
  "O que o mercado espera": [["expectativa_ipca_12m_focus", "Inflação esperada em 12 meses", "%"], ["expectativa_selic_fim_ano_focus", "Selic esperada no fim do ano", "%"]],
  "Inadimplência": [["taxa_inadimplencia_carteira_total_sistema_financeiro", "Total", "%"], ["taxa_inadimplencia_carteira_pf", "Pessoas", "%"], ["taxa_inadimplencia_carteira_pj", "Empresas", "%"],
    ["taxa_inadimplencia_pf_credito_livre", "Pessoas (crédito livre)", "%"], ["taxa_inadimplencia_pj_credito_livre", "Empresas (crédito livre)", "%"], ["taxa_inadimplencia_credito_direcionado", "Crédito direcionado", "%"]],
  "Crédito e bancos": [["saldo_total_operacoes_credito_sistema_financeiro", "Crédito total no país", "R$ mi"], ["margem_financeira_bruta_concessoes_spread_bancario", "Spread bancário", "p.p."],
    ["taxa_media_juros_operacoes_credito_livre", "Juro médio dos empréstimos", "%"], ["pdd_provisao_devedores_duvidosos_carteira_total", "Reserva para calotes (PDD)", "%"]],
};
function comUnidade(v, unidade) {
  if (unidade === "R$") return "R$ " + numero(v);
  if (unidade === "R$ mi") return "R$ " + grande(v * 1e6);
  if (unidade === "vagas") return (v >= 0 ? "+" : "") + numero(v, 0);
  if (unidade === "índice") return numero(v, 1);
  return numero(v, Math.abs(v) < .1 ? 4 : 2) + (unidade === "%" ? "%" : " " + unidade);
}
let economia = {};    // ultimas series recebidas (valem para todos os bancos)
function mostrarTodos() {
  const ultimo = serie => (economia[serie]?.items || []).slice().sort((a, b) => data(a.data) - data(b.data)).pop();
  $("#todos").innerHTML = Object.keys(economia).length
    ? Object.entries(TODOS).map(([assunto, lista]) => `<h4>${assunto}</h4>` + lista.map(([serie, nome, unidade]) => {
        const p = ultimo(serie);
        return `<div class="item"><span>${nome}<small>${p ? "dado de " + dia(data(p.data)) : "ainda sem dado"}</small></span><b>${p ? comUnidade(p.valor, unidade) : "—"}</b></div>`;
      }).join("")).join("")
    : `<p class="vazio">Consulte um banco para carregar os indicadores.</p>`;
}
function abrirLateral(abrir) {
  if (abrir) mostrarTodos();
  document.body.classList.toggle("aberto", abrir);
  $("#lateral").setAttribute("aria-hidden", String(!abrir));
}
$("#verTodos").addEventListener("click", () => abrirLateral(true));
$("#fechar").addEventListener("click", () => abrirLateral(false));
$("#fundo").addEventListener("click", () => abrirLateral(false));
document.addEventListener("keydown", e => { if (e.key === "Escape") abrirLateral(false); });

function mostrarEconomia(series) {
  if (series && Object.keys(series).length) economia = series;
  if (!series || !Object.keys(series).length) { if (!$("#indicadores").children.length) $("#indicadores").innerHTML = INDICADORES.map(i => `<div><b>—</b><span>${i[1]}</span></div>`).join(""); return; }
  $("#indicadores").innerHTML = INDICADORES.map(([serie, rotulo, formato]) => {
    const pontos = (series[serie]?.items || []).slice().sort((a, b) => data(a.data) - data(b.data)), ultimo = pontos.pop();
    return `<div><b>${ultimo ? formato(ultimo.valor) : "—"}</b><span>${rotulo}</span></div>`;
  }).join("");
}

/* ---------- inicio ---------- */
(async function iniciar() {
  mostrarEconomia(null);
  let ligado = false;
  try { ligado = (await (await fetch("/estado")).json()).ok; } catch { /* servidor fora do ar */ }
  $("#estado").textContent = ligado ? "Conectado às fontes" : "Serviço de dados desligado";
  $("#estado").classList.toggle("ligado", ligado);
  try { await carregarBancos(); } catch { $("#situacao").textContent = "Não foi possível carregar a lista de bancos."; return; }
  // abre o primeiro banco so com o que ja esta guardado, sem acionar as fontes
  const primeiro = bancos.find(b => b.naBolsa) || bancos[0];
  if (primeiro && ligado) consultar(primeiro, false);
  else if (!ligado) $("#situacao").textContent = "O serviço de dados está desligado. Ligue a API e recarregue a página.";
})();
