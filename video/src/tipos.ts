// Datos que montaje.py pasa al vídeo. Todos los tiempos van en segundos desde el inicio.
export type Palabra = { texto: string; inicio: number; fin: number };
export type Elemento = { texto: string; segundo: number };

export type ClipProps = {
  audio: string | null;
  duracion: number;
  escenas: { gancho: number; paso: number; hacer: number; cierre: number };
  gancho: string;
  empresa: string;
  como_entraron: string;
  sin_confirmar: boolean;
  datos: Elemento[];
  consejos: Elemento[];
  subtitulos: Palabra[][];
};
