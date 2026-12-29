begin;

-- Paid withdrawals from principal only. Historical earnings are never payments.
-- Initial scope: confirmed openings, FIFO, no subsequent contributions or
-- capitalizations. Keep the opening and its lots immutable.
create table public.retiros_capital_apertura (
  id uuid primary key default gen_random_uuid(),
  apertura_id uuid not null,
  cliente_id uuid not null,
  referencia text not null check (length(trim(referencia)) between 1 and 120),
  fecha_pago date not null check (isfinite(fecha_pago)),
  importe numeric not null check (importe > 0 and importe < 'Infinity'::numeric
    and importe = round(importe)),
  respaldo text not null check (length(trim(respaldo)) between 1 and 1000),
  created_at timestamptz not null default now(),
  foreign key (apertura_id, cliente_id)
    references public.aperturas_clientes(id, cliente_id) on delete restrict,
  unique (cliente_id, referencia)
);
create index retiros_capital_cliente_fecha
  on public.retiros_capital_apertura(cliente_id, fecha_pago, id);

create function public.validar_retiro_capital_apertura()
returns trigger language plpgsql set search_path = '' as $$
declare apertura record; retirado numeric;
begin
  if tg_op <> 'INSERT' then raise exception 'El retiro pagado es inmutable'; end if;
  -- All supported source changes take this same parent lock.
  perform 1 from public.clientes where id = new.cliente_id and activo for update;
  if not found then raise exception 'Cuenta no disponible'; end if;
  select * into strict apertura from public.aperturas_clientes
    where id = new.apertura_id and cliente_id = new.cliente_id for update;
  if not apertura.confirmada or new.fecha_pago <= apertura.fecha_corte
    or new.fecha_pago > (current_timestamp at time zone 'America/Santiago')::date then
    raise exception 'El retiro requiere apertura confirmada y fecha de pago posterior al corte, no futura';
  end if;
  if exists (select 1 from public.retiros_totales where cliente_id = new.cliente_id)
    or exists (select 1 from public.inversiones where cliente_id = new.cliente_id
      and fecha_inicio > apertura.fecha_corte)
    or exists (select 1 from public.movimientos_inversiones where cliente_id = new.cliente_id
      and fecha > apertura.fecha_corte) then
    raise exception 'La cuenta requiere conciliación especial antes del retiro de capital';
  end if;
  select coalesce(sum(importe), 0) into retirado
    from public.retiros_capital_apertura where cliente_id = new.cliente_id;
  if retirado + new.importe > apertura.capital_vigente then
    raise exception 'Los retiros superan el capital de la apertura';
  end if;
  return new;
end $$;
create trigger validar_retiro_capital_apertura
  before insert or update or delete on public.retiros_capital_apertura
  for each row execute function public.validar_retiro_capital_apertura();

create function public.proteger_fuentes_retiro_capital()
returns trigger language plpgsql set search_path = '' as $$
declare titular uuid;
begin
  for titular in select distinct v from unnest(array[
    case when tg_op <> 'INSERT' then old.cliente_id end,
    case when tg_op <> 'DELETE' then new.cliente_id end
  ]) v where v is not null order by v loop
    perform 1 from public.clientes where id = titular for update;
    if exists (select 1 from public.retiros_capital_apertura where cliente_id = titular) then
      raise exception 'Cuenta con retiros de capital: requiere conciliación antes de modificar fuentes';
    end if;
  end loop;
  if tg_op = 'DELETE' then return old; end if;
  return new;
end $$;
create trigger proteger_inversion_retiro_capital
  before insert or update or delete on public.inversiones
  for each row execute function public.proteger_fuentes_retiro_capital();
create trigger proteger_movimiento_retiro_capital
  before insert or update or delete on public.movimientos_inversiones
  for each row execute function public.proteger_fuentes_retiro_capital();

alter table public.retiros_capital_apertura enable row level security;
alter table public.retiros_capital_apertura force row level security;
revoke all on public.retiros_capital_apertura from public, anon, authenticated;
grant select(id, apertura_id, cliente_id, fecha_pago, importe)
  on public.retiros_capital_apertura to authenticated;
create policy "Titular consulta retiros de capital propios"
  on public.retiros_capital_apertura for select to authenticated using (
    cliente_id = (select auth.uid()) and exists (
      select 1 from public.clientes c where c.id = cliente_id and c.activo
    )
  );
revoke all on function public.validar_retiro_capital_apertura(),
  public.proteger_fuentes_retiro_capital() from public, anon, authenticated;

-- Same projection and rounding as before for accounts without withdrawals.
-- A withdrawal reduces principal from its payment date. Interest accrued
-- before payment remains earned. Round the entire weighted accrual ONCE per
-- lot, never the separate time segments or daily increments.
create or replace function public.resumen_diario_cliente()
returns jsonb language plpgsql stable security invoker set search_path = '' as $$
declare
  titular uuid := auth.uid();
  hoy date := (current_timestamp at time zone 'America/Santiago')::date;
  apertura record;
  resultado jsonb;
  retiro record;
