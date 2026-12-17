# modelo-nfl

Estima cuántas yardas de pase tendrá cada quarterback titular y qué tan probable es que supere una línea. Guarda las líneas de tu casa para medir si el modelo le gana al mercado. El modelo está en Python y la página en TypeScript.

Es una herramienta de análisis: no se conecta a ninguna casa ni hace apuestas.

## Instalar (Windows, PowerShell)

Requiere Python 3.11 o superior.

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Usar

```powershell
.venv\Scripts\python -m modelo.actualizar   # datos, pronósticos y resultados
.venv\Scripts\python -m modelo.servidor     # abre la página en el navegador
```

La página funciona en http://127.0.0.1:8765 y solo se ve desde tu computadora. También tiene el botón **Actualizar datos**. Para cerrarla, presiona Ctrl+C en PowerShell.

### Rutina de cada semana

1. Actualiza los datos. Los resultados suelen publicarse al día siguiente del partido.
2. En **Jornada**, abre un QB y guarda la línea y los dos momios de tu casa.
3. Si puedes, guarda la misma línea otra vez cerca del inicio, para ver si se movió.
4. En **Registro**, revisa cómo va el modelo contra el mercado.

Guarda todos los QB que puedas, no solo los que te gusten. Si eliges, el resultado mide tu selección y no al modelo.

### Cómo se mide

- El pronóstico queda congelado al guardar y solo se acepta antes del inicio.
- Cuenta la primera captura de cada QB, partido y casa. Las demás solo miden movimiento.
- **Quién atina más** compara el error de las probabilidades (Brier) del modelo con el del mercado sin el margen de la casa.
- **Apuestas en papel** simula 1 unidad al lado donde el modelo supera las tablas.
- Si el QB no lanzó pases, la línea se anula.

Con menos de 200 líneas cerradas, el resultado puede ser suerte.

### Sin la página

```powershell
.venv\Scripts\python -m modelo.pronosticar
.venv\Scripts\python -m modelo.pronosticar --jugador "Brock Purdy" --linea 267.5 --momio -112
.venv\Scripts\python -m modelo.registro agregar --jugador "Brock Purdy" --linea 263.5 --mas -112 --menos -112
.venv\Scripts\python -m modelo.registro ver
.venv\Scripts\python -m modelo.evaluar
.venv\Scripts\python -m pytest
```

### Cambiar la página

La versión lista está en `web/publico`, así que Node solo hace falta para modificarla:

```powershell
cd web
npm install
npm run construir
```

## Resultados al 17 de diciembre de 2026

2,074 partidos de prueba (2023 a 2026). Cada temporada se pronostica entrenando solo con las anteriores.

| Modelo | Qué usa | Error medio | Brier |
|---|---|---|---|
| liga | Promedio de la liga | 61.4 yds | 0.2281 |
| base | Últimos 8 partidos del QB, acercados a la liga | 59.9 yds | 0.2206 |
| lineal | Base + rival, línea, total, localía y techo | 58.0 yds | 0.2122 |

En ambas medidas, menos es mejor. Las probabilidades del modelo lineal están bien calibradas: cuando dijo 45%, ocurrió 45%; cuando dijo 74%, ocurrió 74%.

## Límites

- No se ha comparado con líneas históricas de yardas de pase, así que no hay evidencia de que gane dinero.
- No conoce lesiones, receptores ausentes ni clima.
- Usa el spread y el total de cierre. Si pronosticas días antes, esas líneas aún pueden moverse.
- La prueba usa al QB que sí inició el partido. Antes del juego, confirma al titular.

## Tarea diaria en GitHub

`.github/workflows/diario.yml` corre todos los días a las 06:17 de Ciudad de México: ejecuta las pruebas, baja datos, pronostica y guarda el resultado en `pronosticos/`. También se puede correr a mano en **Actions > Pronósticos diarios > Run workflow**.

Como la tarea agrega commits, haz `git pull` antes de subir cambios. Tu registro de líneas no se sube, así que los resultados de **Registro** se siguen actualizando en tu computadora.

## Carpetas

- `modelo/`: datos, modelos, registro y servidor
- `web/`: código TypeScript en `src` y página lista en `publico`
- `contratos/`: tipos que comparten Python y la web
- `pruebas/`: incluye una que verifica que no se usen datos del futuro
- `datos/`: se genera al correr; no se sube a Git
- `registro/lineas.db`: tus líneas. No se suben a Git y **no se pueden regenerar: respalda el archivo.**
