import type { ArchivoPronosticos } from "./pronosticos";

/** Respuestas de la API local (modelo/servidor.py). Las probabilidades van de 0 a 1. */

export type Lado = "mas" | "menos";

/** GET /api/jornada */
export type Jornada = ArchivoPronosticos;

/** GET /api/calculo */
export interface Calculo {
  probMas: number;
  probMenos: number;
  /** Porcentaje de aciertos necesario para salir tablas. */
  tablasMas: number;
  tablasMenos: number;
  /** Probabilidad del mercado de "Más de", ya sin el margen de la casa. */
  mercadoMas: number;
  /** Margen de la casa sumando ambos lados. */
  margen: number;
  /** Lado donde el modelo supera las tablas, si existe. */
  lado: Lado | null;
}

/** POST /api/lineas */
export interface NuevaLinea {
  partidoId: string;
  qbId: string;
  casa: string;
  linea: number;
  momioMas: number;
  momioMenos: number;
}

export interface LineaGuardada extends NuevaLinea {
  id: number;
  capturada: string;
  temporada: number;
  semana: number;
  inicio: string;
  qb: string;
  equipo: string;
  rival: string;
  yardasEsperadas: number;
  probMas: number;
  lado: Lado | null;
  /** La primera captura de cada QB, partido y casa es la que se evalúa. */
  primera: boolean;
  estado: "pendiente" | "cerrada" | "anulada";
  yardas: number | null;
}

export interface Resumen {
  cerradas: number;
  meta: number;
  /** Error de las probabilidades (Brier): menos es mejor. */
  brierModelo: number | null;
  brierMercado: number | null;
  /** Apostando en papel 1 unidad al lado que prefirió el modelo. */
  simuladas: { total: number; ganadas: number; unidades: number };
  /** Yardas que la línea se movió hacia el lado del modelo tras la primera captura. */
  movimiento: { total: number; yardas: number | null };
}

/** GET /api/registro */
export interface Registro {
  resumen: Resumen;
  lineas: LineaGuardada[];
}

export interface ErrorApi {
  error: string;
}
