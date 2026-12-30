// Datos que montaje.py pasa al vídeo. Todos los tiempos van en segundos desde el inicio.
export type Palabra = { texto: string; inicio: number; fin: number };
export type Consejo = { texto: string; segundo: number };

export type Notificacion = { tipo: "sms" | "correo" | "llamada"; remitente: string; mensaje: string };

export type ClipProps = {
  audio: string | null;
  duracion: number;
  escenas: { gancho: number; paso: number; hacer: number; cierre: number };
  // Los guiones antiguos no llevan notificación: el vídeo empieza en el gancho.
  notificacion: Notificacion | null;
  gancho_corto: string;
  etiqueta: string;
  fuente: string;
  // Solo en noticias. Se muestra si no hay datos afectados.
  no_afectado: string[];
  gancho: string;
  empresa: string;
  como_entraron: string;
  sin_confirmar: boolean;
  datos: string[];
  consejos: Consejo[];
  subtitulos: Palabra[][];
};
