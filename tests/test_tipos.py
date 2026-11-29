import unittest

from timetrack.tipos import Tipo, normalizar, tipo_de


class TiposTests(unittest.TestCase):
    def test_prefijos(self):
        self.assertEqual(tipo_de("SC200129882"), Tipo.INCIDENTE)
        self.assertEqual(tipo_de("SS100001541"), Tipo.SOLICITUD)
        self.assertEqual(tipo_de("HU217241"), Tipo.HISTORIA)

    def test_sin_prefijo_es_incidente(self):
        self.assertEqual(tipo_de("100001273"), Tipo.INCIDENTE)

    def test_tipo_de_work_item(self):
        self.assertEqual(Tipo.INCIDENTE.work_item_type, "Bug")
        self.assertEqual(Tipo.SOLICITUD.work_item_type, "Bug")
        self.assertEqual(Tipo.HISTORIA.work_item_type, "User Story")

    def test_normaliza_mayusculas_y_espacios(self):
        self.assertEqual(normalizar("  ss100001541 "), "SS100001541")
        self.assertEqual(tipo_de("hu217241"), Tipo.HISTORIA)

    def test_formatos_invalidos(self):
        for malo in ("XX123", "SS", "HU12A", "SC-1", "12 3", ""):
            with self.assertRaises(ValueError, msg=malo):
                tipo_de(malo)
            with self.assertRaises(ValueError, msg=malo):
                normalizar(malo)

    def test_no_estricto_deja_formatos_desconocidos(self):
        self.assertEqual(normalizar(" raro ", estricto=False), "raro")
        self.assertEqual(normalizar("hu1", estricto=False), "HU1")


if __name__ == "__main__":
    unittest.main()
