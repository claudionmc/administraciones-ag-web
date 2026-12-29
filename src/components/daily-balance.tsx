import { Container } from "@/components/ui/container";
import { DailyRefresh } from "@/components/daily-refresh";

export type DailyBalanceData = {
  fecha: string;
  capital: string;
  intereses_nuevos: string;
  intereses_totales: string;
  saldo_estimado: string;
  desde_apertura: boolean;
  retiros_capital_pagados?: string;
  retiros_capital?: { id: string; fecha_pago: string; importe: string }[];
  retiro_total?: {
    fecha_corte: string; fecha_saldo_cero: string; importe: string;
    estado: "pendiente" | "pagado"; fecha_pago: string | null; pendiente_pago: string;
  };
  lotes: {
    id: string; origen: string; fecha_origen: string; fecha_inicio: string;
    capital: string; tasa_anual: string; dias: number; interes: string;
    fecha_inicio_periodo?: string | null;
    dias_periodo?: number | null;
    interes_acumulado_periodo?: string | null;
  }[];
};

const money = (value: string) => new Intl.NumberFormat("es-CL", {
  style: "currency", currency: "CLP", maximumFractionDigits: 0,
}).format(Number(value));
const date = (value: string) => new Intl.DateTimeFormat("es-CL", {
  timeZone: "UTC", day: "2-digit", month: "2-digit", year: "numeric",
}).format(new Date(`${value}T00:00:00Z`));

