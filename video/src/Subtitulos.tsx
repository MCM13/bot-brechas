import { measureText } from "@remotion/layout-utils";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { ANCHO, COLOR, FIN_SEGURO, IZQUIERDA, SANS } from "./tema";
import type { Palabra } from "./tipos";

const TAMANO = 62;
const MARGEN = 30;

export const Subtitulos = ({ bloques }: { bloques: Palabra[][] }) => {
  const { fps } = useVideoConfig();
  const segundo = useCurrentFrame() / fps;

  // Último bloque que ya ha empezado; se quita si hay una pausa larga.
  const bloque = bloques.filter((palabras) => palabras[0].inicio <= segundo).at(-1);
  if (!bloque || segundo > bloque[bloque.length - 1].fin + 0.6) {
    return null;
  }

  const { width } = measureText({
    text: bloque.map((palabra) => palabra.texto).join(" "),
    fontFamily: SANS,
    fontSize: TAMANO,
    fontWeight: 700,
  });
  const fontSize = Math.min(TAMANO, (TAMANO * (ANCHO - MARGEN * 2)) / width);

  return (
    <div
      style={{
        position: "absolute",
        left: IZQUIERDA,
        width: ANCHO,
        bottom: 1920 - FIN_SEGURO + 40,
        display: "flex",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          backgroundColor: COLOR.texto,
          color: COLOR.fondo,
          borderRadius: 18,
          padding: `16px ${MARGEN - 2}px`,
          fontFamily: SANS,
          fontWeight: 700,
          fontSize,
          lineHeight: 1.15,
          whiteSpace: "pre",
        }}
      >
        {bloque.map((palabra, i) => (
          <span key={i} style={{ opacity: palabra.inicio <= segundo ? 1 : 0.35 }}>
            {i > 0 ? " " : ""}
            {palabra.texto}
          </span>
        ))}
      </div>
    </div>
  );
};
