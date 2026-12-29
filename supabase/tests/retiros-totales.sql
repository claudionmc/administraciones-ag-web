-- Synthetic data only. Run as postgres after migrations; always rolls back.
begin;
insert into auth.users(id,email) values
 ('00000000-0000-0000-0000-000000000071','withdrawal@example.invalid'),
 ('00000000-0000-0000-0000-000000000072','other-withdrawal@example.invalid');
insert into public.clientes(id,activo) values
 ('00000000-0000-0000-0000-000000000071',true),
 ('00000000-0000-0000-0000-000000000072',true);
insert into public.inversiones(cliente_id,referencia,capital,fecha_inicio,tasa_anual,origen)
values ('00000000-0000-0000-0000-000000000071','synthetic',365000,
 (current_timestamp at time zone 'America/Santiago')::date-10,0.1,'aporte');
do $$ begin
  begin
    insert into public.retiros_totales(cliente_id,fecha_corte,fecha_saldo_cero,capital,intereses,importe,respaldo)
    values ('00000000-0000-0000-0000-000000000071',
      (current_timestamp at time zone 'America/Santiago')::date,
      (current_timestamp at time zone 'America/Santiago')::date,365000,999,365999,'Synthetic mismatch');
    raise exception 'FAIL: mismatch accepted';
  exception when raise_exception then
    if sqlerrm <> 'El retiro no concilia con el capital y los intereses al corte' then raise; end if;
  end;
end $$;
insert into public.retiros_totales(cliente_id,fecha_corte,fecha_saldo_cero,capital,intereses,importe,respaldo)
values ('00000000-0000-0000-0000-000000000071',
  (current_timestamp at time zone 'America/Santiago')::date-1,
  (current_timestamp at time zone 'America/Santiago')::date,365000,900,365900,'Synthetic request');
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000071',true);
do $$ declare r jsonb; begin
  r:=public.resumen_diario_detallado_cliente();
  if r->>'capital'<>'0' or r->>'saldo_estimado'<>'0'
    or r->>'intereses_totales'<>'900'
    or r->'retiro_total'->>'pendiente_pago'<>'365900'
    or jsonb_array_length(r->'lotes')<>0 then
    raise exception 'FAIL: settlement, accrual stop or pending payment: %',r;
  end if;
  begin
    delete from public.retiros_totales;
    raise exception 'FAIL: client write allowed';
  exception when insufficient_privilege then null;
  end;
end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000072',true);
do $$ begin
  if exists(select 1 from public.retiros_totales) then raise exception 'FAIL: RLS leak'; end if;
  if public.resumen_diario_cliente() ? 'retiro_total' then raise exception 'FAIL: settlement leak'; end if;
end $$;
reset role;
do $$ begin
  begin
    update public.inversiones set capital=1 where cliente_id='00000000-0000-0000-0000-000000000071';
    raise exception 'FAIL: source history changed';
  exception when raise_exception then
    -- The original immutable-investment trigger may run before the account guard.
    if sqlerrm not like 'Cuenta retirada:%'
      and sqlerrm <> 'Las inversiones son inmutables en esta fase; revisar correcciones administrativamente'
      then raise; end if;
  end;
end $$;
update public.retiros_totales set estado='pagado',
  fecha_pago=(current_timestamp at time zone 'America/Santiago')::date
  where cliente_id='00000000-0000-0000-0000-000000000071';
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000071',true);
do $$ declare r jsonb; begin
  r:=public.resumen_diario_cliente();
  if r->'retiro_total'->>'pendiente_pago'<>'0' or r->>'saldo_estimado'<>'0'
    or r->'retiro_total'->>'estado'<>'pagado' then raise exception 'FAIL: payment'; end if;
end $$;
rollback;
