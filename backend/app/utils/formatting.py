"""Formatting helpers, INR representation, and CSV formula-injection defense."""
from __future__ import annotations

import re
from typing import Any


def format_inr(value: float | int | None, decimals: int = 0) -> str:
    """Format a numeric value using Indian numbering system (Lakhs/Crores) with ₹ symbol."""
    if value is None:
        return "₹0"
    v = float(value)
    neg = v < 0
    v = abs(v)
    if decimals > 0:
        formatted = f"{v:.{decimals}f}"
        int_part, frac_part = formatted.split(".")
    else:
        int_part, frac_part = f"{round(v):d}", ""

    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        int_fmt = ",".join(reversed(groups)) + "," + last3
    else:
        int_fmt = int_part

    out = f"₹{int_fmt}" + (f".{frac_part}" if frac_part else "")
    return f"-{out}" if neg else out


def format_inr_compact(value: float | int | None) -> str:
    """Compact Indian currency format: ₹12.4 Cr, ₹4.25 L, ₹18.5K."""
    if value is None:
        return "₹0"
    v = float(value)
    neg = v < 0
    v = abs(v)
    if v >= 1e7:
        s = f"₹{v / 1e7:.2f} Cr"
    elif v >= 1e5:
        s = f"₹{v / 1e5:.2f} L"
    elif v >= 1e3:
        s = f"₹{v / 1e3:.1f}K"
    else:
        s = f"₹{v:,.0f}"
    return f"-{s}" if neg else s


def sanitize_csv_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula injection (CWE-1236) in exported cells."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def safe_filename(name: str, default: str = "retailiq_export") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", (name or "").strip()).strip("._")
    return cleaned[:90] or default
