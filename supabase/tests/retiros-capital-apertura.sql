-- Synthetic only; execute as postgres after all migrations. Always rolls back.
begin;
insert into auth.users(id,email) values
 ('00000000-0000-0000-0000-000000000081','principal@example.invalid'),
 ('00000000-0000-0000-0000-000000000082','other-principal@example.invalid');
insert into public.clientes(id,activo) values
 ('00000000-0000-0000-0000-000000000081',true),
 ('00000000-0000-0000-0000-000000000082',true);
insert into public.aperturas_clientes (
 id, cliente_id, fecha_corte, fecha_inicio_operacion, fuente_referencia,
 fuente_sha256, saldo_reportado_original, capital_vigente, intereses_pendientes,
 ajuste_neto_historico, saldo_neto_apertura, intereses_ganados_totales,
 estado_intereses, notas_conciliacion, responsable_revision
) values (
 '00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-000000000081',
 (current_timestamp at time zone 'America/Santiago')::date-20,
 (current_timestamp at time zone 'America/Santiago')::date-20,
 'Synthetic',repeat('a',64),1096234.56,1095000,1234.56,0,1096234.56,1234.56,
 'conciliado','Synthetic fixture','Test'
);
insert into public.lotes_apertura (
 id, apertura_id, cliente_id, referencia_origen, fecha_inicio_original,
 orden_fifo, capital_original, capital_vigente, tasa_anual
) values
 ('00000000-0000-0000-0000-000000000084','00000000-0000-0000-0000-000000000083',
 '00000000-0000-0000-0000-000000000081','older',
 (current_timestamp at time zone 'America/Santiago')::date-100,1,365000,365000,0.1),
 ('00000000-0000-0000-0000-000000000085','00000000-0000-0000-0000-000000000083',
 '00000000-0000-0000-0000-000000000081','newer',
 (current_timestamp at time zone 'America/Santiago')::date-50,2,730000,730000,0.2);
update public.aperturas_clientes set confirmada=true
 where id='00000000-0000-0000-0000-000000000083';

-- Deliberately load out of chronological order: payment dates drive FIFO.
insert into public.retiros_capital_apertura(apertura_id,cliente_id,referencia,fecha_pago,importe,respaldo)
values ('00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-000000000081',
 'second',(current_timestamp at time zone 'America/Santiago')::date-5,100000,'Synthetic payment');
insert into public.retiros_capital_apertura(apertura_id,cliente_id,referencia,fecha_pago,importe,respaldo)
values ('00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-000000000081',
 'first',(current_timestamp at time zone 'America/Santiago')::date-10,400000,'Synthetic payment');
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000081',true);
do $$ declare r jsonb; begin
  r:=public.resumen_diario_detallado_cliente();
  if r->>'capital'<>'595000' or r->>'intereses_nuevos'<>'8534'
    or (r->>'intereses_totales')::numeric<>9768.56
    or (r->>'saldo_estimado')::numeric<>604768.56
    or r->>'retiros_capital_pagados'<>'500000'
    or jsonb_array_length(r->'retiros_capital')<>2
    or r->'lotes'->0->>'capital'<>'0' or r->'lotes'->0->>'interes'<>'1000'
    or (r->'retiros_capital'->0->>'importe')<>'400000' then
    raise exception 'FAIL: FIFO, historical earnings or weighted accrual: %',r;
  end if;
  begin
    perform respaldo from public.retiros_capital_apertura;
    raise exception 'FAIL: administrative notes exposed';
  exception when insufficient_privilege then null;
  end;
  begin
    delete from public.retiros_capital_apertura;
    raise exception 'FAIL: client can write withdrawals';
  exception when insufficient_privilege then null;
  end;
end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000082',true);
do $$ begin
  if exists(select 1 from public.retiros_capital_apertura)
    or public.resumen_diario_cliente() ? 'retiros_capital' then
    raise exception 'FAIL: cross-client disclosure';
  end if;
end $$;
reset role;

do $$ begin
  begin
    update public.retiros_capital_apertura set importe=1;
    raise exception 'FAIL: immutable withdrawal modified';
  exception when raise_exception then
    if sqlerrm<>'El retiro pagado es inmutable' then raise; end if;
  end;
  begin
    insert into public.retiros_capital_apertura(apertura_id,cliente_id,referencia,fecha_pago,importe,respaldo)
    values ('00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-000000000081',
      'excess',(current_timestamp at time zone 'America/Santiago')::date,595001,'Synthetic');
    raise exception 'FAIL: overdraw accepted';
  exception when raise_exception then
    if sqlerrm<>'Los retiros superan el capital de la apertura' then raise; end if;
  end;
  begin
    insert into public.retiros_capital_apertura(apertura_id,cliente_id,referencia,fecha_pago,importe,respaldo)
    values ('00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-000000000081',
      'future',(current_timestamp at time zone 'America/Santiago')::date+1,1,'Synthetic');
    raise exception 'FAIL: future payment accepted';
  exception when raise_exception then
    if sqlerrm not like 'El retiro requiere apertura%' then raise; end if;
  end;
  begin
    insert into public.retiros_capital_apertura(apertura_id,cliente_id,referencia,fecha_pago,importe,respaldo)
    values ('00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-000000000081',
      'first',(current_timestamp at time zone 'America/Santiago')::date-10,400000,'Synthetic');
    raise exception 'FAIL: duplicate payment accepted';
  exception when unique_violation then null;
    when raise_exception then
      -- The capacity guard may reject before the uniqueness constraint.
      if sqlerrm<>'Los retiros superan el capital de la apertura' then raise; end if;
  end;
  begin
    insert into public.inversiones(cliente_id,referencia,capital,fecha_inicio,tasa_anual,origen)
    values ('00000000-0000-0000-0000-000000000081','unsupported',100,
      (current_timestamp at time zone 'America/Santiago')::date,0.1,'aporte');
    raise exception 'FAIL: unsupported new contribution accepted';
  exception when raise_exception then
    if sqlerrm not like 'Cuenta con retiros de capital:%' then raise; end if;
  end;
end $$;

-- Same-day payment reduces principal immediately, but accrued interest is kept.
insert into public.retiros_capital_apertura(apertura_id,cliente_id,referencia,fecha_pago,importe,respaldo)
values ('00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-000000000081',
 'today',(current_timestamp at time zone 'America/Santiago')::date,95000,'Synthetic');
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000081',true);
do $$ declare r jsonb; begin
  r:=public.resumen_diario_cliente();
  if r->>'capital'<>'500000' or r->>'intereses_nuevos'<>'8534'
    or r->>'retiros_capital_pagados'<>'595000' then
    raise exception 'FAIL: payment day accrual: %',r;
  end if;
end $$;
reset role;
update public.clientes set activo=false where id='00000000-0000-0000-0000-000000000081';
set local role authenticated;
do $$ begin
  if exists(select 1 from public.retiros_capital_apertura) then raise exception 'FAIL: inactive RLS'; end if;
  begin
    perform public.resumen_diario_cliente();
    raise exception 'FAIL: inactive projection';
  exception when insufficient_privilege then null;
  end;
end $$;
set local role anon;
do $$ begin
  begin
    perform public.resumen_diario_cliente();
    raise exception 'FAIL: anonymous projection';
  exception when insufficient_privilege then null;
  end;
end $$;
rollback;
