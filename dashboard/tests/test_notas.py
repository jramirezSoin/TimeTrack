"""Pruebas de Notas: servicio (persistencia en notas.json) y rutas. Sin red ni data/."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from dashboard.app import security
from dashboard.app.main import create_app
from dashboard.app.modules import notas
from dashboard.app.modules.notas import router as notas_router
from dashboard.app.modules.notas.service import COLORES, NotasError, NotasService


class ServicioTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "notas.json"
        self.s = NotasService(self.path)

    def test_vacio_si_no_existe(self):
        self.assertEqual(self.s.listar(), [])

    def test_crear_persiste(self):
        n = self.s.crear("  Comprar café ", "azul")
        self.assertEqual((n["id"], n["texto"], n["color"]), (1, "Comprar café", "azul"))
        datos = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(datos["siguiente_id"], 2)
        self.assertEqual(datos["notas"][0]["texto"], "Comprar café")
        self.assertEqual(NotasService(self.path).listar()[0]["id"], 1)

    def test_posicion_inicial_dentro_del_tablero(self):
        for i in range(30):
            n = self.s.crear(f"n{i}", "grafito")
            self.assertTrue(0 <= n["x"] <= 1 and 0 <= n["y"] <= 1)

    def test_ids_no_se_reutilizan(self):
        self.s.crear("a", "grafito")
        self.s.crear("b", "grafito")
        self.s.borrar(2)
        self.assertEqual(self.s.crear("c", "grafito")["id"], 3)

    def test_validaciones(self):
        with self.assertRaises(NotasError):
            self.s.crear("   ", "grafito")
        with self.assertRaises(NotasError):
            self.s.crear("hola", "fucsia")
        self.assertFalse(self.path.exists())

    def test_texto_se_recorta(self):
        self.assertEqual(len(self.s.crear("x" * 900, "salvia")["texto"]), 500)

    def test_mover_limita_a_0_1(self):
        self.s.crear("a", "grafito")
        self.s.mover(1, "5", "-2")
        n = self.s.listar()[0]
        self.assertEqual((n["x"], n["y"]), (1.0, 0.0))
        self.s.mover(1, "basura", "nan")       # valores inválidos conservan la posición
        self.assertEqual((self.s.listar()[0]["x"], self.s.listar()[0]["y"]), (1.0, 0.0))

    def test_color_y_borrar(self):
        self.s.crear("a", "grafito")
        self.s.cambiar_color(1, "ocre")
        self.assertEqual(self.s.listar()[0]["color"], "ocre")
        with self.assertRaises(NotasError):
            self.s.cambiar_color(1, "nada")
        self.s.borrar(1)
        self.assertEqual(self.s.listar(), [])
        for f in (lambda: self.s.borrar(9), lambda: self.s.mover(9, 0, 0), lambda: self.s.cambiar_color(9, COLORES[0])):
            with self.assertRaises(NotasError):
                f()

    def test_corrupto_no_se_sobrescribe(self):
        self.path.write_text("{no es json", encoding="utf-8")
        with self.assertRaises(NotasError):
            self.s.listar()
        with self.assertRaises(NotasError):
            self.s.crear("a", "grafito")
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{no es json")

    def test_filas_mal_formadas_se_ignoran(self):
        self.path.write_text(json.dumps({"siguiente_id": 1, "notas": [
            "x", {"id": "a", "texto": "t"}, {"id": 4, "texto": "ok", "color": "raro", "x": 9, "y": "z"}]}), encoding="utf-8")
        lista = self.s.listar()
        self.assertEqual([(n["id"], n["color"], n["x"], n["y"]) for n in lista], [(4, "grafito", 1.0, 0.0)])
        self.assertEqual(self.s.crear("nueva", "azul")["id"], 5)


class RutasTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "notas.json"
        self.original = notas_router.service
        notas_router.service = NotasService(self.path)
        self.addCleanup(setattr, notas_router, "service", self.original)
        # El middleware solo admite ciertas IP de cliente; el TestClient llega como "testclient".
        p = mock.patch.object(security, "ALLOWED_CLIENTS", (*security.ALLOWED_CLIENTS, "testclient"))
        p.start()
        self.addCleanup(p.stop)
        self.app = create_app(modules=[notas.module])
        self.client = TestClient(self.app, base_url="http://localhost")

    def post(self, ruta, **datos):
        return self.client.post(ruta, data=datos, headers={"X-CSRF-Token": self.app.state.csrf_token})

    def test_pagina_vacia(self):
        r = self.client.get("/notas/")
        self.assertEqual(r.status_code, 200)
        for t in ("Pegar nota", 'id="notas-tablero"', "/static/notas.js", "Aún no hay notas"):
            self.assertIn(t, r.text)

    def test_aparece_en_el_menu_personal(self):
        self.assertIn('href="/notas/"', self.client.get("/notas/").text)

    def test_crear(self):
        r = self.post("/notas/nueva", texto="Llamar al banco", color="salvia")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Llamar al banco", r.text)
        self.assertIn("nota-salvia", r.text)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["notas"][0]["color"], "salvia")

    def test_crear_vacio_o_color_invalido(self):
        self.assertIn("Escriba el texto", self.post("/notas/nueva", texto=" ", color="azul").text)
        self.assertIn("Color inválido", self.post("/notas/nueva", texto="a", color="x").text)
        self.assertFalse(self.path.exists())

    def test_mover_responde_204_y_guarda(self):
        self.post("/notas/nueva", texto="a", color="azul")
        r = self.post("/notas/1/mover", x="0.5", y="0.25")
        self.assertEqual(r.status_code, 204)
        n = json.loads(self.path.read_text(encoding="utf-8"))["notas"][0]
        self.assertEqual((n["x"], n["y"]), (0.5, 0.25))

    def test_color_y_borrar(self):
        self.post("/notas/nueva", texto="a", color="azul")
        self.assertIn("nota-ocre", self.post("/notas/1/color", color="ocre").text)
        r = self.post("/notas/1/borrar")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('data-id="1"', r.text)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["notas"], [])

    def test_errores_son_200_y_id_no_numerico_422(self):
        r = self.post("/notas/99/borrar")
        self.assertEqual(r.status_code, 200)
        self.assertIn("No existe la nota 99", r.text)
        self.assertEqual(self.post("/notas/abc/borrar").status_code, 422)

    def test_csrf(self):
        self.assertEqual(self.client.post("/notas/nueva", data={"texto": "a", "color": "azul"}).status_code, 403)

    def test_xss_escapado(self):
        r = self.post("/notas/nueva", texto="<script>alert(1)</script>", color="azul")
        self.assertNotIn("<script>alert(1)", r.text)
        self.assertIn("&lt;script&gt;", r.text)

    def test_archivo_corrupto_no_rompe_la_pagina(self):
        self.path.write_text("{roto", encoding="utf-8")
        r = self.client.get("/notas/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("corrupto", r.text)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{roto")


if __name__ == "__main__":
    unittest.main()
