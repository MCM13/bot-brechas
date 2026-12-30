import { Audio } from "@remotion/media";
import { type CSSProperties, type ReactNode, useEffect, useState } from "react";
import {
  AbsoluteFill,
  interpolate,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useDelayRender,
  useVideoConfig,
} from "remotion";
import { Fondo } from "./Fondo";
import { Icono } from "./iconos";
import { Movil } from "./Movil";
import { Subtitulos } from "./Subtitulos";
import { ajustar, ANCHO, COLOR, CONTENIDO, fuentesListas, IZQUIERDA, MONO, SANS } from "./tema";
import type { ClipProps } from "./tipos";

const ESCALON = 9; // fotogramas entre tarjeta y tarjeta (0,3 s)

/** Entrada suave: sube un poco mientras aparece. `desde` va en fotogramas de la escena. */
const Entrada = ({ desde = 0, style, children }: { desde?: number; style?: CSSProperties; children: ReactNode }) => {
  const { fps } = useVideoConfig();
  const avance = spring({
    frame: useCurrentFrame() - desde,
    fps,
    config: { damping: 200 },
    durationInFrames: 12,
  });
  return (
    <div style={{ opacity: avance, transform: `translateY(${(1 - avance) * 32}px)`, ...style }}>{children}</div>
  );
};

/** Caja del contenido, con un zoom lento. Acaba en tamaño 1 para no salirse de la zona segura. */
const Escena = ({ duracion, children }: { duracion: number; children: ReactNode }) => (
  <div
    style={{
      position: "absolute",
      left: IZQUIERDA,
      width: ANCHO,
      top: CONTENIDO.arriba,
      height: CONTENIDO.alto,
      display: "flex",
      flexDirection: "column",
      justifyContent: "center",
      transform: `scale(${interpolate(useCurrentFrame(), [0, duracion], [0.955, 1])})`,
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
      fontSize: 40,
      letterSpacing: 1,
      color,
      backgroundColor: COLOR.fondo,
      border: `3px solid ${color}`,
      borderRadius: 14,
      padding: "12px 24px",
    }}
  >
    {children}
  </span>
);

const Lineas = ({ lines }: { lines: string[] }) => lines.map((linea, i) => <div key={i}>{linea}</div>);

const TARJETA: CSSProperties = {
  flex: 1,
  display: "flex",
  alignItems: "center",
  backgroundColor: COLOR.tarjeta,
  border: `3px solid ${COLOR.borde}`,
  borderRadius: 26,
  fontFamily: SANS,
  fontWeight: 700,
  color: COLOR.texto,
};

const Cabecera = () => (
  <div
    style={{
      position: "absolute",
      left: IZQUIERDA,
      top: 150,
      display: "flex",
      alignItems: "center",
      gap: 18,
      fontFamily: MONO,
      fontWeight: 700,
      fontSize: 40,
      letterSpacing: 4,
      color: COLOR.texto,
    }}
  >
    <div style={{ width: 24, height: 24, borderRadius: 12, backgroundColor: COLOR.acento }} />
    BRECHAZO
  </div>
);

/** Sin animación de entrada: el primer fotograma ya lleva el gancho completo, y sirve de portada. */
const Gancho = ({ texto, etiqueta }: { texto: string; etiqueta: string }) => {
  const { fontSize, lines } = ajustar({ texto: texto.toUpperCase(), alto: 850, maximo: 200, interlinea: 1 });
  const total = lines.join(" ").split(" ").length;
  const primeraEnAcento = total - (total <= 4 ? 1 : total <= 7 ? 2 : 3);
  let indice = 0;

  return (
    <>
      <div style={{ marginBottom: 44 }}>
        <Etiqueta color={COLOR.acento}>{etiqueta}</Etiqueta>
      </div>
      <div style={{ fontFamily: SANS, fontWeight: 700, fontSize, lineHeight: 1, letterSpacing: -1, color: COLOR.texto }}>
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
      </div>
    </>
  );
};

const QueHaPasado = ({ clip }: { clip: ClipProps }) => {
  // Si no hay datos afectados, las tarjetas dicen, en verde, lo que la empresa da por no afectado.
  const aSalvo = clip.datos.length === 0 && clip.no_afectado.length > 0;
  const tarjetas = aSalvo ? clip.no_afectado : clip.datos;
  const empresa = ajustar({ texto: clip.empresa, alto: aSalvo ? 170 : 220, maximo: 170 });
  const entrada = ajustar({
    texto: clip.como_entraron,
    alto: aSalvo ? 180 : 230,
    maximo: 54,
    interlinea: 1.25,
    peso: 500,
  });
  const fuente = ajustar({ texto: `Fuente: ${clip.fuente}`, alto: 50, maximo: 36, familia: MONO, peso: 500 });

  return (
    <>
      {clip.sin_confirmar ? (
        <Entrada style={{ marginBottom: 22 }}>
          <Etiqueta color={COLOR.ambar}>ALCANCE: SIN CONFIRMAR</Etiqueta>
        </Entrada>
      ) : null}
      <Entrada
        style={{ fontFamily: SANS, fontWeight: 700, fontSize: empresa.fontSize, lineHeight: 1.05, color: COLOR.texto }}
      >
        <Lineas lines={empresa.lines} />
      </Entrada>
      <Entrada
        desde={3}
        style={{
          marginTop: 14,
          fontFamily: SANS,
          fontWeight: 500,
          fontSize: entrada.fontSize,
          lineHeight: 1.25,
          color: COLOR.secundario,
        }}
      >
        <Lineas lines={entrada.lines} />
      </Entrada>
      {aSalvo ? (
        <Entrada desde={5} style={{ marginTop: 28 }}>
          <Etiqueta color={COLOR.verde}>NO AFECTADO, SEGÚN LA EMPRESA</Etiqueta>
        </Entrada>
      ) : null}
      <div
        style={{
          flex: 1,
          maxHeight: tarjetas.length * 200,
          margin: `${aSalvo ? 22 : 32}px 0 24px`,
          display: "flex",
          flexDirection: "column",
          gap: 18,
        }}
      >
        {tarjetas.map((dato, i) => (
          <Entrada
            key={i}
            desde={6 + i * ESCALON}
            style={{
              ...TARJETA,
              gap: 30,
              padding: "0 34px",
              fontSize: ajustar({ texto: dato, alto: 80, maximo: 64, ancho: ANCHO - 190 }).fontSize,
            }}
          >
            <Icono texto={aSalvo ? "ok" : dato} color={aSalvo ? COLOR.verde : COLOR.acento} />
            {dato}
          </Entrada>
        ))}
      </div>
      <Entrada
        desde={6}
        style={{ fontFamily: MONO, fontWeight: 500, fontSize: fuente.fontSize, color: COLOR.secundario }}
      >
        <Lineas lines={fuente.lines} />
      </Entrada>
    </>
  );
};

