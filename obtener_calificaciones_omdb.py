"""
obtener_calificaciones_omdb.py — Trae el rating de IMDb de cada episodio desde
OMDb (https://www.omdbapi.com/) y lo guarda en el campo "imdb_rating" de
Data/episodios.json.

Cambios respecto a la versión anterior (todos pensados para no perder datos):
  * La API key SOLO se lee de la variable de entorno OMDB_API_KEY. Ya no hay
    ninguna key escrita en el código, así que el archivo se puede subir a un
    repositorio público sin riesgo.
  * Usa https (antes http).
  * Si OMDb falla o no tiene rating para un episodio, se CONSERVA el valor que
    ya había en el JSON (antes se borraba con None).
  * Para el especial de Ryusui (temporada 2.5) solo se acepta un resultado de
    "Season=0" si el título contiene "Ryusui"; antes se cruzaba por número de
    episodio y podía asignarse el rating de otro especial.

Uso (PowerShell):
    $env:OMDB_API_KEY = "tu_key"
    python obtener_calificaciones_omdb.py

Luego regenera el sitio:
    python generar_sitio.py
"""

import json
import os
import sys
import time
from pathlib import Path

import requests

RAIZ = Path(__file__).parent
DATA_JSON = RAIZ / "Data" / "episodios.json"

IMDB_ID_SERIE = "tt9679542"  # Dr. Stone (coincide con Data/ratings.json)
OMDB_URL = "https://www.omdbapi.com/"
PAUSA_ENTRE_PETICIONES_S = 0.5


def pedir_temporada_omdb(api_key: str, numero_temporada) -> dict | None:
    """Pide TODOS los episodios de una temporada en un solo request."""
    params = {"i": IMDB_ID_SERIE, "Season": numero_temporada, "apikey": api_key}
    try:
        respuesta = requests.get(OMDB_URL, params=params, timeout=15)
        respuesta.raise_for_status()
        data = respuesta.json()
    except (requests.exceptions.RequestException, ValueError) as error:
        print(f"    Error pidiendo la temporada {numero_temporada}: {error}")
        return None

    if data.get("Response") == "False":
        print(f"    OMDb respondió error para la temporada {numero_temporada}: {data.get('Error')}")
        return None
    return data


def _a_float(valor):
    if valor in (None, "", "N/A"):
        return None
    try:
        return float(valor)
    except ValueError:
        return None


def aplicar_ratings(temporada: dict, data_omdb: dict) -> tuple[int, int]:
    """Cruza los episodios de OMDb con los del JSON por número de episodio.
    Solo escribe cuando OMDb trae un rating válido. Devuelve (actualizados, sin_dato)."""
    por_numero = {}
    for ep in data_omdb.get("Episodes", []):
        try:
            por_numero[int(ep["Episode"])] = _a_float(ep.get("imdbRating"))
        except (KeyError, ValueError):
            continue

    actualizados = sin_dato = 0
    for episodio in temporada["episodios"]:
        rating = por_numero.get(episodio["numero_episodio"])
        if rating is None:
            sin_dato += 1
            continue
        episodio["imdb_rating"] = rating
        actualizados += 1
    return actualizados, sin_dato


def aplicar_especial_ryusui(api_key: str, temporada: dict) -> tuple[int, int]:
    """El especial de Ryusui suele estar en 'Season 0' de IMDb. Solo se acepta
    un episodio cuyo título contenga 'Ryusui'."""
    data = pedir_temporada_omdb(api_key, 0)
    if data:
        for ep in data.get("Episodes", []):
            rating = _a_float(ep.get("imdbRating"))
            if rating is not None and "ryusui" in (ep.get("Title") or "").lower():
                temporada["episodios"][0]["imdb_rating"] = rating
                return 1, 0
    print("    No se encontró el especial de Ryusui en OMDb; se conserva el valor actual.")
    return 0, len(temporada["episodios"])


def main() -> int:
    api_key = os.environ.get("OMDB_API_KEY", "").strip()
    if not api_key:
        print("ERROR: define la variable de entorno OMDB_API_KEY antes de ejecutar.")
        print('       PowerShell:  $env:OMDB_API_KEY = "tu_key"')
        return 1

    with open(DATA_JSON, encoding="utf-8") as f:
        data = json.load(f)

    total_ok = total_sin = 0
    for temporada in data["temporadas"]:
        numero = temporada["numero"]
        print(f"\nTemporada {numero} ({temporada.get('nombre', '')})...")

        if float(numero) != int(numero):  # 2.5 -> especial
            ok, sin = aplicar_especial_ryusui(api_key, temporada)
        else:
            data_omdb = pedir_temporada_omdb(api_key, int(numero))
            if data_omdb is None:
                ok, sin = 0, len(temporada["episodios"])
            else:
                ok, sin = aplicar_ratings(temporada, data_omdb)

        print(f"  Resultado: {ok} actualizados, {sin} sin dato nuevo (se conserva lo que había).")
        total_ok += ok
        total_sin += sin
        time.sleep(PAUSA_ENTRE_PETICIONES_S)

    with open(DATA_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("\n" + "=" * 60)
    print(f"Listo. {total_ok} ratings actualizados, {total_sin} sin dato nuevo.")
    print("Data/episodios.json guardado. Ahora ejecuta: python generar_sitio.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
