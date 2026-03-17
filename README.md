# Registro de Horas Extra (LAN)

Aplicación web interna para registrar horas extra usando **solo Python estándar** en backend y **HTML/CSS/JavaScript + Bootstrap CDN** en frontend.

## Estructura

- `server.py`: servidor HTTP y API.
- `index.html`: interfaz web.
- `data/registros.json`: almacenamiento persistente de registros.

## Requisitos

- Python 3.9+ (recomendado 3.11 o superior).
- Sin dependencias externas.

## Ejecución rápida

```bash
python server.py
```

Servidor por defecto:

- Host: `0.0.0.0`
- Puerto: `12345`

## Cambiar host o puerto

```bash
python server.py --host 0.0.0.0 --port 12346
```

## Acceso LAN

Desde otra máquina en la misma red:

```
http://192.168.11.2:12345
```

Si cambias el puerto, reemplaza `12345`.

## Endpoints

- `GET /` → interfaz principal.
- `GET /api/registros` → lista de registros (JSON).
- `POST /api/registros` → guarda un registro (JSON).
- `DELETE /api/registros/{id}` → elimina un registro.
- `GET /api/export.csv` → exporta CSV.

## Ejemplo de payload JSON (POST)

```json
{
  "nombre": "Ana",
  "apellido": "Pérez",
  "horas": "2.5",
  "fecha": "2026-03-17",
  "motivo": "Cierre mensual"
}
```

## Windows (paso a paso)

1. Abrir **PowerShell** o **CMD** en la carpeta del proyecto.
2. Ejecutar:
   ```powershell
   python server.py
   ```
3. Abrir en el navegador local:
   ```
   http://127.0.0.1:12345
   ```
4. Para acceso desde LAN, usar:
   ```
   http://192.168.11.2:12345
   ```
5. Si no conecta desde otras máquinas, abrir el puerto en el Firewall de Windows.

## Notas de seguridad básica

- Solo expone rutas explícitas, sin listado de directorios.
- No ejecuta comandos del sistema.
- Sanitiza y valida campos antes de persistir.
