import type { ReactNode } from "react";

// Iconos dibujados aquí: los emojis se ven distintos en Windows y en GitHub.
const DIBUJOS: Record<string, ReactNode> = {
  identidad: (
    <>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <circle cx="8.5" cy="11" r="2" />
      <path d="M5.5 16c.6-1.6 1.6-2.3 3-2.3s2.400.7 3 2.300M14.500 10h4M14.500 14h4" />
    </>
  ),
  banco: <path d="M3 10 12 4l9 6ZM5 10v8M10 10v8M14 10v8M19 10v8M3 20h18" />,
  tarjeta: (
    <>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="M3 10h18M7 15h4" />
    </>
  ),
  dinero: (
    <>
      <rect x="2.500" y="6" width="19" height="12" rx="2" />
      <circle cx="12" cy="12" r="2.800" />
      <path d="M6 9.500v5M18 9.500v5" />
    </>
  ),
  salud: (
    <>
      <path d="M12 20s-8-4.900-8-10.800A4.300 4.300 0 0 1 12 7a4.300 4.300 0 0 1 8 2.200C20 15.100 12 20 12 20Z" />
      <path d="M12 9.800v5M9.500 12.300h5" />
    </>
  ),
  clave: (
    <>
      <circle cx="8" cy="12" r="4" />
      <path d="M12 12h9M18 12v3.500M15 12v2.500" />
    </>
  ),
  correo: (
    <>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3.500 7 8.500 6 8.500-6" />
    </>
  ),
  ok: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="m8 12.300 2.800 2.800 5.200-5.700" />
    </>
  ),
  sms: (
    <>
      <path d="M4 5h16v11h-9l-4 4v-4H4Z" />
      <path d="M8 9h8M8 12h5" />
    </>
  ),
  llamada: <path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2Z" />,
  telefono: (
    <>
      <rect x="7" y="3" width="10" height="18" rx="2" />
      <path d="M11 17.500h2" />
    </>
  ),
  direccion: (
    <>
      <path d="M12 21s-6.500-5.800-6.500-11a6.500 6.500 0 0 1 13 0c0 5.200-6.500 11-6.500 11Z" />
      <circle cx="12" cy="10" r="2.300" />
    </>
  ),
  persona: (
    <>
      <circle cx="12" cy="8" r="3.800" />
      <path d="M4.500 20c1-4 3.800-6 7.500-6s6.500 2 7.500 6" />
    </>
  ),
  documento: <path d="M6 3h8l4 4v14H6ZM14 3v4h4M9 12h6M9 16h6" />,
};

// Se usa el primero que coincida, por eso lo más concreto va antes.
const REGLAS: [RegExp, string][] = [
  [/contrase|clave|password|credencial/, "clave"],
  [/salud|m[eé]dic|baja|incapacidad|paciente|cl[ií]nic/, "salud"],
  [/tarjeta/, "tarjeta"],
  [/iban|banc|cuenta/, "banco"],
  [/n[oó]mina|salari|sueldo|financ|inversi|pago|dinero/, "dinero"],
  [/dni|nie\b|pasaporte|identidad/, "identidad"],
  [/^ok$/, "ok"],
  [/\bsms\b/, "sms"],
  [/llamada/, "llamada"],
  [/correo|email|mensaje/, "correo"],
  [/tel[eé]fono|m[oó]vil/, "telefono"],
  [/direcci|domicilio|postal|ubicaci/, "direccion"],
  [/nombre|apellido|nacimiento/, "persona"],
];

export const Icono = ({ texto, color }: { texto: string; color: string }) => {
  const nombre = REGLAS.find(([regla]) => regla.test(texto.toLowerCase()))?.[1] ?? "documento";
  return (
    <svg
      width="76"
      height="76"
      viewBox="0 0 24 24"
      fill="none"
      stroke={color}
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      style={{ flexShrink: 0 }}
    >
      {DIBUJOS[nombre]}
    </svg>
  );
};
