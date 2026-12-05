begin;

-- A partial disclosure can document taxes and capitalization after confirmation.
-- Payments, charges and the accounting net remain unknown in a partial row.
alter table public.desgloses_apertura
  alter column intereses_pagados drop not null,
  alter column cargos drop not null,
  alter column intereses_netos drop not null,
  add constraint desglose_completo_o_parcial check (
    (intereses_pagados is null and cargos is null and intereses_netos is null)
    or (intereses_pagados is not null and cargos is not null and intereses_netos is not null)
  );

create or replace function public.validar_desglose_apertura()
returns trigger language plpgsql set search_path = '' as $$
declare apertura public.aperturas_clientes; desglose public.desgloses_apertura;
begin
  if tg_table_name = 'aperturas_clientes' then
    if not new.confirmada then return new; end if;
    apertura := new;
    select * into desglose from public.desgloses_apertura where apertura_id = new.id;
    if not found then return new; end if;
  else
    if tg_op = 'UPDATE' and new.apertura_id <> old.apertura_id then
      raise exception 'La identidad del desglose es inmutable';
    end if;
    if tg_op = 'DELETE' then
      select * into strict apertura from public.aperturas_clientes where id = old.apertura_id for update;
    else
      select * into strict apertura from public.aperturas_clientes where id = new.apertura_id for update;
    end if;
    if apertura.confirmada and (tg_op <> 'INSERT' or new.intereses_netos is not null) then
      raise exception 'El desglose confirmado es inmutable';
    end if;
    if tg_op = 'DELETE' then return old; end if;
    desglose := new;
  end if;
  if desglose.intereses_netos is null then
    if apertura.intereses_ganados_totales is null
      or desglose.intereses_capitalizados + desglose.impuestos > apertura.intereses_ganados_totales then
      raise exception 'El desglose parcial excede los intereses ganados o estos son desconocidos';
    end if;
  elsif apertura.intereses_ganados_totales is null or apertura.intereses_pendientes is null
    or desglose.intereses_netos <> apertura.intereses_ganados_totales - desglose.impuestos - desglose.cargos
    or desglose.intereses_netos <> desglose.intereses_capitalizados + desglose.intereses_pagados + apertura.intereses_pendientes then
    raise exception 'El desglose de intereses no concilia con la apertura';
  end if;
  return new;
end $$;

commit;
