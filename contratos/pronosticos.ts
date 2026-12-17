/** Forma de datos/salida/pronosticos.json. Python lo escribe y la web lo lee. */
export interface ProbLinea {
  linea: number;
  /** De 0 a 1: probabilidad de superar la línea. */
  prob: number;
}

export interface Pronostico {
  partidoId: string;
  /** AAAA-MM-DD */
  fecha: string;
  /** Inicio del partido, ISO 8601 en UTC. Desde ahí ya no se guardan líneas. */
  inicio: string;
  qbId: string;
  qb: string;
  equipo: string;
  rival: string;
  local: boolean;
  /** Titularidades previas desde 2018; con pocas, el pronóstico pesa más a la liga. */
  partidosPrevios: number;
  yardasEsperadas: number;
  /** Rango donde debería caer 80% de las veces. */
  rango80: [number, number];
  mediana: number;
  probMasDe: ProbLinea[];
}

export interface ArchivoPronosticos {
  version: 2;
  /** Fecha y hora ISO 8601 en UTC. */
  generado: string;
  modelo: "liga" | "base" | "lineal";
  temporada: number;
  semana: number;
  pronosticos: Pronostico[];
}
