import { useCurrentFrame, useVideoConfig } from "remotion";
import { ANCHO, CENTRO_SUBTITULOS, COLOR, IZQUIERDA, SANS } from "./tema";
import type { Palabra } from "./tipos";

export const Subtitulos = ({ bloques }: { bloques: Palabra[][] }) => {
  const { fps } = useVideoConfig();
  const segundo = useCurrentFrame() / fps;

  // Último bloque que ya ha empezado; se quita si hay una pausa larga.
  const bloque = bloques.filter((palabras) => palabras[0].inicio <= segundo).at(-1);
  if (!bloque || segundo > bloque[bloque.length - 1].fin + 0.6) {
    return null;
  }
  const actual = bloque.filter((palabra) => palabra.inicio <= segundo).length - 1;

  return (
    <div
      style={{
        position: "absolute",
        left: IZQUIERDA,
        width: ANCHO,
        top: CENTRO_SUBTITULOS,
        transform: "translateY(-50%)",
        display: "flex",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          backgroundColor: COLOR.texto,
          color: COLOR.fondo,
          borderRadius: 24,
          padding: "14px 16px",
          fontFamily: SANS,
          fontWeight: 700,
          fontSize: 70,
          lineHeight: 1.15,
        }}
      >
        {bloque.map((palabra, i) => (
          // Texto oscuro sobre acento: se lee mejor que el acento sobre la caja clara.
          <span
            key={i}
            style={{
              padding: "2px 11px",
              borderRadius: 14,
              backgroundColor: i === actual ? COLOR.acento : "transparent",
            }}
          >
            {palabra.texto}
          </span>
        ))}
      </div>
    </div>
  );
};
