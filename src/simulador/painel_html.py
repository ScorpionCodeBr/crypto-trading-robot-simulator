"""Painel HTML estático e 100% offline de saúde do simulador e das carteiras.

Regras de integridade (alinhadas a ``alerta_ciclo`` e ``alerta_carteiras``):
- Somente leitura sobre ``state/``: nunca grava estado, nunca roda ciclo,
  nunca acessa rede nem carrega fontes/scripts externos.
- Todo texto vindo de arquivos, nomes de carteira ou mensagens de erro é
  escapado com ``html.escape(..., quote=True)`` (proteção contra XSS).
- Números não finitos (``NaN`` / ``inf``) em métricas de ciclo falham alto
  com ``ValueError`` em vez de serem mascarados na tela.
- Aviso explícito de *paper trading* e ``SHA-256`` canônico do resumo JSON
  no rodapé para auditoria reproduzível.
- ``--saida`` nunca escreve sobre um registro que o painel lê: nem
  sobre o ``evolucao.csv``, o registro de carteiras ou o estado, nem
  dentro de ``sleeves/`` ou ``coorte_robo/`` (mesma guarda do relatório
  financeiro, ``_recusar_saida_sobre_entrada``).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from simulador.alerta_carteiras import (
    impressao_digital,
    linha_aposentadas,
    verificar_carteiras,
)
from simulador.alerta_ciclo import verificar as verificar_ciclo
from simulador.autoavaliacao import _recusar_saida_sobre_entrada

_STATUS_ROTULO = {
    "ok": ("Saudável", "ok"),
    "atrasado": ("Atrasado", "alerta"),
    "morto": ("Parado (crítico)", "critico"),
    "sem_dados": ("Sem dados", "critico"),
    "relogio": ("Relógio inconsistente", "alerta"),
    "ilegivel": ("Registro ilegível", "critico"),
}


def _validar_numero_finito(valor: Any, campo: str) -> Any:
    if isinstance(valor, bool):
        raise ValueError(f"campo numérico inválido (booleano) em {campo}")
    if isinstance(valor, float) and not math.isfinite(valor):
        raise ValueError(f"valor numérico não finito em {campo}: {valor!r}")
    return valor


def _resumo_canonico(
    saude: dict[str, Any],
    carteiras: dict[str, Any],
    gerado_em: datetime,
) -> dict[str, Any]:
    idade = _validar_numero_finito(saude.get("idade_horas"), "idade_horas")
    lacuna = _validar_numero_finito(
        saude.get("maior_lacuna_horas"), "maior_lacuna_horas"
    )
    problemas = list(carteiras.get("problemas") or [])
    aposentadas = list(carteiras.get("aposentadas") or [])
    return {
        "schema_version": 1,
        "modo": "paper-trading-offline",
        "gerado_em": gerado_em.astimezone(timezone.utc).isoformat(),
        "controle": {
            "status": str(saude.get("status", "desconhecido")),
            "leitura": str(saude.get("leitura", "")),
            "ciclos": saude.get("ciclos"),
            "ultimo_ciclo": saude.get("ultimo_ciclo"),
            "idade_horas": idade,
            "maior_lacuna_horas": lacuna,
            "ciclos_perdidos_estimados": saude.get("ciclos_perdidos_estimados"),
            "linhas_sem_instante_valido": saude.get(
                "linhas_sem_instante_valido", 0
            ),
        },
        "carteiras": {
            "verificadas": int(carteiras.get("verificadas", 0)),
            "nao_verificado": carteiras.get("nao_verificado"),
            "total_problemas": len(problemas),
            "impressao_digital": impressao_digital(problemas)
            if problemas
            else None,
            "problemas": [
                {
                    "carteira": str(p.get("carteira", "")),
                    "status": str(p.get("status", "")),
                    "leitura": str(p.get("leitura", "")),
                }
                for p in problemas
            ],
            "aposentadas": [
                {
                    "carteira": str(a.get("carteira", "")),
                    "aposentada_em": str(a.get("aposentada_em", "")),
                }
                for a in aposentadas
            ],
        },
    }


def _sha256_json(payload: dict[str, Any]) -> str:
    bruto = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(bruto).hexdigest()


def _esc(valor: Any) -> str:
    return html.escape("-" if valor is None else str(valor), quote=True)


def renderizar_painel_html(
    saude: dict[str, Any],
    carteiras: dict[str, Any],
    *,
    gerado_em: datetime | None = None,
) -> tuple[str, str]:
    """Renderiza o painel HTML estático e retorna ``(html_str, sha256_hex)``."""
    agora = gerado_em or datetime.now(timezone.utc)
    resumo = _resumo_canonico(saude, carteiras, agora)
    digest = _sha256_json(resumo)

    ctrl = resumo["controle"]
    cart = resumo["carteiras"]
    rotulo_ctrl, classe_ctrl = _STATUS_ROTULO.get(
        ctrl["status"], (ctrl["status"], "alerta")
    )

    if cart["nao_verificado"]:
        classe_geral = "critico" if classe_ctrl == "critico" else "alerta"
        texto_geral = "Verificação de carteiras incompleta"
    elif cart["total_problemas"] > 0:
        classe_geral = "critico" if classe_ctrl == "critico" else "alerta"
        texto_geral = (
            f"{rotulo_ctrl} · {cart['total_problemas']} problema(s) em carteiras"
        )
    else:
        classe_geral = classe_ctrl
        texto_geral = f"{rotulo_ctrl} · Carteiras sem problemas"

    if cart["problemas"]:
        linhas_prob = [
            "<tr>"
            f"<td><code>{_esc(p['carteira'])}</code></td>"
            f"<td><span class=\"tag tag-alerta\">{_esc(p['status'])}</span></td>"
            f"<td>{_esc(p['leitura'])}</td>"
            "</tr>"
            for p in cart["problemas"]
        ]
        bloco_problemas = (
            "<table><thead><tr>"
            "<th>Carteira</th><th>Status</th><th>Diagnóstico</th>"
            "</tr></thead><tbody>"
            + "".join(linhas_prob)
            + "</tbody></table>"
        )
    elif cart["nao_verificado"]:
        bloco_problemas = (
            f"<p class=\"aviso\">Não verificado: {_esc(cart['nao_verificado'])}</p>"
        )
    else:
        bloco_problemas = (
            "<p class=\"ok-msg\">Nenhum problema detectado nas "
            f"{cart['verificadas']} carteira(s) verificada(s).</p>"
        )

    aposentadas_txt = linha_aposentadas(carteiras.get("aposentadas") or [])
    bloco_aposentadas = (
        f"<p class=\"muted\"><strong>Carteiras aposentadas:</strong> {_esc(aposentadas_txt)}</p>"
        if aposentadas_txt
        else ""
    )

    idade_txt = (
        f"{ctrl['idade_horas']:.2f} h"
        if isinstance(ctrl["idade_horas"], (int, float))
        else "n/d"
    )
    lacuna_txt = (
        f"{ctrl['maior_lacuna_horas']:.2f} h"
        if isinstance(ctrl["maior_lacuna_horas"], (int, float))
        else "n/d"
    )

    documento = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Painel de Saúde Offline — Simulador Cripto</title>
<style>
  :root {{ --bg:#0f172a; --card:#1e293b; --fg:#e2e8f0; --muted:#94a3b8;
           --ok:#16a34a; --alerta:#d97706; --critico:#dc2626; --borda:#334155; }}
  body {{ margin:0; padding:24px; background:var(--bg); color:var(--fg);
          font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; line-height:1.5; }}
  .wrap {{ max-width:960px; margin:0 auto; }}
  .banner {{ padding:14px 18px; border-radius:10px; font-weight:600; margin-bottom:18px; }}
  .banner-ok {{ background:#14532d; border:1px solid var(--ok); }}
  .banner-alerta {{ background:#78350f; border:1px solid var(--alerta); }}
  .banner-critico {{ background:#7f1d1d; border:1px solid var(--critico); }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr));
           gap:12px; margin-bottom:18px; }}
  .card {{ background:var(--card); border:1px solid var(--borda); border-radius:10px; padding:14px; }}
  .card h2 {{ margin:0 0 10px 0; font-size:1.05rem; }}
  .kpi-label {{ color:var(--muted); font-size:0.82rem; text-transform:uppercase; }}
  .kpi-val {{ font-size:1.25rem; font-weight:700; margin-top:4px; }}
  table {{ width:100%; border-collapse:collapse; margin-top:8px; }}
  th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--borda); vertical-align:top; }}
  th {{ color:var(--muted); font-size:0.85rem; }}
  .tag {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:0.78rem; font-weight:600; }}
  .tag-alerta {{ background:#92400e; color:#fef3c7; }}
  .ok-msg {{ color:#86efac; }}
  .aviso {{ color:#fcd34d; }}
  .muted {{ color:var(--muted); font-size:0.88rem; }}
  footer {{ margin-top:20px; padding-top:12px; border-top:1px solid var(--borda);
            color:var(--muted); font-size:0.82rem; }}
  code {{ background:#0b1220; padding:2px 5px; border-radius:4px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>Painel de Saúde Offline — Simulador Cripto</h1>
  <div class="banner banner-{_esc(classe_geral)}">{_esc(texto_geral)}</div>

  <div class="grid">
    <div class="card"><div class="kpi-label">Ciclo de Controle</div><div class="kpi-val">{_esc(rotulo_ctrl)}</div></div>
    <div class="card"><div class="kpi-label">Ciclos Registrados</div><div class="kpi-val">{_esc(ctrl['ciclos'])}</div></div>
    <div class="card"><div class="kpi-label">Idade do Último Ciclo</div><div class="kpi-val">{_esc(idade_txt)}</div></div>
    <div class="card"><div class="kpi-label">Maior Lacuna</div><div class="kpi-val">{_esc(lacuna_txt)}</div></div>
    <div class="card"><div class="kpi-label">Carteiras Verificadas</div><div class="kpi-val">{_esc(cart['verificadas'])}</div></div>
    <div class="card"><div class="kpi-label">Problemas Detectados</div><div class="kpi-val">{_esc(cart['total_problemas'])}</div></div>
  </div>

  <div class="card" style="margin-bottom:18px;">
    <h2>Leitura do Controle</h2>
    <p>{_esc(ctrl['leitura'])}</p>
    <p class="muted">Último ciclo: <code>{_esc(ctrl['ultimo_ciclo'])}</code> ·
       Ciclos perdidos estimados: <code>{_esc(ctrl['ciclos_perdidos_estimados'])}</code> ·
       Linhas sem instante válido: <code>{_esc(ctrl['linhas_sem_instante_valido'])}</code></p>
  </div>

  <div class="card">
    <h2>Saúde das Carteiras (Sleeves e Coorte)</h2>
    {bloco_problemas}
    {bloco_aposentadas}
  </div>

  <footer>
    <p><strong>Aviso honesto:</strong> Apenas <em>paper trading</em>. Painel estático gerado localmente em modo somente leitura, sem rede e sem ranking comparativo entre janelas distintas.</p>
    <p>Gerado em: <code>{_esc(resumo['gerado_em'])}</code> · SHA-256 do resumo canônico: <code>{_esc(digest)}</code></p>
  </footer>
</div>
</body>
</html>
"""
    return documento, digest


