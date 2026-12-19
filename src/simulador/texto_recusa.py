"""Refusal wording with a ceiling, shared by every border.

One leaf module, standard library only, so the wallet question
(``agente.problema_carteira``), the cohort tape, the cohort report,
the crash journal, the atomic state and even the silence checker --
which imports no strategy code and must survive exactly the broken
strategy it exists to report -- can all owe a hostile value the same
bounded, inert words without a second pattern drifting from the
first.  The helpers grew in ``coorte_livro`` (0.7.14/0.7.15) and
``alerta_ciclo``; they moved here 2026-12-18 when the shared wallet
question itself was fixed, because ``agente`` cannot import the
cohort book and a copy would have been the drift this project keeps
refusing.

The contract, everywhere: anything that already fits comes back
byte-identical, boundary included; past the ceiling only the wording
changes, the cut named and never silent; what is accepted or refused
never moves -- no cap is invented on the record itself, and a giant
value that is valid stays valid.  The cut happens before the scan or
the repr whenever the type allows it, so refusing a million
characters does not first build them again in memory.  Paper trading
only.
"""
from __future__ import annotations

# The ceiling the cohort report already put on a wallet's error
# (relatorio_coorte cuts at 200 characters); every refusal reason in
# this family fits it whole, on every path, instead of being cut
# mid-name there and running unbounded on another border.
TETO_MOTIVO_RECUSA = 200


def texto_inerte(texto: str) -> str:
    """Text as an inert log/issue line, never markup or terminal paint.

    One character to one: control characters (ESC, DEL, a lone
    surrogate, the unicode separators), backticks, angle brackets
    and mentions become ``?``, everything printable -- the ASCII
    space included -- stays itself.  This is the map
    ``alerta_carteiras.nome_seguro`` always used, without its
    80-character name ceiling; the caller cuts before this scan, so
    a giant name never makes anyone scan what will not be shown.
    """
    return "".join(c if c.isprintable() and c not in "`<>@" else "?"
                   for c in texto)


def texto_no_teto(texto: str, teto: int, *, cauda: bool = False) -> str:
    """``texto`` within ``teto``, the cut named with its size.

    Anything that fits comes back byte-identical.  ``cauda`` keeps
    the end -- a path's file -- instead of its start.
    """
    if len(texto) <= teto:
        return texto
    marca = f"...[{len(texto)} chars]"
    sobra = max(teto - len(marca), 0)
    return marca + texto[len(texto) - sobra:] if cauda \
        else texto[:sobra] + marca


class _PassouDoTeto(Exception):
    """The rendering already passed the ceiling; stop building it."""


# A rendering that fits a 200-character ceiling is never this deep
# (each level spends at least its bracket), so the cap only ever
# meets a self-reference or a nesting no JSON parser here would have
# accepted -- and meets it with a named cut, not a RecursionError
# out of the refusal itself.
_PROFUNDIDADE_MAXIMA = 500


