"""
verificar_contraste.py — Comprueba el contraste WCAG 2.x de la paleta oficial y
de los tokens derivados de assets/css/theme.css, en modo claro y oscuro.

    python verificar_contraste.py

1. Verifica que los 10 valores base de theme.css sean EXACTAMENTE los de la paleta.
2. Calcula los derivados (color-mix en sRGB, igual que el navegador) y evalúa
   cada combinación que usa el sitio contra su umbral:
       4.5:1  texto normal  ·  3:1  componentes de interfaz / foco

Si cambias porcentajes de color-mix() en theme.css, actualiza RECETAS aquí.
"""
import re
import sys
from pathlib import Path

CSS = Path(__file__).parent / "assets" / "css" / "theme.css"

PALETA = {
    "light": {"text": "#1C1F1D", "background": "#EFECE1", "primary": "#DFDDD3", "secondary": "#2D6A4F", "accent": "#D97706"},
    "dark":  {"text": "#EFECE1", "background": "#111613", "primary": "#1B221E", "secondary": "#3B8262", "accent": "#F59E0B"},
}


def rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def mezcla(a, b, pct_a):
    """color-mix(in srgb, a pct_a%, b)"""
    return [x * pct_a / 100 + y * (100 - pct_a) / 100 for x, y in zip(a, b)]


def luminancia(c):
    f = lambda v: (v / 255) / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def ratio(a, b):
    la, lb = sorted([luminancia(a), luminancia(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def tokens(modo):
    P = {k: rgb(v) for k, v in PALETA[modo].items()}
    T = dict(P)
    if modo == "light":
        T["secondary-text"] = P["secondary"]
        T["accent-text"] = mezcla(P["accent"], P["text"], 60)
        T["on-accent"] = P["text"]
    else:
        T["secondary-text"] = mezcla(P["secondary"], P["text"], 84)
        T["accent-text"] = P["accent"]
        T["on-accent"] = P["background"]
    T["text-muted"] = mezcla(P["text"], P["background"], 70)
    T["border"] = mezcla(P["text"], P["background"], 22)
    T["border-strong"] = mezcla(P["text"], P["background"], 55)
    T["accent-hover"] = mezcla(P["accent"], P["background"], 85)
    T["focus-ring"] = T["accent-text"]
    return T


# (texto/elemento, fondo, umbral, descripción)
PARES = [
    ("text", "background", 4.5, "Texto principal"),
    ("text", "primary", 4.5, "Texto sobre tarjetas"),
    ("text-muted", "background", 4.5, "Texto secundario"),
    ("text-muted", "primary", 4.5, "Texto secundario sobre tarjetas"),
    ("secondary-text", "background", 4.5, "Enlaces / títulos de marca"),
    ("secondary-text", "primary", 4.5, "Enlaces sobre tarjetas / footer"),
    ("accent-text", "background", 4.5, "Eyebrow, notas ★, números"),
    ("accent-text", "primary", 4.5, "Eyebrow / notas sobre tarjetas"),
    ("on-accent", "accent", 4.5, "Texto del botón primario"),
    ("on-accent", "accent-hover", 4.5, "Botón primario (hover)"),
    ("background", "secondary-text", 4.5, "Selector activo (idioma / tema)"),
    ("border-strong", "background", 3.0, "Borde de controles"),
    ("border-strong", "primary", 3.0, "Borde de controles sobre tarjetas"),
    ("focus-ring", "background", 3.0, "Anillo de foco"),
    ("focus-ring", "primary", 3.0, "Anillo de foco sobre tarjetas"),
    ("secondary", "background", 3.0, "Líneas / bordes hover en --secondary"),
    ("secondary", "primary", 3.0, "Líneas / bordes hover sobre tarjetas"),
]


def verificar_valores_base():
    css = CSS.read_text(encoding="utf-8")
    ok = True
    for modo, valores in PALETA.items():
        for nombre, hexa in valores.items():
            if not re.search(rf"--{nombre}:\s*{re.escape(hexa)};", css, re.I):
                print(f"  ✗ falta --{nombre}: {hexa} ({modo}) en theme.css")
                ok = False
    # cada valor debe aparecer, y los de oscuro dos veces (media query + data-theme)
    return ok


def main():
    print("Paleta base en theme.css:", "✓ los 10 valores coinciden" if verificar_valores_base() else "✗ HAY DIFERENCIAS")
    fallos = 0
    for modo in ("light", "dark"):
        T = tokens(modo)
        print(f"\n=== Modo {'claro' if modo == 'light' else 'oscuro'} ===")
        for fg, bg, umbral, desc in PARES:
            r = ratio(T[fg], T[bg])
            ok = r >= umbral
            fallos += not ok
            print(f"  {'✓' if ok else '✗'} {r:5.2f}:1 (mín {umbral})  {desc}  [{fg} sobre {bg}]")
    print("\nResultado:", "todo cumple WCAG AA" if not fallos else f"{fallos} combinación(es) por debajo del umbral")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
