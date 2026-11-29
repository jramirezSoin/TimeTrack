"""Pruebas del Focus Timer: la página se sirve con sus controles. El temporizador corre en el navegador."""
import unittest

from fastapi.testclient import TestClient

from dashboard.app.main import create_app
from dashboard.app.modules import focus


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(modules=[focus.module]), base_url="http://localhost")

    def test_pagina(self):
        r = self.client.get("/focus/")
        self.assertEqual(r.status_code, 200)
        for t in ("Focus Timer", 'id="focus-tiempo"', 'id="focus-iniciar"', 'id="focus-min-larga"',
                  "/static/focus.js"):
            self.assertIn(t, r.text)

    def test_estatico(self):
        self.assertEqual(self.client.get("/static/focus.js").status_code, 200)


if __name__ == "__main__":
    unittest.main()
