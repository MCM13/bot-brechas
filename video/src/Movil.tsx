import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Icono } from "./iconos";
import { ajustar, ANCHO, COLOR, CONTENIDO, IZQUIERDA, MONO, SANS } from "./tema";
import type { Notificacion } from "./tipos";

const IMPACTO = 7; // fotograma en el que la notificación llega a su sitio
const ALTO_TITULAR = 250;
const ANCHO_MOVIL = 620;
const RELLENO = 36;
const CANAL = { sms: "SMS", correo: "CORREO", llamada: "LLAMADA" };
const LIMITE = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** Sacudida que se apaga sola, como la vibración de un móvil. */
const vibracion = (fotograma: number) =>
  fotograma < 0 ? 0 : 16 * Math.exp(-fotograma / 5) * Math.sin(fotograma * 2.2);

const Titular = ({ texto }: { texto: string }) => {
  const { fontSize, lines } = ajustar({ texto: texto.toUpperCase(), alto: ALTO_TITULAR, maximo: 160, interlinea: 1 });
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        width: ANCHO,
        height: ALTO_TITULAR,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        textAlign: "center",
        whiteSpace: "nowrap",
        fontFamily: SANS,
        fontWeight: 700,
        fontSize,
        lineHeight: 1,
        letterSpacing: -1,
        color: COLOR.texto,
      }}
    >
      {lines.map((linea, i) => (
        <div key={i}>{linea}</div>
      ))}
    </div>
  );
};

/** Móvil visto de frente. La parte de abajo se funde con el fondo, detrás de los subtítulos. */
const Carcasa = () => (
  <div
    style={{
      position: "absolute",
      left: (ANCHO - ANCHO_MOVIL) / 2,
      width: ANCHO_MOVIL,
      height: 1060,
      boxSizing: "border-box",
      border: `12px solid ${COLOR.secundario}`,
      borderRadius: 84,
      backgroundColor: COLOR.tarjeta,
      maskImage: "linear-gradient(to bottom, black 70%, transparent 98%)",
      textAlign: "center",
      fontFamily: SANS,
      fontWeight: 500,
      fontSize: 130,
      lineHeight: 1,
      color: COLOR.secundario,
    }}
  >
    <div style={{ width: 150, height: 34, borderRadius: 17, backgroundColor: COLOR.fondo, margin: "22px auto 14px" }} />
    9:41
  </div>
);

/** La etiqueta va unida a la notificación, para que nunca se vea una sin la otra. */
const Aviso = ({ tipo, remitente, mensaje }: Notificacion) => {
  const texto = tipo === "llamada" ? `«${mensaje}»` : mensaje;
  const { fontSize, lines } = ajustar({
    texto,
    alto: 230,
    maximo: 60,
    ancho: ANCHO - RELLENO * 2 - 8,
    interlinea: 1.15,
  });
  return (
    <>
      <div
        style={{
          position: "relative",
          zIndex: 1,
          width: "fit-content",
          margin: "0 auto -20px",
          padding: "16px 32px",
          borderRadius: 18,
          backgroundColor: COLOR.ambar,
          color: COLOR.fondo,
          fontFamily: MONO,
          fontWeight: 700,
          fontSize: 60,
          lineHeight: 1.15,
          whiteSpace: "nowrap",
        }}
      >
        EJEMPLO DE ESTAFA
      </div>
      <div
        style={{
          padding: `${RELLENO + 14}px ${RELLENO}px ${RELLENO}px`,
          borderRadius: 40,
          backgroundColor: COLOR.texto,
          color: COLOR.fondo,
          boxShadow: "0 30px 80px rgba(0, 0, 0, 0.6)",
          fontFamily: SANS,
          fontWeight: 700,
          lineHeight: 1.15,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 24, marginBottom: 22 }}>
          <div style={{ display: "flex", padding: 12, borderRadius: 24, backgroundColor: COLOR.fondo }}>
            <Icono texto={tipo} color={COLOR.texto} />
          </div>
          <div>
            <div style={{ fontFamily: MONO, fontWeight: 500, fontSize: 34 }}>{CANAL[tipo]} · ahora</div>
            <div style={{ fontSize: 54, whiteSpace: "nowrap" }}>{remitente}</div>
          </div>
        </div>
        <div style={{ fontSize }}>
          {lines.map((linea, i) => (
            <div key={i}>{linea}</div>
          ))}
        </div>
      </div>
    </>
  );
};

/** Arranque del vídeo: un móvil recibe una estafa de ejemplo. Todo se ve ya en el fotograma 0. */
export const Movil = ({ notificacion, titular }: { notificacion: Notificacion; titular: string }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const zoom = spring({ frame, fps, from: 0.86, to: 1, config: { damping: 14, stiffness: 160 } });
  const caida = interpolate(frame, [0, IMPACTO], [-190, 0], { ...LIMITE, easing: (t) => t * t });
  const destello = interpolate(frame, [IMPACTO - 1, IMPACTO + 1, IMPACTO + 14], [0, 0.4, 0], LIMITE);
  const sacudida = vibracion(frame - IMPACTO);

  return (
    <>
      <div
        style={{
          position: "absolute",
          // La escena ocupa solo la zona de contenido; el destello cubre toda la pantalla.
          left: -IZQUIERDA - 60,
          top: -CONTENIDO.arriba - 60,
          width: 1200,
          height: 2040,
          opacity: destello,
          background: `radial-gradient(circle at 50% 45%, ${COLOR.acento}, transparent 70%)`,
        }}
      />
      <Titular texto={titular} />
      <div
        style={{
          position: "absolute",
          top: ALTO_TITULAR + 40,
          width: ANCHO,
          height: 1060,
          transformOrigin: "50% 35%",
          transform: `translateX(${sacudida}px) rotate(${sacudida / 12}deg) scale(${zoom})`,
        }}
      >
        <Carcasa />
        <div style={{ position: "absolute", top: 250, width: ANCHO, transform: `translateY(${caida}px)` }}>
          <Aviso {...notificacion} />
        </div>
      </div>
    </>
  );
};
