#!/usr/bin/env python3
"""Servidor web interno para registrar horas extra.

Requisitos:
- Solo librería estándar de Python.
- Interfaz HTML/CSS/JS (Bootstrap por CDN).
- Persistencia en JSON local.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_FILE = DATA_DIR / "registros.json"
TEMPLATE_FILE = BASE_DIR / "index.html"


def ensure_storage() -> None:
    """Crea carpeta y JSON de almacenamiento si no existen."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        DATA_FILE.write_text("[]", encoding="utf-8")


def load_records() -> list[dict[str, Any]]:
    """Carga registros desde disco de forma segura."""
    ensure_storage()
    try:
        content = DATA_FILE.read_text(encoding="utf-8")
        data = json.loads(content)
        if isinstance(data, list):
            return data
    except (json.JSONDecodeError, OSError):
        pass
    # Si el archivo está corrupto, lo reiniciamos para no romper la app.
    DATA_FILE.write_text("[]", encoding="utf-8")
    return []


def save_records(records: list[dict[str, Any]]) -> None:
    """Guarda lista de registros en JSON."""
    ensure_storage()
    DATA_FILE.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def sanitize_text(value: str, *, max_len: int = 200) -> str:
    """Limpieza básica de texto para evitar basura o HTML peligroso."""
    cleaned = " ".join(value.strip().split())
    cleaned = cleaned[:max_len]
    return html.escape(cleaned)


def validate_payload(payload: dict[str, Any]) -> tuple[bool, str, dict[str, Any]]:
    """Valida y normaliza un payload de registro."""
    nombre = sanitize_text(str(payload.get("nombre", "")), max_len=100)
    apellido = sanitize_text(str(payload.get("apellido", "")), max_len=100)
    motivo = sanitize_text(str(payload.get("motivo", "")), max_len=500)
    horas_raw = str(payload.get("horas", "")).strip()
    fecha_raw = str(payload.get("fecha", "")).strip()

    if not nombre:
        return False, "El nombre es obligatorio.", {}
    if not apellido:
        return False, "El apellido es obligatorio.", {}
    if not horas_raw:
        return False, "Las horas trabajadas son obligatorias.", {}
    try:
        horas = float(horas_raw)
    except ValueError:
        return False, "Las horas trabajadas deben ser numéricas.", {}
    if horas <= 0:
        return False, "Las horas trabajadas deben ser mayores que cero.", {}

    if not fecha_raw:
        return False, "La fecha es obligatoria.", {}

    try:
        fecha_obj = datetime.strptime(fecha_raw, "%Y-%m-%d")
    except ValueError:
        return False, "La fecha debe tener formato YYYY-MM-DD.", {}

    if not motivo:
        return False, "El motivo es obligatorio.", {}

    now = datetime.now().isoformat(timespec="seconds")
    normalized = {
        "id": int(datetime.now().timestamp() * 1000),
        "nombre": nombre,
        "apellido": apellido,
        "horas": round(horas, 2),
        "fecha": fecha_obj.strftime("%Y-%m-%d"),
        "motivo": motivo,
        "created_at": now,
    }
    return True, "OK", normalized


def sort_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ordena por fecha más reciente primero (y luego por creación)."""

    def parse_date(rec: dict[str, Any]) -> tuple[datetime, datetime]:
        date_text = str(rec.get("fecha", ""))
        created_text = str(rec.get("created_at", ""))
        try:
            date_obj = datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            date_obj = datetime.min
        try:
            created_obj = datetime.fromisoformat(created_text)
        except ValueError:
            created_obj = datetime.min
        return date_obj, created_obj

    return sorted(records, key=parse_date, reverse=True)


class AppHandler(BaseHTTPRequestHandler):
    """Manejador HTTP con rutas explícitas para seguridad básica."""

    server_version = "HorasExtraHTTP/1.0"

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, file_path: Path) -> None:
        if not file_path.exists() or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "No encontrado")
            return
        content = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            self._send_html(TEMPLATE_FILE)
            return

        if path == "/api/registros":
            records = sort_records(load_records())
            self._send_json(HTTPStatus.OK, {"ok": True, "data": records})
            return

        if path == "/api/export.csv":
            self._handle_export_csv()
            return

        # Rutas no permitidas -> 404 sin exploración de directorios.
        self.send_error(HTTPStatus.NOT_FOUND, "Ruta no disponible")

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/api/registros":
            self.send_error(HTTPStatus.NOT_FOUND, "Ruta no disponible")
            return

        try:
            content_len = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_len = 0

        raw = self.rfile.read(content_len)
        content_type = self.headers.get("Content-Type", "")

        try:
            if "application/json" in content_type:
                payload = json.loads(raw.decode("utf-8"))
            elif "application/x-www-form-urlencoded" in content_type:
                parsed_form = parse_qs(raw.decode("utf-8"), keep_blank_values=True)
                payload = {k: v[0] if isinstance(v, list) and v else "" for k, v in parsed_form.items()}
            else:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": "Content-Type no soportado."},
                )
                return
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "JSON inválido."})
            return

        valid, msg, normalized = validate_payload(payload)
        if not valid:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": msg})
            return

        records = load_records()
        records.append(normalized)
        save_records(records)

        self._send_json(HTTPStatus.CREATED, {"ok": True, "message": "Registro guardado correctamente."})

    def do_DELETE(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/registros/"):
            self.send_error(HTTPStatus.NOT_FOUND, "Ruta no disponible")
            return

        record_id = parsed.path.removeprefix("/api/registros/").strip()
        if not record_id.isdigit():
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "ID inválido."})
            return

        records = load_records()
        target_id = int(record_id)
        updated = [r for r in records if int(r.get("id", -1)) != target_id]

        if len(updated) == len(records):
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Registro no encontrado."})
            return

        save_records(updated)
        self._send_json(HTTPStatus.OK, {"ok": True, "message": "Registro eliminado."})

    def _handle_export_csv(self) -> None:
        records = sort_records(load_records())
        fieldnames = ["nombre", "apellido", "horas", "fecha", "motivo"]

        csv_path = DATA_DIR / "registros_export.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in records:
                writer.writerow({k: r.get(k, "") for k in fieldnames})

        data = csv_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", 'attachment; filename="registros_export.csv"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        """Log simple en consola."""
        print(f"[{self.log_date_time_string()}] {self.address_string()} - {format % args}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Servidor interno de horas extra")
    parser.add_argument("--host", default="0.0.0.0", help="Host de escucha (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=12345, help="Puerto (default: 12345)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ensure_storage()

    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"No se encontró {TEMPLATE_FILE}")

    server = ThreadingHTTPServer((args.host, args.port), AppHandler)
    print(f"Servidor iniciado en http://{args.host}:{args.port}")
    print("Presiona CTRL+C para detenerlo.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nApagando servidor...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
