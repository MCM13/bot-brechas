import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { COLOR } from "./tema";

const CELDA = 108;
const VELOCIDAD = 14; // píxeles por segundo

/** Cuadrícula tenue que se desplaza despacio, para que la imagen nunca esté quieta. */
export const Fondo = () => {
  const { fps } = useVideoConfig();
  const avance = ((useCurrentFrame() / fps) * VELOCIDAD) % CELDA;
  const linea = `${COLOR.borde} 0 2px, transparent 2px`;
  return (
    <AbsoluteFill style={{ backgroundColor: COLOR.fondo, overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          inset: -CELDA,
          opacity: 0.5,
          backgroundImage: `linear-gradient(to right, ${linea}), linear-gradient(to bottom, ${linea})`,
          backgroundSize: `${CELDA}px ${CELDA}px`,
          transform: `translate(${avance / 2}px, ${avance}px)`,
        }}
      />
    </AbsoluteFill>
  );
};
