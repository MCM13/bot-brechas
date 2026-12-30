import { Composition, registerRoot } from "remotion";
import { Clip } from "./Clip";
import type { ClipProps } from "./tipos";

const FPS = 30;

// Datos de muestra para abrir el vídeo en Remotion Studio (npm run studio).
const EJEMPLO: ClipProps = {
  audio: null,
  duracion: 16,
  escenas: { gancho: 2, paso: 4, hacer: 9, cierre: 13 },
  notificacion: { tipo: "sms", remitente: "Tu tienda", mensaje: "Tu pedido está retenido. Paga 1,99 € para recibirlo hoy." },
  gancho_corto: "Ojo con este SMS",
  etiqueta: "NUEVA BRECHA · ESPAÑA",
  fuente: "brechas.es",
  no_afectado: [],
  gancho: "Tu contraseña repetida puede ponerte en riesgo",
  empresa: "Empresa de ejemplo",
  como_entraron: "Alguien accedió sin permiso a su tienda online.",
  sin_confirmar: true,
  datos: [
    "Contraseñas cifradas",
    "Direcciones",
    "Cuenta bancaria",
  ],
  consejos: [
    { texto: "Cambia tu contraseña", segundo: 9.500 },
    { texto: "Desconfía de los mensajes sobre pedidos", segundo: 10.500 },
    { texto: "Si dudas, llama al 017", segundo: 11.500 },
  ],
  subtitulos: [[{ texto: "Subtítulo", inicio: 0, fin: 1 }, { texto: "de ejemplo", inicio: 1, fin: 15 }]],
};

registerRoot(() => (
  <Composition
    id="Clip"
    component={Clip}
    width={1080}
    height={1920}
    fps={FPS}
    durationInFrames={FPS}
    defaultProps={EJEMPLO}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.ceil(props.duracion * FPS) })}
  />
));