class _Render:
    """``repr`` built piece by piece, abandoned past the ceiling.

    Exact for every type a JSON border can carry (text, numbers,
    booleans, None, lists, objects) and for the tuples and sets a
    direct caller can: a rendering that finishes is ``repr(valor)``
    byte for byte, which the tests hold against the interpreter.
    What it never does is finish a giant one -- the base repr'd a
    million-character cash inside a list whole (about 2 ms and a
    million characters of intermediate) only to cut it to 200.
    """

    def __init__(self, teto: int):
        self.teto = teto
        self.partes: list[str] = []
        self.total = 0

    def junta(self, texto: str) -> None:
        self.partes.append(texto)
        self.total += len(texto)
        if self.total > self.teto:
            raise _PassouDoTeto

    def valor(self, valor, profundidade: int = 0) -> None:
        if profundidade > _PROFUNDIDADE_MAXIMA:
            raise _PassouDoTeto
        if isinstance(valor, (str, bytes, bytearray)):
            if len(valor) > self.teto:
                # Cut before the repr: the kept prefix is all a cut
                # to the ceiling could ever show.  A repr is already
                # control-safe (ESC, DEL and a lone surrogate come
                # out escaped), so no inert map touches it.
                self.partes.append(repr(valor[:self.teto]))
                raise _PassouDoTeto
            self.junta(repr(valor))
        elif valor is None or isinstance(valor, (bool, float)):
            self.junta(repr(valor))
        elif isinstance(valor, int):
            try:
                # Bounded by the interpreter's own conversion limit
                # (4,300 digits), never by the hostile file.
                texto = repr(valor)
            except ValueError:
                # An integer past that limit has no repr at all: the
                # parsers refuse it earlier, but a refusal must never
                # crash on the value it exists to refuse.
                texto = "<int too large to render>"
            self.junta(texto)
        elif isinstance(valor, (list, tuple)):
            abre, fecha = ("[", "]") if isinstance(valor, list) \
                else ("(", ")")
            self.junta(abre)
            for indice, item in enumerate(valor):
                if indice:
                    self.junta(", ")
                self.valor(item, profundidade + 1)
            if isinstance(valor, tuple) and len(valor) == 1:
                self.junta(",")
            self.junta(fecha)
        elif isinstance(valor, dict):
            self.junta("{")
            for indice, (chave, item) in enumerate(valor.items()):
                if indice:
                    self.junta(", ")
                self.valor(chave, profundidade + 1)
                self.junta(": ")
                self.valor(item, profundidade + 1)
            self.junta("}")
        elif isinstance(valor, (set, frozenset)):
            if not valor:
                self.junta("set()" if isinstance(valor, set)
                           else "frozenset()")
                return
            self.junta("{")
            for indice, item in enumerate(valor):
                if indice:
                    self.junta(", ")
                self.valor(item, profundidade + 1)
            self.junta("}")
        else:
            # No JSON border carries another type; a direct caller's
            # object keeps its own repr, the one rendering this
            # module cannot cut before building (named residue).
            try:
                texto = repr(valor)
            except ValueError:
                texto = f"<{type(valor).__name__} too large to render>"
            self.junta(texto)


def repr_no_teto(valor, teto: int) -> str:
    """``repr(valor)`` within ``teto``, the cut named.

    Anything that fits comes back byte-identical.  A long string is
    cut before its repr and the mark says its exact size, as the
    0.7.15 helper did; a container is abandoned the moment its
    rendering passes the ceiling, so its mark names what is known
    without building the rest -- the type, how many items, and that
    the whole ran over the ceiling -- never an exact size nobody
    measured.
    """
    teto = max(int(teto), 0)
    if isinstance(valor, (str, bytes, bytearray)) and len(valor) > teto:
        texto = repr(valor[:teto])
        marca = f"...[{len(valor)} chars]"
        return texto[:max(teto - len(marca), 0)] + marca
    render = _Render(teto)
    try:
        render.valor(valor)
    except _PassouDoTeto:
        texto = "".join(render.partes)
        if isinstance(valor, (list, tuple, dict, set, frozenset)):
            marca = (f"...[{type(valor).__name__} of {len(valor)} "
                     f"item(s), over {teto} chars]")
        else:
            # A scalar's rendering is one piece, already whole (a
            # 4,000-digit integer, a short string of escapes), so
            # its exact size is known and said.
            marca = f"...[{len(texto)} chars]"
        return texto[:max(teto - len(marca), 0)] + marca
    texto = "".join(render.partes)
    if len(texto) <= teto:
        return texto
    # Unreachable through _Render (it stops past the ceiling), kept
    # so the ceiling is this function's promise, not its helper's.
    marca = f"...[{len(texto)} chars]"
    return texto[:max(teto - len(marca), 0)] + marca


def recusa_do_valor(antes: str, valor,
                    teto: int = TETO_MOTIVO_RECUSA) -> str:
    """``antes + repr(valor) + ")"``, the whole reason in the ceiling.

    One budget, not a cut after the fact: a reason that already fit
    the ceiling is byte-identical, boundary included, because its
    repr already fit the budget the fixed words leave.
    """
    return antes + repr_no_teto(valor, teto - len(antes) - 1) + ")"


def nome_inerte_no_teto(valor, teto: int) -> str:
    """A raw name inside a reason: bounded first, then inert.

    A coin name is interpolated raw, not repr'd, so an ESC inside it
    used to survive into the cohort reason and paint the terminal
    reading it (measured 2026-12-18).  The cut comes before the
    inert scan and the map is one character to one, so a name that
    already fit and was already inert is byte-identical, and one
    carrying a control character changes only into inert text.  A
    key that is not text (a direct caller only; JSON keys are text)
    renders as its bounded repr, which is what ``str`` of it was.
    """
    if isinstance(valor, str):
        return texto_inerte(texto_no_teto(valor, teto))
    return texto_inerte(repr_no_teto(valor, teto))
