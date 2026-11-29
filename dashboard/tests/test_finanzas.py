"""Pruebas de Finanzas: cálculo puro y rutas. Sin red ni disco."""
import tempfile
import unittest
from decimal import Decimal as D

from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from dashboard.app.main import create_app
from dashboard.app.modules.finanzas import almacen, calculo as c, router as fin_router


class CalculoTests(unittest.TestCase):
    def test_salario(self):
        r = c.salario(D(1_000_000))
        self.assertEqual((r["ccss"], r["renta"], r["neto"], r["quincenal"]),
                         (D("108300.00"), D("100000.00"), D("791700.00"), D("395850.00")))

    def test_renta_dummy_es_10_por_ciento(self):
        self.assertEqual(c.renta(D(500)), D(50))

    def test_aguinaldo_es_el_promedio_y_vacios_cuentan_cero(self):
        self.assertEqual(c.aguinaldo([D(1200)] + [D(0)] * 11)["total"], D("100.00"))
        self.assertEqual(c.aguinaldo([D(100)] * 12)["total"], D("100.00"))
        with self.assertRaises(ValueError):
            c.aguinaldo([D(1)] * 11)

    def test_extras_pagan_doble_y_descuentan_sobre_el_total(self):
        r = c.extras(D(1_000_000), D(4), D(5000))
        self.assertEqual(r["total_extras"], D("40000.00"))
        self.assertEqual(r["bruto"], D("1040000.00"))
        self.assertEqual((r["ccss"], r["renta"], r["neto"]),
                         (D("112632.00"), D("104000.00"), D("823368.00")))

    def test_dinero(self):
        self.assertEqual(c.dinero(""), 0)
        self.assertEqual(c.dinero(None), 0)
        self.assertEqual(c.dinero("1234,5"), D("1234.5"))
        self.assertEqual(c.dinero("1,234.50"), D("1234.50"))
        self.assertEqual(c.dinero("₡ 100"), 100)
        for malo in ("abc", "-5", "NaN", "Infinity", "1e99"):
            with self.assertRaises(ValueError, msg=malo):
                c.dinero(malo)


class RutasTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ruta = Path(self.tmp.name) / "finanzas.json"
        p = mock.patch.object(fin_router, "RUTA", self.ruta)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)
        self.app = create_app()
        self.client = TestClient(self.app, base_url="http://localhost")
        self.token = self.app.state.csrf_token

    def post(self, datos):
        return self.client.post("/finanzas/calcular", data=datos, headers={"X-CSRF-Token": self.token})

    def test_pagina(self):
        r = self.client.get("/finanzas/")
        self.assertEqual(r.status_code, 200)
        for t in ("Salario", "Aguinaldo", "Extras", 'name="mes12"'):
            self.assertIn(t, r.text)

    def test_calcular(self):
        r = self.post({"bruto": "1000000", "mes1": "1200", "cantidad": "4", "precio": "5000"})
        self.assertEqual(r.status_code, 200)
        for t in ("₡791,700.00", "₡395,850.00", "₡100.00", "₡823,368.00"):
            self.assertIn(t, r.text)

    def test_entrada_invalida_se_muestra_sin_500(self):
        r = self.post({"bruto": "abc"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("salario bruto no es un número válido", r.text)

    def test_se_guarda_y_se_vuelve_a_cargar(self):
        self.post({"bruto": "1000000", "mes3": "500", "cantidad": "4", "precio": "5000"})
        self.assertEqual(almacen.cargar(self.ruta),
                         {"bruto": "1000000", "mes3": "500", "cantidad": "4", "precio": "5000"})
        html = self.client.get("/finanzas/").text
        self.assertIn('name="bruto" value="1000000"', html)
        self.assertIn('name="mes3" value="500"', html)
        self.assertIn('name="precio" value="5000"', html)

    def test_entrada_invalida_no_se_guarda(self):
        self.post({"bruto": "1000"})
        self.post({"bruto": "abc"})
        self.assertEqual(almacen.cargar(self.ruta), {"bruto": "1000"})

    def test_archivo_corrupto_o_raro_no_rompe_la_pagina(self):
        for contenido in ("{corrupto", "[1, 2]", '{"bruto": 5, "otro": "x", "mes1": "<b>"}'):
            self.ruta.write_text(contenido, encoding="utf-8")
            r = self.client.get("/finanzas/")
            self.assertEqual(r.status_code, 200)
            self.assertNotIn('value="5"', r.text)
        self.assertIn("&lt;b&gt;", r.text)   # el valor se escapa

    def test_menu_pone_finanzas_en_personal_y_no_en_trabajo(self):
        html = self.client.get("/").text
        nav = html[html.index('<nav class="navbar'):html.index("</nav>")]
        self.assertLess(nav.index('href="/horas/"'), nav.index("Personal"))
        self.assertGreater(nav.index('href="/finanzas/"'), nav.index("Personal"))
        self.assertNotIn("Sin elementos todavía", nav.split("Personal", 1)[1])


if __name__ == "__main__":
    unittest.main()
