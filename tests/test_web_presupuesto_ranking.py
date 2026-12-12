"""El ranking de la web quita los municipios donde no llega el presupuesto o que no cumplen la
latencia máxima o la electricidad limpia mínima, sin cambiar el orden.

Ejecuta src/web_cliente/js/ranking.js con Node; si Node no está instalado, se salta.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
JS = RAIZ / "src" / "web_cliente" / "js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node no está instalado")

PRUEBA = """
const { cabe, entra, ordenar } = await import(%s);
const municipios = JSON.parse(process.argv[1]);
console.log(JSON.stringify({
  cabe: municipios.map((m) => cabe(m)),
  ranking: ordenar(municipios.filter(cabe)).map((m) => m.ine),
  entra: ordenar(municipios.filter(entra)).map((m) => m.ine),
}));
"""


def _ranking(municipios):
    url = json.dumps((JS / "ranking.js").as_uri())
    salida = subprocess.run(
        ["node", "--input-type=module", "-e", PRUEBA % url, json.dumps(municipios)],
        capture_output=True, text=True, encoding="utf-8", check=True, cwd=RAIZ,
    )
    return json.loads(salida.stdout)


def _municipio(ine, veredicto, nota, capex, presupuesto=400):
    return {"ine": ine, "viabilidad": {"veredicto": veredicto, "nota_global": nota, "nota_bruta": nota},
            "simulacion": {"capex_millones": capex, "presupuesto_millones": presupuesto}}


def test_quita_los_que_no_llegan_y_mantiene_el_orden_por_viabilidad():
    resultado = _ranking([
        _municipio("00001", "viable", 90, 390),   # más caro, pero más viable: sigue primero
        _municipio("00002", "viable", 95, 450),   # el mejor, pero no llega el presupuesto
        _municipio("00003", "viable", 80, 350),
        _municipio("00004", "viable con condiciones", 99, 300),
        _municipio("00005", "viable", 70, 400),   # justo el presupuesto: llega
    ])
    assert resultado["cabe"] == [True, False, True, True, True]
    assert resultado["ranking"] == ["00001", "00003", "00005", "00004"]


def test_sin_dato_de_inversion_o_presupuesto_no_se_descarta():
    resultado = _ranking([
        _municipio("00001", "viable", 90, None),
        _municipio("00002", "viable", 80, 500, presupuesto=None),
        {"ine": "00003", "viabilidad": {"veredicto": "viable", "nota_global": 70}},
    ])
    assert resultado["cabe"] == [True, True, True]


def test_si_no_llega_en_ninguno_el_ranking_queda_vacio():
    resultado = _ranking([_municipio("00001", "viable", 90, 500), _municipio("00002", "viable", 80, 450)])
    assert resultado["ranking"] == []


def test_quita_los_que_no_cumplen_la_latencia_o_la_electricidad_limpia():
    latencia = {**_municipio("00001", "viable", 99, 300), "estado": "Latencia estimada superior al máximo"}
    limpia = {**_municipio("00002", "viable", 98, 300),
              "estado": "Generación sin emisiones inferior al mínimo o sin dato"}
    pasa = {**_municipio("00003", "viable", 90, 300), "estado": "Pasa el filtro territorial"}
    caro = {**_municipio("00004", "viable", 95, 500), "estado": "Pasa el filtro territorial"}
    red = {**_municipio("00005", "no viable", 97, 300), "estado": "Capacidad eléctrica insuficiente"}
    resultado = _ranking([latencia, limpia, pasa, caro, red])
    # La red ya la marca el veredicto («no viable»): se queda, al final.
    assert resultado["entra"] == ["00003", "00005"]
