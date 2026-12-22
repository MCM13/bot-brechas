import { loadFont } from "@remotion/fonts";
import { fitTextOnNLines } from "@remotion/layout-utils";
import { staticFile } from "remotion";

export const COLOR = {
  fondo: "#0B0D10",
  texto: "#F2F4F6",
  secundario: "#9AA3AD",
  acento: "#FF4D4D",
  ambar: "#FFB020",
  verde: "#3DDC97",
  tarjeta: "#161A1F",
  borde: "#262C33",
};

export const SANS = "Space Grotesk";
export const MONO = "JetBrains Mono";

// Zona segura: TikTok tapa los 320 px de abajo y los 144 px de la derecha.
export const IZQUIERDA = 72;
export const ANCHO = 1080 - IZQUIERDA - 144;

// Reparto vertical: cabecera, contenido y subtítulos. Los subtítulos acaban antes de 1600 (zona segura).
export const CONTENIDO = { arriba: 250, alto: 980 };
export const CENTRO_SUBTITULOS = 1370;

const fuente = (family: string, archivo: string, weight: string) =>
  loadFont({ family, weight, url: staticFile(`fonts/${archivo}-latin-${weight}-normal.woff2`) });

export const fuentesListas = Promise.all([
  fuente(SANS, "space-grotesk", "500"),
  fuente(SANS, "space-grotesk", "700"),
  fuente(MONO, "jetbrains-mono", "500"),
  fuente(MONO, "jetbrains-mono", "700"),
]);

type Ajuste = {
  texto: string;
  alto: number;
  maximo: number;
  ancho?: number;
  interlinea?: number;
  peso?: number;
  familia?: string;
};

/** Busca el tamaño de letra más grande con el que el texto cabe en la caja. */
export const ajustar = ({
  texto,
  alto,
  maximo,
  ancho = ANCHO,
  interlinea = 1.05,
  peso = 700,
  familia = SANS,
}: Ajuste) => {
  let mejor = { fontSize: 0, lines: [texto] };
  for (let maxLines = 1; maxLines <= 7; maxLines++) {
    const { fontSize, lines } = fitTextOnNLines({
      text: texto,
      maxLines,
      maxBoxWidth: ancho,
      fontFamily: familia,
      fontWeight: peso,
      maxFontSize: maximo,
    });
    const cabe = Math.min(fontSize, alto / (lines.length * interlinea));
    if (cabe > mejor.fontSize) {
      mejor = { fontSize: Math.floor(cabe), lines };
    }
  }
  return mejor;
};
