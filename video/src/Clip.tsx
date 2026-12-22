import { Audio } from "@remotion/media";
import { type CSSProperties, type ReactNode, useEffect, useState } from "react";
import {
  AbsoluteFill,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useDelayRender,
  useVideoConfig,
} from "remotion";
import { Icono } from "./iconos";
import { Subtitulos } from "./Subtitulos";
import { ajustar, ANCHO, COLOR, fuentesListas, IZQUIERDA, MONO, SANS } from "./tema";
import type { ClipProps } from "./tipos";

const ARRIBA = 270;

/** Entrada suave: sube un poco mientras aparece. `desde` va en fotogramas de la escena. */
const Entrada = ({
  desde = 0,
  siempreVisible = false,
  style,
  children,
}: {
  desde?: number;
  siempreVisible?: boolean;
  style?: CSSProperties;
  children: ReactNode;
}) => {
  const { fps } = useVideoConfig();
  const avance = spring({
    frame: useCurrentFrame() - desde,
    fps,
    config: { damping: 200 },
    durationInFrames: 14,
  });
  return (
    <div
      style={{
        opacity: siempreVisible ? 1 : avance,
        transform: `translateY(${(1 - avance) * 32}px)`,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

const Escena = ({ centrada = false, children }: { centrada?: boolean; children: ReactNode }) => (
  <div
    style={{
      position: "absolute",
      left: IZQUIERDA,
      width: ANCHO,
      top: ARRIBA,
      height: 1100,
      display: "flex",
      flexDirection: "column",
      justifyContent: centrada ? "center" : "flex-start",
    }}
  >
    {children}
  </div>
);

const Etiqueta = ({ color, children }: { color: string; children: ReactNode }) => (
  <span
    style={{
      display: "inline-block",
      fontFamily: MONO,
      fontWeight: 700,
      fontSize: 32,
      letterSpacing: 1,
      color,
      border: `3px solid ${color}`,
      borderRadius: 12,
      padding: "10px 20px",
    }}
  >
    {children}
  </span>
);

const Cabecera = () => (
  <div
    style={{
      position: "absolute",
      left: IZQUIERDA,
      top: 160,
      display: "flex",
      alignItems: "center",
      gap: 18,
      fontFamily: MONO,
      fontWeight: 700,
      fontSize: 36,
      letterSpacing: 4,
      color: COLOR.texto,
    }}
  >
    <div style={{ width: 22, height: 22, borderRadius: 11, backgroundColor: COLOR.acento }} />
    BRECHAZO
  </div>
);

const Gancho = ({ texto }: { texto: string }) => {
  const { fontSize, lines } = ajustar({ texto: texto.toUpperCase(), alto: 900, maximo: 170, interlinea: 1 });
  const total = lines.join(" ").split(" ").length;
  const primeraEnAcento = total - (total <= 4 ? 1 : total <= 7 ? 2 : 3);
  let indice = 0;

  // Sin fundido: el primer fotograma es la portada del vídeo y no puede salir vacío.
  return (
    <Escena centrada>
      <Entrada siempreVisible style={{ marginBottom: 44 }}>
        <Etiqueta color={COLOR.acento}>NUEVA BRECHA · ESPAÑA</Etiqueta>
      </Entrada>
      <Entrada
        siempreVisible
        style={{ fontFamily: SANS, fontWeight: 700, fontSize, lineHeight: 1, letterSpacing: -1, color: COLOR.texto }}
      >
        {lines.map((linea, i) => (
          <div key={i} style={{ whiteSpace: "nowrap" }}>
            {linea.split(" ").map((palabra, j) => (
              <span key={j} style={{ color: indice++ >= primeraEnAcento ? COLOR.acento : undefined }}>
                {j > 0 ? " " : ""}
                {palabra}
              </span>
            ))}
          </div>
        ))}
      </Entrada>
    </Escena>
  );
};

const QueHaPasado = ({ clip }: { clip: ClipProps }) => {
  const { fps } = useVideoConfig();
  const empresa = ajustar({ texto: clip.empresa, alto: 230, maximo: 150 });
  const entrada = ajustar({ texto: clip.como_entraron, alto: 180, maximo: 48, interlinea: 1.25, peso: 500 });

  return (
    <Escena>
      {clip.sin_confirmar ? (
        <Entrada style={{ marginBottom: 32 }}>
          <Etiqueta color={COLOR.ambar}>ALCANCE: SIN CONFIRMAR</Etiqueta>
        </Entrada>
      ) : null}
      <Entrada
        desde={3}
        style={{ fontFamily: SANS, fontWeight: 700, fontSize: empresa.fontSize, lineHeight: 1.05, color: COLOR.texto }}
      >
        {empresa.lines.map((linea, i) => (
          <div key={i}>{linea}</div>
        ))}
      </Entrada>
      <Entrada
        desde={7}
        style={{
          marginTop: 24,
          fontFamily: SANS,
          fontWeight: 500,
          fontSize: entrada.fontSize,
          lineHeight: 1.25,
          color: COLOR.secundario,
        }}
      >
        {entrada.lines.map((linea, i) => (
          <div key={i}>{linea}</div>
        ))}
      </Entrada>
      <div style={{ marginTop: 40, display: "flex", flexDirection: "column", gap: 18 }}>
        {clip.datos.map((dato, i) => (
          <Entrada
            key={i}
            desde={Math.round((dato.segundo - clip.escenas.paso) * fps)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 28,
              height: 116,
              padding: "0 32px",
              backgroundColor: COLOR.tarjeta,
              border: `2px solid ${COLOR.borde}`,
              borderRadius: 22,
              fontFamily: SANS,
              fontWeight: 700,
              fontSize: ajustar({ texto: dato.texto, alto: 60, maximo: 48, ancho: ANCHO - 160 }).fontSize,
              color: COLOR.texto,
            }}
          >
            <Icono texto={dato.texto} color={COLOR.acento} />
            {dato.texto}
          </Entrada>
        ))}
      </div>
      <Entrada
        desde={11}
        style={{ marginTop: 32, fontFamily: MONO, fontWeight: 500, fontSize: 30, color: COLOR.secundario }}
      >
        Fuente: brechas.es
      </Entrada>
    </Escena>
  );
};

const QueHacer = ({ clip }: { clip: ClipProps }) => {
  const { fps } = useVideoConfig();
  return (
    <Escena>
      <Entrada style={{ fontFamily: SANS, fontWeight: 700, fontSize: 116, lineHeight: 1.05, color: COLOR.texto }}>
        HAZ ESTO HOY
      </Entrada>
      <div style={{ marginTop: 56, display: "flex", flexDirection: "column", gap: 26 }}>
        {clip.consejos.map((consejo, i) => {
          const { fontSize, lines } = ajustar({
            texto: consejo.texto,
            alto: 170,
            maximo: 52,
            ancho: ANCHO - 210,
            interlinea: 1.2,
          });
          return (
            <Entrada
              key={i}
              desde={Math.round((consejo.segundo - clip.escenas.hacer) * fps)}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 32,
                padding: "34px 32px",
                backgroundColor: COLOR.tarjeta,
                border: `2px solid ${COLOR.borde}`,
                borderRadius: 22,
              }}
            >
              <div
                style={{
                  flexShrink: 0,
                  width: 88,
                  height: 88,
                  borderRadius: 20,
                  backgroundColor: COLOR.verde,
                  color: COLOR.fondo,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontFamily: MONO,
                  fontWeight: 700,
                  fontSize: 52,
                }}
              >
                {i + 1}
              </div>
              <div style={{ fontFamily: SANS, fontWeight: 700, fontSize, lineHeight: 1.2, color: COLOR.texto }}>
                {lines.map((linea, j) => (
                  <div key={j}>{linea}</div>
                ))}
              </div>
            </Entrada>
          );
        })}
      </div>
    </Escena>
  );
};

const Cierre = () => {
  const { fontSize } = ajustar({ texto: "BRECHAZO", alto: 240, maximo: 230 });
  return (
    <Escena centrada>
      <Entrada style={{ fontFamily: SANS, fontWeight: 700, fontSize, lineHeight: 1.05, color: COLOR.texto }}>
        BRECHA<span style={{ color: COLOR.acento }}>ZO</span>
      </Entrada>
      <Entrada
        desde={5}
        style={{ marginTop: 16, fontFamily: MONO, fontWeight: 500, fontSize: 48, color: COLOR.secundario }}
      >
        @brechazo.es
      </Entrada>
      <Entrada desde={10} style={{ marginTop: 64 }}>
        <span
          style={{
            display: "inline-block",
            backgroundColor: COLOR.acento,
            color: COLOR.fondo,
            borderRadius: 24,
            padding: "26px 72px",
            fontFamily: SANS,
            fontWeight: 700,
            fontSize: 60,
          }}
        >
          Sígueme
        </span>
      </Entrada>
    </Escena>
  );
};

export const Clip = (clip: ClipProps) => {
  const { fps, durationInFrames } = useVideoConfig();
  const { delayRender, continueRender, cancelRender } = useDelayRender();
  const [espera] = useState(() => delayRender("Cargando fuentes"));
  const [listo, setListo] = useState(false);

  // Los textos se miden para ajustar su tamaño, así que hacen falta las fuentes cargadas.
  useEffect(() => {
    fuentesListas.then(() => setListo(true)).catch(cancelRender);
  }, [cancelRender]);
  useEffect(() => {
    if (listo) {
      continueRender(espera);
    }
  }, [listo, espera, continueRender]);

  const { gancho, paso, hacer, cierre } = clip.escenas;
  const cortes = [gancho, paso, hacer, cierre].map((segundo) => Math.round(segundo * fps)).concat(durationInFrames);
  const escenas = [
    <Gancho texto={clip.gancho} />,
    <QueHaPasado clip={clip} />,
    <QueHacer clip={clip} />,
    <Cierre />,
  ];

  return (
    <AbsoluteFill style={{ backgroundColor: COLOR.fondo }}>
      {clip.audio ? <Audio src={staticFile(clip.audio)} /> : null}
      {listo ? (
        <>
          {escenas.map((escena, i) => (
            <Sequence key={i} from={cortes[i]} durationInFrames={cortes[i + 1] - cortes[i]}>
              {escena}
            </Sequence>
          ))}
          <Cabecera />
          <Subtitulos bloques={clip.subtitulos} />
        </>
      ) : null}
    </AbsoluteFill>
  );
};
