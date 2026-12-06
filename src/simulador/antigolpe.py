"""Filtro anti-golpe para pares de DEX.

Regras explícitas e testáveis. O filtro NÃO diz que um token é seguro:
um token pode passar em todos os filtros e mesmo assim ser um golpe.
"aprovado" significa apenas "passou nos filtros abaixo".

Reprovações (qualquer uma reprova):
- liquidez abaixo do mínimo (padrão: US$ 10.000)
- volume em 24h abaixo do mínimo (padrão: US$ 1.000)
- par muito novo (padrão: menos de 1 dia)
- variação absurda em 24h (padrão: mais de 500% para cima ou para baixo)

Alertas (não reprovam sozinhos, mas devem ser mostrados):
- liquidez, volume ou idade desconhecidos
- market cap muito baixo em relação ao FDV
- poucas transações em 24h
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .dex import ParDEX


@dataclass
class RegrasAntiGolpe:
    liquidez_minima_usd: float = 10_000.0
    volume_minimo_24h_usd: float = 1_000.0
    idade_minima_dias: float = 1.0
    variacao_maxima_24h_pct: float = 500.0
    tx_minimas_24h: int = 10


def _campo(par, nome: str):
    """Lê um campo de um ParDEX ou de um dicionário, com o mesmo nome."""
    if isinstance(par, dict):
        return par.get(nome)
    return getattr(par, nome, None)


def avaliar_risco(par, regras: RegrasAntiGolpe | None = None) -> dict:
    """Avalia um par. Retorna aprovado, motivos e nível de risco.

    Exemplo:
        avaliar_risco({"liquidez_usd": 500, "volume_24h": 0, ...})
        # {"aprovado": False, "motivos_reprovacao": ["liquidez ..."], ...}
    """
    regras = regras or RegrasAntiGolpe()
    liquidez = _campo(par, "liquidez_usd")
    volume = _campo(par, "volume_24h")
    idade = _campo(par, "idade_par_dias")
    variacao = _campo(par, "variacao_24h_pct")
    market_cap = _campo(par, "market_cap")
    fdv = _campo(par, "fdv")
    tx = _campo(par, "tx_24h")

    motivos: list[str] = []
    alertas: list[str] = []

    if liquidez is None:
        alertas.append("liquidez desconhecida — não dá para avaliar o risco")
    elif liquidez < regras.liquidez_minima_usd:
        motivos.append(
            f"liquidez baixa: US$ {liquidez:,.0f} "
            f"(mínimo US$ {regras.liquidez_minima_usd:,.0f})"
        )

    if volume is None:
        alertas.append("volume em 24h desconhecido")
    elif volume < regras.volume_minimo_24h_usd:
        motivos.append(
            f"volume baixo em 24h: US$ {volume:,.0f} "
            f"(mínimo US$ {regras.volume_minimo_24h_usd:,.0f})"
        )

    if idade is None:
        alertas.append("idade do par desconhecida — par pode ser muito novo")
    elif idade < regras.idade_minima_dias:
        motivos.append(
            f"par muito novo: {idade} dia(s) "
            f"(mínimo {regras.idade_minima_dias} dia(s))"
        )

    if variacao is not None and abs(variacao) > regras.variacao_maxima_24h_pct:
        motivos.append(f"variação absurda em 24h: {variacao:.0f}% (limite ±{regras.variacao_maxima_24h_pct:.0f}%)")

    if market_cap and fdv and fdv > 0 and market_cap / fdv < 0.1:
        alertas.append("market cap muito menor que o FDV — muita oferta ainda por entrar")

    if tx is not None and tx < regras.tx_minimas_24h:
        alertas.append(f"poucas transações em 24h: {tx} (mínimo esperado {regras.tx_minimas_24h})")

    aprovado = not motivos
    if motivos:
        nivel = "alto"
    elif alertas:
        nivel = "médio"
    else:
        nivel = "baixo"

    return {
        "aprovado": aprovado,
        "risco": nivel,
        "motivos_reprovacao": motivos,
        "alertas": alertas,
        "aviso": "Passar nos filtros NÃO significa que o token é seguro.",
    }