const QueHacer = ({ clip }: { clip: ClipProps }) => {
  const { fps } = useVideoConfig();
  const segundo = clip.escenas.hacer + useCurrentFrame() / fps;
  const actual = clip.consejos.filter((consejo) => consejo.segundo <= segundo).length - 1;

  return (
    <>
      <Entrada
        style={{
          fontFamily: SANS,
          fontWeight: 700,
          fontSize: ajustar({ texto: "HAZ ESTO HOY", alto: 160, maximo: 150 }).fontSize,
          lineHeight: 1.05,
          color: COLOR.texto,
        }}
      >
        HAZ ESTO HOY
      </Entrada>
      <div style={{ flex: 1, marginTop: 32, display: "flex", flexDirection: "column", gap: 22 }}>
        {clip.consejos.map((consejo, i) => {
          const { fontSize, lines } = ajustar({
            texto: consejo.texto,
            alto: 236,
            maximo: 66,
            ancho: ANCHO - 230,
            interlinea: 1.15,
          });
          return (
            <Entrada
              key={i}
              desde={3 + i * ESCALON}
              // El borde verde marca el consejo del que habla la voz.
              style={{ ...TARJETA, gap: 32, padding: "0 32px", borderColor: i === actual ? COLOR.verde : COLOR.borde }}
            >
              <div
                style={{
                  flexShrink: 0,
                  width: 108,
                  height: 108,
                  borderRadius: 24,
                  backgroundColor: COLOR.verde,
                  color: COLOR.fondo,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontFamily: MONO,
                  fontSize: 66,
                }}
              >
                {i + 1}
              </div>
              <div style={{ fontSize, lineHeight: 1.15 }}>
                <Lineas lines={lines} />
              </div>
            </Entrada>
          );
        })}
      </div>
    </>
  );
};

const Cierre = () => (
  <>
    <Entrada
      style={{
        fontFamily: SANS,
        fontWeight: 700,
        fontSize: ajustar({ texto: "BRECHAZO", alto: 260, maximo: 240 }).fontSize,
        lineHeight: 1.05,
        color: COLOR.texto,
      }}
    >
      BRECHA<span style={{ color: COLOR.acento }}>ZO</span>
    </Entrada>
    <Entrada desde={4} style={{ marginTop: 20, fontFamily: MONO, fontWeight: 500, fontSize: 80, color: COLOR.secundario }}>
      @brechazo_es
    </Entrada>
    <Entrada
      desde={8}
      style={{
        marginTop: 90,
        padding: "44px 0",
        textAlign: "center",
        backgroundColor: COLOR.acento,
        color: COLOR.fondo,
        borderRadius: 32,
        fontFamily: SANS,
        fontWeight: 700,
        fontSize: 100,
        lineHeight: 1.1,
      }}
    >
      Sígueme
    </Entrada>
  </>
);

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
  const inicios = [gancho, paso, hacer, cierre];
  const escenas = [
    <Gancho texto={clip.gancho} etiqueta={clip.etiqueta} />,
    <QueHaPasado clip={clip} />,
    <QueHacer clip={clip} />,
    <Cierre />,
  ];
  if (clip.notificacion) {
    inicios.unshift(0);
    escenas.unshift(<Movil notificacion={clip.notificacion} titular={clip.gancho_corto} />);
  }
  const cortes = inicios.map((segundo) => Math.round(segundo * fps)).concat(durationInFrames);

  return (
    <AbsoluteFill>
      <Fondo />
      {clip.audio ? <Audio src={staticFile(clip.audio)} /> : null}
      {listo ? (
        <>
          {escenas.map((escena, i) => {
            const duracion = cortes[i + 1] - cortes[i];
            return (
              <Sequence key={i} from={cortes[i]} durationInFrames={duracion}>
                <Escena duracion={duracion}>{escena}</Escena>
              </Sequence>
            );
          })}
          <Cabecera />
          <Subtitulos bloques={clip.subtitulos} />
        </>
      ) : null}
    </AbsoluteFill>
  );
};
