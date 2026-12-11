"""
actualizar_imagenes_json.py — Normaliza las rutas de imagen de cada episodio
dentro de Data/episodios.json, SIN tocar nada más (sinopsis, títulos, etc.
quedan exactamente como están).

Qué hace:
    1. Rellena el campo "imagen" de los episodios que lo tienen VACÍO con la
       convención por defecto, relativa a la raíz del sitio y SIN barra inicial:
         assets/img/anime/s{temporada}_title_ep/Episode_{N}_Title.jpg
       donde N es el número de episodio dentro de la temporada.
       Las rutas que TÚ ya hayas escrito (o las URLs https) no se tocan; solo
       se les quita la barra inicial, porque "/assets/..." se rompe en GitHub
       Pages cuando se publica como https://usuario.github.io/repositorio/.
       Con --forzar se reescriben todas con la convención.
    1b. Hace lo mismo con "portada" de los volúmenes en Data/story_arcs.json
       (solo quita la barra inicial).
    2. Elimina "cantidad_posters" si quedó de versiones anteriores: ahora
       generar_sitio.py lee las portadas directamente de la carpeta
       assets/img/anime/s{N}_img_covers/, así que no hay que mantener ese
       número a mano.

Es seguro correrlo varias veces: el resultado siempre es el mismo.

Uso:
    python actualizar_imagenes_json.py
    python actualizar_imagenes_json.py --forzar
"""

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).parent
DATA_JSON = RAIZ / "Data" / "episodios.json"
ARCOS_JSON = RAIZ / "Data" / "story_arcs.json"


def prefijo_temporada(numero) -> str:
    """1 -> 's1' | 2.5 -> 's2.5' (igual que las carpetas reales)."""
    if float(numero).is_integer():
        return f"s{int(numero)}"
    return f"s{numero}"


def sin_barra_inicial(ruta: str) -> str:
    if ruta.startswith(("http://", "https://")):
        return ruta
    return ruta.lstrip("/")


def main():
    forzar = "--forzar" in sys.argv

    with open(DATA_JSON, encoding="utf-8") as f:
        data = json.load(f)

    nuevas = corregidas = 0
    for temporada in data["temporadas"]:
        prefijo = prefijo_temporada(temporada["numero"])
        for episodio in temporada["episodios"]:
            actual = (episodio.get("imagen") or "").strip()
            por_defecto = f"assets/img/anime/{prefijo}_title_ep/Episode_{episodio['numero_episodio']}_Title.jpg"
            if forzar or not actual:
                episodio["imagen"] = por_defecto
                nuevas += 1
            elif sin_barra_inicial(actual) != actual:
                episodio["imagen"] = sin_barra_inicial(actual)
                corregidas += 1
        temporada.pop("cantidad_posters", None)

    with open(DATA_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

    with open(ARCOS_JSON, encoding="utf-8") as f:
        arcos = json.load(f)
    for volumen in arcos["volumenes"]:
        portada = volumen.get("portada") or ""
        if sin_barra_inicial(portada) != portada:
            volumen["portada"] = sin_barra_inicial(portada)
            corregidas += 1
    with open(ARCOS_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(arcos, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"Listo: {nuevas} rutas rellenadas, {corregidas} rutas corregidas (sin barra inicial).")


if __name__ == "__main__":
    main()