begin
  if titular is null or not exists (
    select 1 from public.clientes where id = titular and activo
  ) then
    raise exception 'Cuenta no disponible' using errcode = '42501';
  end if;

  select fecha_corte, fecha_saldo_cero, intereses, importe, estado, fecha_pago into retiro
    from public.retiros_totales where cliente_id = titular and fecha_saldo_cero <= hoy;
  if found then
    return jsonb_build_object(
      'fecha', hoy, 'capital', '0', 'saldo_estimado', '0',
      'intereses_nuevos', '0', 'intereses_totales', retiro.intereses::text,
      'desde_apertura', false, 'lotes', '[]'::jsonb,
      'retiro_total', jsonb_build_object('fecha_corte', retiro.fecha_corte,
        'fecha_saldo_cero', retiro.fecha_saldo_cero, 'importe', retiro.importe::text,
        'estado', retiro.estado, 'fecha_pago', retiro.fecha_pago,
        'pendiente_pago', case when retiro.estado = 'pendiente' then retiro.importe else 0 end::text)
    );
  end if;

  select id, fecha_corte, fecha_inicio_operacion, capital_vigente,
    intereses_ganados_totales, saldo_neto_apertura into apertura
    from public.aperturas_clientes where cliente_id = titular and confirmada;
  if exists (
    select 1 from public.movimientos_inversiones where cliente_id = titular
      and fecha <= hoy and (apertura.id is null or fecha > apertura.fecha_corte)
  ) then
    raise exception 'Los movimientos requieren conciliación antes del cálculo diario';
  end if;

  with retiros as (
    select id, fecha_pago, importe,
      sum(importe) over (order by fecha_pago, id rows unbounded preceding) as acumulado
    from public.retiros_capital_apertura
    where cliente_id = titular and apertura_id = apertura.id and fecha_pago <= hoy
  ), fuentes as (
    select l.id, 'apertura'::text as origen,
      l.fecha_inicio_original as fecha_origen,
      apertura.fecha_inicio_operacion as fecha_inicio,
      l.capital_vigente as capital_original, l.tasa_anual,
      coalesce(sum(l.capital_vigente) over (
        order by l.fecha_inicio_original, l.orden_fifo, l.id
        rows between unbounded preceding and 1 preceding), 0) as capital_anterior
    from public.lotes_apertura l
    where l.cliente_id = titular and l.apertura_id = apertura.id
    union all
    select i.id, 'aporte'::text, i.fecha_inicio, i.fecha_inicio,
      i.capital, i.tasa_anual, 0::numeric
    from public.inversiones i
    where i.cliente_id = titular and i.origen = 'aporte'
      and (apertura.id is null or i.fecha_inicio > apertura.fecha_corte)
  ), distribuidos as (
    select f.*, r.fecha_pago,
      greatest(0, least(f.capital_original, r.acumulado - f.capital_anterior))
        - greatest(0, least(f.capital_original, r.acumulado - r.importe - f.capital_anterior)) as importe
    from fuentes f join retiros r on f.origen = 'apertura'
  ), calculados as (
    select f.*, hoy - f.fecha_inicio as dias,
      f.capital_original - coalesce(d.retirado, 0) as capital,
      round(f.tasa_anual * (f.capital_original * (hoy - f.fecha_inicio)
        - coalesce(d.capital_dias, 0)) / 365, 0) as interes
    from fuentes f left join lateral (
      select sum(d.importe) as retirado,
        sum(d.importe * (hoy - d.fecha_pago)) as capital_dias
      from distribuidos d where d.id = f.id
    ) d on true where f.fecha_inicio <= hoy
  )
  select jsonb_build_object(
    'fecha', hoy, 'capital', coalesce(sum(capital), 0)::text,
    'intereses_nuevos', coalesce(sum(interes), 0)::text,
    'intereses_totales', (coalesce(apertura.intereses_ganados_totales, 0)
      + coalesce(sum(interes), 0))::text,
    'saldo_estimado', (coalesce(sum(capital + interes), 0)
      + coalesce(apertura.saldo_neto_apertura - apertura.capital_vigente, 0))::text,
    'desde_apertura', apertura.id is not null,
    'lotes', coalesce(jsonb_agg(jsonb_build_object(
      'id', id, 'origen', origen, 'fecha_origen', fecha_origen,
      'fecha_inicio', fecha_inicio, 'capital', capital::text,
      'tasa_anual', tasa_anual::text, 'dias', dias, 'interes', interes::text
    ) order by fecha_origen, id), '[]'::jsonb)
  ) into resultado from calculados;

  if exists (select 1 from public.retiros_capital_apertura
    where cliente_id = titular and fecha_pago <= hoy) then
    select resultado || jsonb_build_object(
      'retiros_capital_pagados', sum(importe)::text,
      'retiros_capital', jsonb_agg(jsonb_build_object(
        'id', id, 'fecha_pago', fecha_pago, 'importe', importe::text
      ) order by fecha_pago, id)
    ) into resultado from public.retiros_capital_apertura
    where cliente_id = titular and fecha_pago <= hoy;
  end if;
  return resultado;
end $$;

commit;
