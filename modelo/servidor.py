"""Sirve la página y su API, solo en esta computadora.

Uso: python -m modelo.servidor [--puerto 8765]
"""
import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import config, registro, tabla
from .actualizar import actualizar
from .config import ErrorUsuario
from .pronosticar import a_json, preparar

# Explícitos: en Windows el registro a veces asocia .js con text/plain.
TIPOS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}
candado = threading.Lock()
_cache: dict = {}


def preparado():
    """Entrena una vez y reutiliza mientras la tabla no cambie."""
    marca = config.TABLA.stat().st_mtime_ns if config.TABLA.exists() else None
    if marca is None or _cache.get("marca") != marca:
        _cache.update(datos=preparar(tabla.leer(), registro.MODELO), marca=marca)
    return _cache["datos"]


def numero(datos: dict, clave: str) -> float:
    try:
        return float(datos[clave])
    except (KeyError, TypeError, ValueError):
        raise ErrorUsuario("Completa la línea y los dos momios con números.")


class Manejador(BaseHTTPRequestHandler):
    def responder(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", f"{tipo}; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def json(self, datos, codigo: int = 200) -> None:
        self.responder(codigo, json.dumps(datos, ensure_ascii=False).encode(), "application/json")

    def es_local(self) -> bool:
        """Rechaza otros sitios abiertos en el navegador que intenten usar la API."""
        puerto = self.server.server_address[1]
        hosts = {f"127.0.0.1:{puerto}", f"localhost:{puerto}"}
        origen = self.headers.get("Origin")
        return (self.headers.get("Host") in hosts
                and (origen is None or origen in {f"http://{h}" for h in hosts}))

    def atender(self, metodo: str) -> None:
        if not self.es_local():
            return self.json({"error": "Solo se puede usar desde esta computadora."}, 403)
        url = urlsplit(self.path)
        try:
            if not url.path.startswith("/api/"):
                return self.estatico(url.path) if metodo == "GET" else self.no_existe()
            with candado:
                self.api(metodo, url.path, {k: v[0] for k, v in parse_qs(url.query).items()})
        except ErrorUsuario as e:
            self.json({"error": str(e)}, 400)
        except Exception as e:  # la página debe recibir algo legible; la traza va a consola
            self.json({"error": "Falló el servidor. Revisa la ventana de PowerShell."}, 500)
            raise e

    def no_existe(self) -> None:
        self.json({"error": "No existe."}, 404)

    def estatico(self, ruta: str) -> None:
        archivo = (config.WEB / (ruta.lstrip("/") or "index.html")).resolve()
        if not (archivo.is_relative_to(config.WEB) and archivo.is_file()
                and archivo.suffix in TIPOS):
            return self.no_existe()
        self.responder(200, archivo.read_bytes(), TIPOS[archivo.suffix])

    def cuerpo(self) -> dict:
        largo = int(self.headers.get("Content-Length") or 0)
        if not 0 < largo < 10_000:
            raise ErrorUsuario("Faltan los datos de la línea.")
        try:
            datos = json.loads(self.rfile.read(largo))
        except ValueError:
            datos = None
        if not isinstance(datos, dict):
            raise ErrorUsuario("Los datos de la línea no se entienden.")
        return datos

    def api(self, metodo: str, ruta: str, q: dict) -> None:
        if (metodo, ruta) == ("GET", "/api/jornada"):
            self.json(a_json(*preparado(), registro.MODELO))
        elif (metodo, ruta) == ("GET", "/api/calculo"):
            linea, mas, menos = (numero(q, k) for k in ("linea", "momioMas", "momioMenos"))
            registro.validar(linea, mas, menos)
            _, _, prob = registro.pronostico(preparado(), q.get("partidoId", ""),
                                             q.get("qbId", ""), linea)
            self.json(registro.calcular(prob, mas, menos))
        elif (metodo, ruta) == ("GET", "/api/registro"):
            self.json(registro.leer())
        elif (metodo, ruta) == ("POST", "/api/lineas"):
            d = self.cuerpo()
            id_ = registro.agregar(
                preparado(), str(d.get("partidoId")), str(d.get("qbId")), str(d.get("casa") or ""),
                *(numero(d, k) for k in ("linea", "momioMas", "momioMenos")))
            self.json({"id": id_}, 201)
        elif metodo == "DELETE" and ruta.removeprefix("/api/lineas/").isdecimal():
            registro.borrar(int(ruta.removeprefix("/api/lineas/")))
            self.json({})
        elif (metodo, ruta) == ("POST", "/api/actualizar"):
            actualizar()
            self.json({})
        else:
            self.no_existe()

    def do_GET(self) -> None:
        self.atender("GET")

    def do_POST(self) -> None:
        self.atender("POST")

    def do_DELETE(self) -> None:
        self.atender("DELETE")

    def log_message(self, *_) -> None:
        pass


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--sin-navegador", action="store_true")
    a = p.parse_args()
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", a.puerto), Manejador)
    except OSError:
        raise SystemExit(f"El puerto {a.puerto} está ocupado. Prueba con --puerto 8766")
    url = f"http://127.0.0.1:{a.puerto}"
    print(f"Página en {url}  (Ctrl+C para cerrar)")
    if not a.sin_navegador:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("Cerrado")


if __name__ == "__main__":
    main()
