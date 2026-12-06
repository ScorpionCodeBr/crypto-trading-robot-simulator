"""CLI do simulador — paper trading, sem dinheiro real.

Uso antigo (continua funcionando):
    python3 -m simulador.main --demo
    python3 -m simulador.main --coins bitcoin,ethereum,solana --days 90

Subcomandos:
    python3 -m simulador.main score --demo
    python3 -m simulador.main backtest --demo --walk-forward
    python3 -m simulador.main dex --busca SOL
    python3 -m simulador.main dex --token <endereco>
    python3 -m simulador.main relatorio --demo
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Permite rodar como `python3 -m simulador.main` a partir de src/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from simulador.agente import (
    carregar_estado, registrar_evolucao, registrar_historico, rodar_ciclo, salvar_estado,
)
from simulador.autoavaliacao import gerar_autoavaliacao
from simulador.antigolpe import avaliar_risco
from simulador.backtest import rodar_backtest, rodar_walk_forward
from simulador.config import Config
from simulador.portfolio import Carteira
from simulador.relatorio_financeiro import gerar_relatorio_financeiro, resumir_financeiro
from simulador.relatorio_financeiro import _ler_csv as _ler_csv_fin
from simulador.data import buscar_precos_binance, buscar_precos_coingecko, gerar_dados_sinteticos
from simulador.dex import buscar_pares_por_busca, buscar_pares_por_token
from simulador.relatorio import gerar_relatorio
from simulador.scoring import pontuar

MOEDAS_PADRAO = "bitcoin,ethereum,solana,cardano,chainlink,binancecoin"


def _carregar_series(coins: str, days: int, demo: bool):
    moedas = [c.strip() for c in coins.split(",") if c.strip()]
    if demo:
        print("Modo DEMO — dados sintéticos, sem internet, sem dinheiro real.\n")
        return gerar_dados_sinteticos(moedas, dias=days), moedas
    print("Buscando preços na Binance (API pública, sem login, sem chave)...\n")
    series = buscar_precos_binance(moedas, dias=days)
    if len(series) < len(moedas):
        # Binance falhou para alguma moeda: CoinGecko como reserva.
        faltando = [m for m in moedas if m not in {s.moeda for s in series}]
        print(f"Binance não devolveu {faltando}; tentando CoinGecko como reserva...\n")
        series += buscar_precos_coingecko(faltando, dias=days)
    return series, moedas


def _mostrar_scores(series) -> list[dict]:
    scores = [pontuar(s) for s in series]
    print("=== Scores (último dia) ===")
    for s in scores:
        print(s)
    return scores


def _mostrar_backtest(resultado: dict) -> None:
    print("\n=== Backtest (dinheiro fictício) ===")
    print(f"Capital inicial: US$ {resultado['capital_inicial']:,.2f}")
    print(f"Valor final:     US$ {resultado['valor_final']:,.2f}")
    print(f"Retorno:         {resultado['retorno_pct']}%")
    print(f"Drawdown máximo: {resultado['drawdown_max_pct']}%")
    print(f"Sharpe:          {resultado.get('sharpe')}")
    print(f"Sortino:         {resultado.get('sortino')}")
    win = resultado.get('win_rate_pct')
    print(f"Win rate:        {f'{win}%' if win is not None else '— (nenhum trade fechado)'}")
    cagr = resultado.get('cagr_pct')
    print(f"CAGR:            {f'{cagr}%' if cagr is not None else '— (período menor que 1 ano)'}")
    print(f"Trades:          {resultado['num_trades']}")
    print(f"Posições finais: {resultado['posicoes_finais']}")


def _cmd_score(args) -> None:
    series, _ = _carregar_series(args.coins, args.days, args.demo)
    _mostrar_scores(series)


def _cmd_backtest(args) -> None:
    series, _ = _carregar_series(args.coins, args.days, args.demo)
    resultado = rodar_backtest(series, Config())
    _mostrar_backtest(resultado)
    if args.walk_forward:
        wf = rodar_walk_forward(series, Config())
        print("\n=== Walk-forward (70% treino / 30% teste) ===")
        print(f"Treino: {wf['treino']['retorno_pct']}% | Teste: {wf['teste']['retorno_pct']}%")
        print(f"Aviso de overfitting: {'SIM' if wf['aviso_overfitting'] else 'não detectado'}")


def _cmd_dex(args) -> None:
    if args.token:
        pares = buscar_pares_por_token(args.token, limite=args.limite)
    elif args.busca:
        pares = buscar_pares_por_busca(args.busca, limite=args.limite)
    else:
        print("Use --busca <texto> ou --token <endereco>.")
        return
    if not pares:
        print("Nenhum par encontrado (ou rede indisponível).")
        return
    for par in pares:
        risco = avaliar_risco(par.como_dicionario())
        print(f"\n{par.par} — {par.chain} / {par.dex}")
        print(f"  Preço: US$ {par.preco_usd} | Liquidez: US$ {par.liquidez_usd:,.0f} "
              f"| Volume 24h: US$ {par.volume_24h:,.0f}")
        print(f"  Market cap: US$ {par.market_cap:,.0f} | Idade do par: {par.idade_par_dias} dias")
        print(f"  Anti-golpe: aprovado={risco['aprovado']} | risco={risco['risco']}")
        for motivo in risco["motivos_reprovacao"]:
            print(f"    - REPROVADO: {motivo}")
        for alerta in risco["alertas"]:
            print(f"    - Alerta: {alerta}")
        print(f"    {risco['aviso']}")


def _cmd_relatorio_financeiro(args) -> None:
    from pathlib import Path as _Path
    caminho = gerar_relatorio_financeiro(args.historico, args.evolucao, args.saida)
    r = resumir_financeiro(_ler_csv_fin(_Path(args.historico)),
                           _ler_csv_fin(_Path(args.evolucao)))
    print(f"Relatório financeiro gerado: {caminho}")
    print(f"Ciclos: {r['ciclos']} | Compras: {r['compras']} | Vendas: {r['vendas']} | "
          f"Parado: {r['parado']}")
    print(f"Capital inicial: US$ {r['capital_inicial']:,.2f} | "
          f"Valor final: US$ {r['valor_final_usd']:,.2f} | "
          f"Ganho/perda: US$ {r['ganho_perda_usd']:,.2f} ({r['retorno_pct']}%) | "
          f"Taxas totais: US$ {r['taxas_totais_usd']:,.2f}")


def _rodar_uma_tese(series, config, estado_path, historico_path, evolucao_path,
                    variante: str, funding_rates: dict, agora: str) -> dict:
    """Roda um ciclo de UMA tese (controle ou sleeve) e persiste seu estado.

    Cada tese tem sua própria carteira virtual e seus próprios arquivos
    de estado/histórico/evolução — as teses nunca se misturam.
    """
    estado = carregar_estado(estado_path)
    carteira = Carteira(config)
    if estado.get("caixa_usd") is not None:
        carteira.caixa_usd = estado["caixa_usd"]
        carteira.posicoes = estado.get("posicoes", {})
        carteira.funding_acumulado_usd = estado.get("funding_acumulado_usd", 0.0)
    shorts_abertos = [m for m, p in carteira.posicoes.items()
                      if p.get("qtd", 0) < 0]
    decisoes = rodar_ciclo(series, carteira, config, funding_rates=funding_rates,
                           variante=variante, agora=agora)
    if shorts_abertos and not funding_rates:
        for _m in shorts_abertos:
            decisoes.append({"quando": agora, "moeda": _m, "acao": "funding",
                             "preco": 0.0, "score": 0.0,
                             "motivo": "funding não apurado neste ciclo (API de futuros da Binance indisponível); nada cobrado",
                             "taxas_usd": 0.0, "valor_usd": 0.0})
    for d in decisoes:
        print(f"[{variante}] {d['quando']} | {d['moeda']} | {d['acao']} | score {d['score']} | "
              f"preço US$ {d['preco']} | taxas US$ {d['taxas_usd']} | {d['motivo']}")
        registrar_historico(historico_path, d)
    # Trades acumulados (não só do ciclo): conta as decisões de
    # compra/venda/short de todo o histórico, para o estado e a
    # evolução mostrarem o total real, não só o do ciclo atual.
    trades_total = len(carteira.trades)
    if historico_path.exists():
        import csv as _csv2
        with historico_path.open(encoding="utf-8") as _f:
            trades_total = sum(
                1 for _linha in _csv2.DictReader(_f)
                if _linha.get("acao") in ("compra", "venda", "short"))
    salvar_estado(estado_path, carteira, estado.get("ciclos", 0) + 1,
                  trades_total=trades_total)
    precos = {s.moeda: s.precos[-1] for s in series if s.precos}
    # Histórico econômico: taxas acumuladas = soma das taxas de todas as
    # decisões registradas no histórico até agora.
    import csv as _csv
    taxas_acumuladas = 0.0
    if historico_path.exists():
        with historico_path.open(encoding="utf-8") as _f:
            for _linha in _csv.DictReader(_f):
                try:
                    taxas_acumuladas += float(_linha.get("taxas_usd") or 0)
                except ValueError:
                    pass
    evolucao = registrar_evolucao(
        evolucao_path, agora,
        carteira, precos, config.capital_inicial, taxas_acumuladas,
        trades_total=trades_total)
    print(f"[{variante}] Caixa em stablecoin ({config.stablecoin.upper()}) fictício: US$ {carteira.caixa_usd:,.2f} | "
          f"Valor total fictício: US$ {carteira.valor_total(precos):,.2f} | "
          f"Retorno: {evolucao['retorno_pct']}% | Taxas acumuladas: US$ {evolucao['taxas_acumuladas_usd']:.2f} | "
          f"Funding acumulado: US$ {carteira.funding_acumulado_usd:+.4f} | "
          f"Posições: {list(carteira.posicoes)}")
    return evolucao


def _cmd_ciclo(args) -> None:
    """Um ciclo do agente 24/7: decide, opera (fictício) e guarda o estado.

    Roda a tese controle (a atual, que já roda) e, no mesmo ciclo e nos
    mesmos preços, os sleeves definidos em SLEEVES — cada um com sua
    carteira virtual de US$ 10.000 e seus arquivos em state/sleeves/<nome>/.
    """
    from datetime import datetime, timezone as _tz
    from pathlib import Path as _Path
    from simulador.agente import SLEEVES
    series, _ = _carregar_series(args.coins, args.days, args.demo)
    if not series:
        # CoinGecko limitou todas as moedas: não é erro do agente,
        # é só esperar o próximo ciclo. Sai sem falhar o workflow.
        print("Sem preços neste ciclo (limite da CoinGecko). Nada foi operado; tentando de novo no próximo ciclo.")
        return
    config = Config()
    agora = datetime.now(_tz.utc).isoformat()
    # Funding dos shorts abertos: taxa real da Binance (quando a região
    # do servidor alcança a API de futuros). Short pode ficar aberto por
    # tempo indeterminado — e o funding também é cobrado para sempre.
    # Se a Binance não responder, nada é cobrado e o ciclo registra
    # "funding não apurado" no histórico, em vez de inventar uma taxa.
    # A busca é feita uma vez e compartilhada entre controle e sleeves.
    from simulador.data import buscar_funding_rates as _buscar_funding
    funding_rates = _buscar_funding(list(config.short_moedas))
    # Tese controle: os arquivos de sempre (state/estado.json etc.).
    _rodar_uma_tese(series, config, _Path(args.estado), _Path(args.historico),
                    _Path("state/evolucao.csv"), "controle", funding_rates, agora)
    # Sleeves: teses paralelas, cada uma nos seus arquivos.
    for nome in SLEEVES:
        base = _Path("state/sleeves") / nome
        _rodar_uma_tese(series, config, base / "estado.json", base / "historico.csv",
                        base / "evolucao.csv", nome, funding_rates, agora)
    # Autoavaliação: o agente escreve um relatório para si mesmo,
    # com acertos e erros da tese até aqui. Vai para state/, que o
    # workflow commita de volta no repositório.
    auto = gerar_autoavaliacao(_Path(args.historico), _Path("state/evolucao.csv"))
    print(f"Autoavaliação atualizada: {auto}")


def _cmd_autoavaliacao(args) -> None:
    caminho = gerar_autoavaliacao(args.historico, args.evolucao, args.saida)
    print(f"Autoavaliação gerada: {caminho}")


def _cmd_relatorio(args) -> None:
    series, _ = _carregar_series(args.coins, args.days, args.demo)
    scores = [pontuar(s) for s in series]
    resultado = rodar_backtest(series, Config())
    wf = rodar_walk_forward(series, Config()) if args.walk_forward else None
    caminho = gerar_relatorio(scores, resultado, wf, caminho=args.saida)
    print(f"Relatório gerado: {caminho}")
    _mostrar_backtest(resultado)


def _legado(args) -> None:
    """Comportamento da v0.1: scores + backtest, sem subcomando."""
    series, _ = _carregar_series(args.coins, args.days, args.demo)
    _mostrar_scores(series)
    _mostrar_backtest(rodar_backtest(series, Config()))
    print("\n⚠️ Simulação. Não é previsão nem recomendação de investimento.")


def main() -> None:
    subcomandos = {"score", "backtest", "dex", "relatorio", "ciclo", "relatorio-financeiro", "autoavaliacao"}
    # Compatibilidade: sem subcomando, usa a CLI antiga.
    if len(sys.argv) < 2 or sys.argv[1] not in subcomandos:
        parser = argparse.ArgumentParser(description="Simulador trader — paper trading")
        parser.add_argument("--coins", default=MOEDAS_PADRAO)
        parser.add_argument("--days", type=int, default=90)
        parser.add_argument("--demo", action="store_true", help="usa dados sintéticos")
        _legado(parser.parse_args())
        return

    parser = argparse.ArgumentParser(description="Simulador trader — paper trading")
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("score", help="mostra o score das moedas")
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=int, default=90)
    p.add_argument("--demo", action="store_true")
    p.set_defaults(func=_cmd_score)

    p = sub.add_parser("backtest", help="roda o backtest")
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=int, default=90)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--walk-forward", action="store_true", help="divide em treino/teste")
    p.set_defaults(func=_cmd_backtest)

    p = sub.add_parser("dex", help="busca pares em DEX via DexScreener")
    p.add_argument("--busca", default="")
    p.add_argument("--token", default="")
    p.add_argument("--limite", type=int, default=5)
    p.set_defaults(func=_cmd_dex)

    p = sub.add_parser("relatorio", help="gera results/relatorio.html")
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=int, default=90)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--walk-forward", action="store_true")
    p.add_argument("--saida", default="results/relatorio.html")
    p.set_defaults(func=_cmd_relatorio)

    p = sub.add_parser("ciclo", help="um ciclo do agente 24/7 (paper trading)")
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=int, default=40)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--estado", default="state/estado.json")
    p.add_argument("--historico", default="state/historico.csv")
    p.set_defaults(func=_cmd_ciclo)

    p = sub.add_parser("autoavaliacao", help="relatório do agente para si mesmo (tese, acertos e erros)")
    p.add_argument("--historico", default="state/historico.csv")
    p.add_argument("--evolucao", default="state/evolucao.csv")
    p.add_argument("--saida", default="state/autoavaliacao.md")
    p.set_defaults(func=_cmd_autoavaliacao)

    p = sub.add_parser("relatorio-financeiro", help="relatório financeiro do histórico")
    p.add_argument("--historico", default="state/historico.csv")
    p.add_argument("--evolucao", default="state/evolucao.csv")
    p.add_argument("--saida", default="results/relatorio_financeiro.html")
    p.set_defaults(func=_cmd_relatorio_financeiro)

    args = parser.parse_args()
    args.func(args)
    print("\n⚠️ Simulação. Não é previsão nem recomendação de investimento.")


if __name__ == "__main__":
    main()
