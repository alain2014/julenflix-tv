"""Pruebas de ordenar.py con un AllDebrid falso. Se lanzan con: python3 -m unittest discover servidor"""
import contextlib, importlib.util, io, os, shutil, tempfile, unittest, urllib.error
from unittest import mock

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ordenar.py")

class OrdenarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.nube, self.destino = os.path.join(self.tmp, "nube"), os.path.join(self.tmp, "biblioteca")
        self.clave = os.path.join(self.tmp, "clave")
        with open(self.clave, "w") as f:
            f.write("clave")
        for carpeta in ("magnets", "links"):
            os.makedirs(os.path.join(self.nube, carpeta))
        self.ve, self.llamadas, self.reloj = True, [], 2e9

    def subir(self, *ficheros):
        for fichero in ficheros:
            ruta = os.path.join(self.nube, fichero)
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            open(ruta, "w").close()

    def pasada(self, minutos=1, isdir=os.path.isdir):
        """Una pasada del temporizador, con el script recien cargado como en la realidad. Devuelve cuantos cambios hace."""
        self.reloj += 60 * minutos
        with mock.patch("sys.argv", ["ordenar.py", self.destino]):
            spec = importlib.util.spec_from_file_location("ordenar", SCRIPT)
            o = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(o)
        o.ORIGEN = [os.path.join(self.nube, c) for c in ("magnets", "links")]
        o.CLAVE = self.clave

        def api(ruta, metodo="GET"):
            if ruta.startswith("/Environment"):
                if not self.ve:
                    raise urllib.error.HTTPError(ruta, 500, "sin montaje", None, None)
                return [{}]
            self.llamadas.append("escanear")

        o.api = api
        with mock.patch("os.path.ismount", return_value=True), mock.patch("os.path.isdir", isdir), \
                mock.patch("time.time", lambda: self.reloj), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch("subprocess.run", lambda orden, **_: self.llamadas.append(" ".join(orden))):
            o.main()
        return len(o.CAMBIOS)

    def biblioteca(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.destino) for d, subdirs, ficheros in os.walk(self.destino)
                      for f in subdirs + ficheros if os.path.islink(os.path.join(d, f)))

    def test_nombres(self):
        casos = {
            "Blade.Runner.2049.1080p.mkv": "peliculas/Blade.Runner.2049.1080p.mkv",
            "Se7en.1995.1920x1080.mkv": "peliculas/Se7en.1995.1920x1080.mkv",
            "Mobland.S01E03.mkv": "series/Mobland/Season 01/Mobland.S01E03.mkv",
            "Silo - Temporada 1 [HDTV][Cap.101]/a.mkv": "series/Silo/Season 01/Silo S01E01 - Temporada 1 [HDTV].mkv",
            "Fringe [HDTV][Cap.101_102]/a.avi": "series/Fringe/Season 01/Fringe S01E01-E02 - [HDTV].avi",
            "Los Serrano 1x05.avi": "series/Los Serrano/Season 01/Los Serrano S01E05.avi",
            "El Internado T02E05 720p.mkv": "series/El Internado/Season 02/El Internado S02E05 - 720p.mkv",
            "Dark.Matter.S01.COMPLETE/Dark.Matter.S01E01.mkv": "series/Dark Matter/Season 01/Dark.Matter.S01.COMPLETE",
        }
        for torrent, esperado in casos.items():
            with self.subTest(torrent):
                self.subir("magnets/" + torrent)
                self.pasada()
                self.assertIn(esperado, self.biblioteca())

    def test_temporada_sin_decirlo_en_el_nombre(self):
        self.subir(*(f"magnets/Chernobyl (2019) 1080p/Chernobyl.S01E0{e}.mkv" for e in (1, 2)))
        self.pasada()
        self.assertEqual(self.biblioteca(), [f"series/Chernobyl (2019)/Season 01/Chernobyl (2019) S01E0{e} - Chernobyl.S01E0{e}.mkv" for e in (1, 2)])

    def test_dos_archivos_iguales_no_se_turnan(self):
        self.subir("magnets/Peli.2020.mkv", "links/Peli.2020.mkv")
        self.assertEqual([self.pasada() for _ in range(3)], [1, 0, 0])

    def test_un_fallo_de_un_momento_no_quita_nada(self):
        self.subir("magnets/Peli.2020/Peli.mkv", "magnets/Otra.2021.mkv")
        self.pasada()
        antes = self.biblioteca()
        self.assertEqual(self.pasada(isdir=lambda p, isdir=os.path.isdir: not p.endswith("Peli.2020") and isdir(p)), 0)
        self.assertEqual(self.biblioteca(), antes)

    def test_lo_borrado_en_alldebrid_se_quita_a_la_hora(self):
        self.subir("magnets/Peli.2020.mkv", "magnets/Otra.2021.mkv")
        self.pasada()
        os.unlink(os.path.join(self.nube, "magnets/Peli.2020.mkv"))
        self.pasada()
        self.assertEqual(len(self.biblioteca()), 2)
        self.pasada(minutos=61)
        self.assertEqual(self.biblioteca(), ["peliculas/Otra.2021.mkv"])

    def test_carpeta_de_torrents_vacia_no_toca_nada(self):
        self.subir("magnets/Peli.2020.mkv", "links/Otra.2021.mkv")
        self.pasada()
        os.unlink(os.path.join(self.nube, "magnets/Peli.2020.mkv"))
        self.pasada()
        self.pasada(minutos=61)
        self.assertEqual(len(self.biblioteca()), 2)

    def test_escanea_con_cambios_y_cada_media_hora(self):
        self.subir("magnets/Peli.2020.mkv")
        self.pasada()
        self.assertEqual(self.llamadas, ["escanear"])
        self.pasada()
        self.assertEqual(self.llamadas, ["escanear"])
        self.pasada(minutos=30)
        self.assertEqual(self.llamadas, ["escanear"] * 2)

    def test_si_jellyfin_no_ve_alldebrid_no_escanea_y_lo_reinicia(self):
        self.subir("magnets/Peli.2020.mkv")
        self.ve = False
        self.pasada()
        self.assertEqual(self.llamadas, [])
        self.pasada()
        self.pasada()
        self.assertEqual(self.llamadas, ["docker restart jellyfin"])
        self.ve = True
        self.pasada()
        self.assertEqual(self.llamadas, ["docker restart jellyfin", "escanear"])

if __name__ == "__main__":
    unittest.main()
