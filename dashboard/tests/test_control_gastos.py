"""Pruebas de Control de Gastos: proyección pura, almacén compartido con Finanzas y rutas. Sin red ni data/ real."""
import json
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from dashboard.app.main import create_app
from dashboard.app.modules.control_gastos import calculo as c, graficas, router as cg_router
from dashboard.app.modules.finanzas import almacen, calculo as fin_calculo, router as fin_router


def gasto(monto, desde, meses=None, desc="G"):
    return {"id": "x", "descripcion": desc, "monto": str(monto), "desde": desde, "meses": meses}


def ingreso(monto, mes, rec=False):
    return {"id": "y", "descripcion": "I", "monto": str(monto), "mes": mes, "recurrente": rec}


class ProyeccionTests(unittest.TestCase):
    def test_solo_salario(self):
        p = c.proyeccion(D(1000), [], [], "2026-11")
        self.assertEqual(len(p), 12)
        self.assertTrue(all(f["ingresos"] == 1000 and f["gastos"] == 0 for f in p))
        self.assertEqual(p[-1]["acumulado"], 12000)

    def test_ingreso_puntual_solo_en_su_mes_y_recurrente_desde_su_mes(self):
        p = c.proyeccion(D(0), [ingreso(500, "2026-12")], [], "2026-11")
        self.assertEqual([f["ingresos"] for f in p[:3]], [0, 500, 0])
        p = c.proyeccion(D(0), [ingreso(500, "2026-12", True)], [], "2026-11")
        self.assertEqual([f["ingresos"] for f in p[:3]], [0, 500, 500])

    def test_gasto_fijo_dura_los_12_meses(self):
        p = c.proyeccion(D(0), [], [gasto(100, "2026-11")], "2026-11")
        self.assertTrue(all(f["gastos"] == 100 for f in p))

    def test_gasto_a_plazo_aparece_exactamente_n_meses_y_cruza_el_anio(self):
        p = c.proyeccion(D(0), [], [gasto(100, "2026-12", 3)], "2026-11")
        self.assertEqual([f["mes"] for f in p if f["gastos"]], ["2026-12", "2027-01", "2027-02"])

    def test_gasto_que_empieza_en_el_futuro_o_ya_termino(self):
        p = c.proyeccion(D(0), [], [gasto(100, "2027-03"), gasto(50, "2026-01", 3)], "2026-11")
        self.assertEqual(p[0]["gastos"], 0)
        self.assertEqual(p[4]["gastos"], 100)

    def test_saldo_y_acumulado(self):
        p = c.proyeccion(D(1000), [], [gasto(1500, "2026-11", 2)], "2026-11")
        self.assertEqual((p[0]["saldo"], p[1]["acumulado"], p[2]["acumulado"]), (-500, -1000, 0))

    def test_restantes_y_desglose(self):
        self.assertIsNone(c.restantes(gasto(1, "2026-11"), "2026-11"))
        self.assertEqual(c.restantes(gasto(1, "2026-11", 3), "2026-12"), 2)
        self.assertEqual(c.restantes(gasto(1, "2026-01", 3), "2026-12"), 0)
        self.assertEqual(c.restantes(gasto(1, "2027-01", 3), "2026-12"), 3)
        d = c.desglose([gasto(10, "2026-11", desc="a"), gasto(30, "2026-11", desc="b")], "2026-11")
        self.assertEqual([n for n, _ in d], ["b", "a"])


class ValidacionTests(unittest.TestCase):
    def test_gasto_valido(self):
        g = c.gasto_desde_form({"descripcion": " Celular ", "monto": "40000", "desde": "2026-11", "meses": "10"})
        self.assertEqual((g["descripcion"], g["monto"], g["meses"]), ("Celular", "40000.00", 10))
        self.assertIsNone(c.gasto_desde_form({"descripcion": "a", "monto": "1", "desde": "2026-11"})["meses"])

    def test_rechazos(self):
        base = {"descripcion": "a", "monto": "1", "desde": "2026-11"}
        for cambio in ({"descripcion": " "}, {"descripcion": "x" * 61}, {"monto": "0"}, {"monto": "abc"},
                       {"monto": "-5"}, {"desde": "2026-13"}, {"desde": ""}, {"meses": "0"}, {"meses": "121"},
                       {"meses": "2.5"}):
            with self.assertRaises(ValueError, msg=str(cambio)):
                c.gasto_desde_form({**base, **cambio})
        with self.assertRaises(ValueError):
            c.ingreso_desde_form({"descripcion": "a", "monto": "1", "mes": "mañana"})


class AlmacenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ruta = Path(self.tmp.name) / "finanzas.json"

    def test_guardar_finanzas_no_borra_control(self):
        almacen.guardar_control({"ingresos": [], "gastos": [c.gasto_desde_form(
            {"descripcion": "Alquiler", "monto": "100", "desde": "2026-11"})]}, self.ruta)
        almacen.guardar({"bruto": "1000"}, self.ruta)
        self.assertEqual(almacen.cargar(self.ruta), {"bruto": "1000"})
        self.assertEqual(almacen.cargar_control(self.ruta)["gastos"][0]["descripcion"], "Alquiler")

    def test_guardar_control_no_borra_campos_de_finanzas(self):
        almacen.guardar({"bruto": "1000", "mes2": "5"}, self.ruta)
        almacen.guardar_control({"ingresos": [], "gastos": []}, self.ruta)
        self.assertEqual(almacen.cargar(self.ruta), {"bruto": "1000", "mes2": "5"})

    def test_archivo_corrupto_o_raro_da_vacio(self):
        for contenido in ("{corrupto", "[1]", '{"control": 5}', '{"control": {"gastos": "x", "ingresos": [1, {"id": 3}]}}'):
            self.ruta.write_text(contenido, encoding="utf-8")
            self.assertEqual(almacen.cargar_control(self.ruta), {"ingresos": [], "gastos": []}, contenido)
        self.assertEqual(almacen.cargar_control(Path(self.tmp.name) / "no_existe.json"), {"ingresos": [], "gastos": []})


class RutasTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ruta = Path(self.tmp.name) / "finanzas.json"
        for p in (mock.patch.object(fin_router, "RUTA", self.ruta), mock.patch.object(cg_router, "_hoy", lambda: "2026-11")):
            p.start()
            self.addCleanup(p.stop)
        self.app = create_app()
        self.client = TestClient(self.app, base_url="http://localhost")
        self.token = self.app.state.csrf_token

    def post(self, url, datos=None):
        return self.client.post(url, data=datos or {}, headers={"X-CSRF-Token": self.token})

    def test_pagina_sin_datos(self):
        r = self.client.get("/gastos/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Aún no hay salario guardado", r.text)
        self.assertIn("<svg", r.text)

    def test_pagina_incluye_la_linea_de_saldo_acumulado(self):
        self.assertIn("graf-linea", self.client.get("/gastos/").text)

    def test_usa_el_salario_de_finanzas(self):
        almacen.guardar({"bruto": "1000000"}, self.ruta)
        esperado = fin_router.colones(fin_calculo.salario(D(1_000_000))["neto"])   # sigue a la renta vigente
        self.assertIn(esperado, self.client.get("/gastos/").text)

    def test_agregar_y_eliminar_gasto_e_ingreso_persisten(self):
        r = self.post("/gastos/gastos", {"descripcion": "Celular", "monto": "40000", "desde": "2026-11", "meses": "10"})
        self.assertIn("10 meses desde Nov 26", r.text)
        self.post("/gastos/ingresos", {"descripcion": "Bono", "monto": "200000", "mes": "2026-12", "recurrente": "1"})
        ctl = almacen.cargar_control(self.ruta)
        self.assertEqual((len(ctl["gastos"]), len(ctl["ingresos"]), ctl["ingresos"][0]["recurrente"]), (1, 1, True))
        self.assertIn("Celular", self.client.get("/gastos/").text)    # persiste entre cargas
        self.post(f"/gastos/gastos/{ctl['gastos'][0]['id']}/eliminar")
        self.post(f"/gastos/ingresos/{ctl['ingresos'][0]['id']}/eliminar")
        self.assertEqual(almacen.cargar_control(self.ruta), {"ingresos": [], "gastos": []})

    def test_calcular_en_finanzas_no_borra_los_gastos(self):
        self.post("/gastos/gastos", {"descripcion": "Alquiler", "monto": "100", "desde": "2026-11"})
        self.post("/finanzas/calcular", {"bruto": "1000000"})
        self.assertEqual(len(almacen.cargar_control(self.ruta)["gastos"]), 1)
        self.assertEqual(almacen.cargar(self.ruta)["bruto"], "1000000")

    def test_entrada_invalida_muestra_mensaje_y_conserva_lo_escrito(self):
        r = self.post("/gastos/gastos", {"descripcion": "Algo", "monto": "0", "desde": "2026-11"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("mayor que cero", r.text)
        self.assertIn('value="Algo"', r.text)
        self.assertFalse(self.ruta.exists())

    def test_xss_se_escapa_en_lista_grafica_y_aria(self):
        mal = '<script>alert(1)</script>"><img src=x>'
        self.post("/gastos/gastos", {"descripcion": mal[:60], "monto": "100", "desde": "2026-11"})
        html = self.client.get("/gastos/").text
        self.assertNotIn("<script>alert(1)", html)
        self.assertNotIn("<img src=x>", html)

    def test_tipo_desconocido_404_y_menu(self):
        self.assertEqual(self.post("/gastos/otro/abc/eliminar").status_code, 404)
        html = self.client.get("/").text
        nav = html[html.index('<nav class="navbar'):html.index("</nav>")]
        self.assertGreater(nav.index('href="/gastos/"'), nav.index("Personal"))


class GraficasTests(unittest.TestCase):
    def test_barras_con_datos_en_cero_no_fallan(self):
        svg = graficas.barras_mensuales(c.proyeccion(D(0), [], [], "2026-11"))
        self.assertIn("<svg", svg)
        self.assertEqual(graficas.barras_gastos([]), "")

    def test_linea_acumulado_con_negativos_y_con_ceros(self):
        neg = graficas.linea_acumulado(c.proyeccion(D(1000), [], [gasto(1500, "2026-11")], "2026-11"))
        self.assertIn("graf-linea", neg)
        self.assertIn("−", neg)                      # el eje y el valor final muestran negativos
        self.assertEqual(neg.count('<circle class="graf-punto"'), 12)
        cero = graficas.linea_acumulado(c.proyeccion(D(0), [], [], "2026-11"))
        self.assertIn("graf-linea", cero)

    def test_titulos_escapados(self):
        svg = graficas.barras_gastos([("<b>x</b>", D(10))])
        self.assertNotIn("<b>", svg)


if __name__ == "__main__":
    unittest.main()
