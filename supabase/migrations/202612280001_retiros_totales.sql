begin;

-- Administrative settlement of a whole account; never erase source investments.
-- Initial scope: accounts without confirmed opening or capitalizations.
create table public.retiros_totales (
  cliente_id uuid primary key references public.clientes(id) on delete restrict,
  fecha_corte date not null check (isfinite(fecha_corte)),
  fecha_saldo_cero date not null check (isfinite(fecha_saldo_cero)),
  capital numeric not null check (capital > 0 and capital < 'Infinity'::numeric and capital = round(capital)),
  intereses numeric not null check (intereses >= 0 and intereses < 'Infinity'::numeric and intereses = round(intereses)),
  importe numeric not null check (importe = capital + intereses),
  estado text not null default 'pendiente' check (estado in ('pendiente', 'pagado')),
  fecha_pago date check (isfinite(fecha_pago)),
  respaldo text not null check (length(trim(respaldo)) between 1 and 1000),
  created_at timestamptz not null default now(),
  check (fecha_saldo_cero >= fecha_corte),
  check ((estado = 'pendiente' and fecha_pago is null)
    or (estado = 'pagado' and fecha_pago >= fecha_saldo_cero))
);
alter table public.retiros_totales enable row level security;
alter table public.retiros_totales force row level security;
revoke all on public.retiros_totales from public, anon, authenticated;
grant select(cliente_id, fecha_corte, fecha_saldo_cero, capital, intereses, importe, estado, fecha_pago)
  on public.retiros_totales to authenticated;
create policy "Titular consulta retiro propio" on public.retiros_totales
  for select to authenticated using (cliente_id = (select auth.uid()) and exists (
    select 1 from public.clientes c where c.id = cliente_id and c.activo
  ));

create function public.validar_retiro_total()
returns trigger language plpgsql set search_path = '' as $$
declare c numeric; i numeric;
begin
  if tg_op = 'DELETE' then raise exception 'El retiro conserva su historial'; end if;
  if tg_op = 'UPDATE' then
    if (to_jsonb(new) - 'estado' - 'fecha_pago') is distinct from
       (to_jsonb(old) - 'estado' - 'fecha_pago')
      or old.estado <> 'pendiente' or new.estado <> 'pagado' then
      raise exception 'Solo se permite confirmar el pago de un retiro pendiente';
    end if;
    return new;
  end if;
  -- Same parent lock as the investment guard serializes new contributions.
  perform 1 from public.clientes where id = new.cliente_id for update;
  if exists (select 1 from public.aperturas_clientes where cliente_id = new.cliente_id and confirmada)
    or exists (select 1 from public.movimientos_inversiones where cliente_id = new.cliente_id)
    or exists (select 1 from public.inversiones where cliente_id = new.cliente_id
      and (origen <> 'aporte' or fecha_inicio > new.fecha_corte)) then
    raise exception 'La cuenta requiere conciliación especial antes del retiro';
  end if;
  select sum(capital), sum(round(capital * tasa_anual * (new.fecha_corte - fecha_inicio) / 365, 0))
    into c, i from public.inversiones where cliente_id = new.cliente_id;
  if c is null or c <> new.capital or i <> new.intereses then
    raise exception 'El retiro no concilia con el capital y los intereses al corte';
  end if;
  return new;
end $$;
create trigger validar_retiro_total before insert or update or delete on public.retiros_totales
  for each row execute function public.validar_retiro_total();
revoke all on function public.validar_retiro_total() from public, anon, authenticated;

-- Never silently suppress a new deposit or change the retired source history.
create function public.proteger_inversion_retirada()
returns trigger language plpgsql set search_path = '' as $$
declare titular uuid;
begin
  for titular in
    select distinct v from unnest(array[
      case when tg_op <> 'INSERT' then old.cliente_id end,
      case when tg_op <> 'DELETE' then new.cliente_id end
    ]) v where v is not null order by v
  loop
    perform 1 from public.clientes where id = titular for update;
    if exists (select 1 from public.retiros_totales where cliente_id = titular) then
      raise exception 'Cuenta retirada: requiere conciliación antes de modificar inversiones';
    end if;
  end loop;
  if tg_op = 'DELETE' then return old; end if;
  return new;
end $$;
create trigger proteger_inversion_retirada before insert or update or delete on public.inversiones
  for each row execute function public.proteger_inversion_retirada();
revoke all on function public.proteger_inversion_retirada() from public, anon, authenticated;

-- Settlement takes precedence from its effective date; source history stays intact.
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
    intereses_ganados_totales, saldo_neto_apertura
  into apertura from public.aperturas_clientes
  where cliente_id = titular and confirmada;

  -- Transfers affect accrual bases: never silently project through them.
  if exists (
    select 1 from public.movimientos_inversiones
    where cliente_id = titular and fecha <= hoy
      and (apertura.id is null or fecha > apertura.fecha_corte)
  ) then
    raise exception 'Los movimientos requieren conciliación antes del cálculo diario';
  end if;

  with fuentes as (
    select l.id, 'apertura'::text as origen,
      l.fecha_inicio_original as fecha_origen,
      apertura.fecha_inicio_operacion as fecha_inicio,
      l.capital_vigente as capital, l.tasa_anual
    from public.lotes_apertura l
    where l.cliente_id = titular and l.apertura_id = apertura.id
    union all
    select i.id, 'aporte'::text, i.fecha_inicio, i.fecha_inicio,
      i.capital, i.tasa_anual
    from public.inversiones i
    where i.cliente_id = titular and i.origen = 'aporte'
      and (apertura.id is null or i.fecha_inicio > apertura.fecha_corte)
  ), calculados as (
    select *, hoy - fecha_inicio as dias,
      round(capital * tasa_anual * (hoy - fecha_inicio) / 365, 0) as interes
    from fuentes where fecha_inicio <= hoy
  )
  select jsonb_build_object(
    'fecha', hoy,
    'capital', coalesce(sum(capital), 0)::text,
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
  return resultado;
end $$;


commit;
