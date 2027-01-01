"""Safe formula evaluator (no eval): numbers, field names, + - * / and parentheses."""
import math
import re

_TOKEN = re.compile(r"\s*(\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*|[-+*/()])")


def evaluate(expr: str, vars: dict) -> float:
    toks, pos = [], 0
    while pos < len(expr):
        m = _TOKEN.match(expr, pos)
        if not m:
            break
        toks.append(m.group(1))
        pos = m.end()
    i = 0

    def peek():
        return toks[i] if i < len(toks) else None

    def nxt():
        nonlocal i
        t = toks[i] if i < len(toks) else None
        i += 1
        return t

    def factor():
        t = nxt()
        if t == "(":
            v = total()
            nxt()
            return v
        if t is None:
            return 0.0
        if t[0].isdigit():
            return float(t)
        try:
            return float(vars.get(t) or 0)
        except (TypeError, ValueError):
            return 0.0

    def term():
        v = factor()
        while peek() in ("*", "/"):
            op = nxt()
            r = factor()
            v = v * r if op == "*" else (0.0 if r == 0 else v / r)
        return v

    def total():
        v = term()
        while peek() in ("+", "-"):
            op = nxt()
            r = term()
            v = v + r if op == "+" else v - r
        return v

    return total()


def round_for(ftype: str, v) -> float | int:
    if v is None or not math.isfinite(v):
        return 0
    if ftype == "int":
        return int(round(v))
    if ftype == "float":
        return round(v, 4)
    return round(v, 2)