export function DailyBalance({ balance }: { balance: DailyBalanceData | null }) {
  return <section className="bg-surface-muted py-10 sm:py-14" aria-labelledby="daily-title">
    <Container>
      <h2 id="daily-title" className="text-2xl font-medium text-primary">Resumen diario</h2>
      {!balance ? <p role="status" className="mt-6 border border-border bg-white p-6 text-text-muted">
        El resumen diario no está disponible. Sus registros históricos se conservan. Intente nuevamente más tarde.
      </p> : <>
        <DailyRefresh date={balance.fecha} />
        <p className="mt-3 text-sm leading-relaxed text-text-muted">
          Cálculo al <time dateTime={balance.fecha}>{date(balance.fecha)}</time>, según la fecha de Chile. Importes en CLP.
        </p>
        {!balance.lotes.length && !balance.retiro_total ? <p role="status" className="mt-6 border border-border bg-white p-6 text-text-muted">
          Aún no hay capital con fecha de inicio igual o anterior a hoy.
        </p> : <>
          <dl className="mt-6 grid gap-4 md:grid-cols-3">
            {[
              ["Saldo estimado al día", balance.saldo_estimado, "text-primary font-semibold"],
              ["Capital registrado", balance.capital, "text-primary font-medium"],
              ["Intereses ganados acumulados", balance.intereses_totales, "text-text font-medium"],
            ].map(([label, value, color]) => <div key={label} className="min-w-0 border border-border bg-white p-6 sm:p-8">
              <dt className="text-sm text-text-muted">{label}</dt>
              <dd className={`mt-4 break-words text-2xl tabular-nums ${color}`}>{money(value)}</dd>
            </div>)}
          </dl>
          {balance.retiros_capital?.length ? <section className="mt-5 border border-border bg-white p-6 sm:p-8" aria-labelledby="withdrawals-title">
            <h3 id="withdrawals-title" className="text-lg font-medium text-primary">Retiros de capital pagados</h3>
            <p className="mt-3 text-sm leading-relaxed text-text-muted">
              Los retiros reducen el capital desde su fecha de pago. Los intereses ganados previamente se conservan y se muestran por separado.
            </p>
            <dl className="mt-5 divide-y divide-border text-sm">
              {balance.retiros_capital.map(withdrawal => <div key={withdrawal.id} className="flex flex-wrap justify-between gap-3 py-3">
                <dt>Pagado el <time dateTime={withdrawal.fecha_pago}>{date(withdrawal.fecha_pago)}</time></dt>
                <dd className="tabular-nums text-primary">{money(withdrawal.importe)}</dd>
              </div>)}
              {balance.retiros_capital_pagados !== undefined && <div className="flex flex-wrap justify-between gap-3 py-4 font-medium text-primary">
                <dt>Total retirado desde el corte histórico</dt>
                <dd className="tabular-nums">{money(balance.retiros_capital_pagados)}</dd>
              </div>}
            </dl>
          </section> : null}
          {balance.retiro_total ? <div role="status" className="mt-5 border border-border bg-white p-6 text-sm leading-relaxed text-text-muted">
            <p className="font-medium text-primary">Retiro total {balance.retiro_total.estado === "pendiente" ? "pendiente de pago" : "pagado"}</p>
            <p className="mt-2">Importe del retiro: {money(balance.retiro_total.importe)}. Intereses calculados hasta el {date(balance.retiro_total.fecha_corte)}.</p>
            <p>Saldo invertido $0 desde el {date(balance.retiro_total.fecha_saldo_cero)}. No se generan intereses posteriores al corte.</p>
            {balance.retiro_total.estado === "pendiente" && <p className="mt-2 font-medium text-primary">Pendiente de pago: {money(balance.retiro_total.pendiente_pago)}. El saldo invertido cero no acredita el pago del retiro.</p>}
            {balance.retiro_total.fecha_pago && <p>Fecha de pago: {date(balance.retiro_total.fecha_pago)}.</p>}
          </div> : <>
          <p className="mt-5 text-sm leading-relaxed text-text-muted">
            Interés simple ACT/365, sin capitalización automática. Se cuentan los días completos transcurridos desde el inicio de intereses hasta la fecha indicada; en la fecha de inicio corresponden cero días. Se redondea al peso por aporte sobre el acumulado, sin sumar redondeos diarios. {balance.retiros_capital?.length ? "Los retiros se asignan a los lotes más antiguos primero; cada importe retirado deja de generar intereses desde su fecha de pago." : null}
          </p>
          <div className="mt-8 overflow-x-auto border border-border bg-white p-1" tabIndex={0} role="region" aria-label="Aportes e intereses: tabla desplazable">
            <table className="w-full min-w-[700px] text-left text-sm">
              <caption className="p-5 text-left font-medium text-primary">Detalle de aportes e intereses acumulados</caption>
              <thead className="bg-surface-muted text-primary"><tr>
                {["Origen", "Fecha del aporte", "Inicio del período de intereses", "Tasa anual", "Capital", "Días del período", "Intereses acumulados"].map(label => <th key={label} scope="col" className="px-5 py-4 font-medium">{label}</th>)}
              </tr></thead>
              <tbody className="divide-y divide-border">{balance.lotes.map(lot => {
                const start = lot.fecha_inicio_periodo ?? (lot.origen === "aporte" ? lot.fecha_inicio : null);
                const days = lot.dias_periodo ?? (lot.origen === "aporte" ? lot.dias : null);
                const interest = lot.interes_acumulado_periodo ?? (lot.origen === "aporte" ? lot.interes : null);
                return <tr key={`${lot.origen}-${lot.id}`}>
                <th scope="row" className="px-5 py-4 font-medium">{lot.origen === "apertura" ? "Lote histórico" : "Aporte"}</th>
                <td className="px-5 py-4"><time dateTime={lot.fecha_origen}>{date(lot.fecha_origen)}</time></td>
                <td className="px-5 py-4">{start ? <time dateTime={start}>{date(start)}</time> : "Información pendiente"}</td>
                <td className="px-5 py-4 tabular-nums">{new Intl.NumberFormat("es-CL", { style: "percent", maximumFractionDigits: 4 }).format(Number(lot.tasa_anual))}</td>
                <td className="px-5 py-4 tabular-nums">{money(lot.capital)}</td>
                <td className="px-5 py-4 tabular-nums">{days ?? "Información pendiente"}</td>
                <td className="px-5 py-4 tabular-nums">{interest !== null ? money(interest) : "Información pendiente"}</td>
              </tr>;})}</tbody>
            </table>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-text-muted">Los días corresponden al período de intereses, que puede comenzar después de la fecha del aporte si hubo un reinicio. Los importes acumulados por lote conservan los redondeos del documento y pueden diferir del total del resumen. Un dato sin respaldo se muestra como información pendiente.</p>
          </>}
        </>}
      </>}
    </Container>
  </section>;
}