def gerar_painel_de_estado(
    caminho_evolucao: Path,
    *,
    agora: datetime | None = None,
) -> tuple[str, str, dict[str, Any], dict[str, Any]]:
    """Lê ``evolucao.csv`` e o diretório irmão de estado e gera o HTML offline."""
    instante = agora or datetime.now(timezone.utc)
    saude = verificar_ciclo(caminho_evolucao, instante)
    carteiras = verificar_carteiras(
        Path(caminho_evolucao).parent, saude.get("instantes", []), instante
    )
    documento, digest = renderizar_painel_html(
        saude, carteiras, gerado_em=instante
    )
    return documento, digest, saude, carteiras


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Gera um painel HTML estático e offline de saúde do simulador "
            "(somente leitura sobre state/)."
        )
    )
    parser.add_argument(
        "--evolucao",
        type=Path,
        default=Path("state/evolucao.csv"),
        help="Caminho do evolucao.csv do controle (padrão: state/evolucao.csv).",
    )
    parser.add_argument(
        "--saida",
        type=Path,
        default=None,
        help="Arquivo HTML de destino (padrão: imprime na saída padrão).",
    )
    parser.add_argument(
        "--agora",
        default=None,
        help="Instante ISO-8601 UTC para ensaio determinístico (padrão: agora).",
    )
    args = parser.parse_args(argv)

    try:
        if args.saida is not None:
            # Before reading anything: --saida over the evolution, or
            # anywhere inside the state directory this panel reads
            # (wallet registry, sleeves, cohort tapes), used to
            # replace a live record with HTML at exit 0 -- the same
            # defect the financial report's guard closed on
            # 2026-12-18, proven on this panel on 2026-12-24 with
            # --saida pointed at its own evolucao.csv. The panel is a
            # new report file, never a record of the sample.
            _recusar_saida_sobre_entrada(
                args.saida, (("evolution", args.evolucao),), "health panel"
            )
            estado_dir = Path(args.evolucao).parent
            saida_res = Path(args.saida).resolve()
            registros = [estado_dir / "registro_carteiras.json",
                         estado_dir / "estado.json"]
            pastas_registro = [estado_dir / "sleeves",
                               estado_dir / "coorte_robo"]
            sobre_registro = any(
                saida_res == r.resolve() for r in registros
            ) or any(
                p.resolve() in saida_res.parents for p in pastas_registro
            )
            if sobre_registro:
                raise ValueError(
                    "the health panel refuses to write over a record it "
                    f"reads under {estado_dir.resolve()} (wallet registry, "
                    "wallet state, sleeves or cohort tapes); --saida is a "
                    "new report file, never a record of the sample. "
                    "Nothing was changed"
                )
        instante = (
            datetime.fromisoformat(args.agora)
            if args.agora is not None
            else datetime.now(timezone.utc)
        )
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=timezone.utc)
        documento, digest, _, _ = gerar_painel_de_estado(
            args.evolucao, agora=instante
        )
    except (OSError, ValueError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2

    if args.saida is not None:
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(documento, encoding="utf-8")
        print(f"painel gerado em {args.saida} (sha256={digest})")
    else:
        sys.stdout.write(documento)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
