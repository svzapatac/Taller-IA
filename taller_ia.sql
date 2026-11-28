-- Taller Práctico "Lleva la Ingeniería a otro nivel con la IA"
-- Ejecutar completo en el SQL Editor de Supabase.

create table if not exists public.taller_config (
  id int primary key default 1 check (id = 1),
  clave text not null,
  abierto boolean not null default true
);
-- >>> CAMBIA LA PALABRA CLAVE AQUÍ (se compara sin tildes ni mayúsculas) <<<
insert into public.taller_config (id, clave) values (1, 'CAMBIAR_CLAVE')
on conflict (id) do nothing;

create table if not exists public.taller_lista (
  id bigserial primary key,
  nombre text not null,                 -- nombre completo para el certificado
  correo text not null unique,
  estado text not null default 'PENDIENTE' check (estado in ('PENDIENTE','ENVIANDO','ENVIADO','ERROR')),
  intentos int not null default 0,
  error text,
  creado_en timestamptz not null default now(),
  enviado_en timestamptz
);
alter table public.taller_lista add column if not exists nombre1 text;
alter table public.taller_lista add column if not exists nombre2 text;
alter table public.taller_lista add column if not exists apellido1 text;
alter table public.taller_lista add column if not exists apellido2 text;

alter table public.taller_config enable row level security;
alter table public.taller_lista  enable row level security;   -- sin políticas: solo service role / funciones

drop function if exists public.taller_registrar(text,text,text);

-- Si el texto viene todo en mayúsculas o todo en minúsculas lo pasa a Formato Título; si no, lo deja como lo escribieron.
create or replace function public._taller_fmt(t text) returns text language sql immutable as $$
  select case when t = upper(t) or t = lower(t) then initcap(lower(t)) else t end
$$;

create or replace function public.taller_registrar(
  p_nombre1 text, p_nombre2 text, p_apellido1 text, p_apellido2 text, p_correo text, p_clave text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare
  n1 text := public._taller_fmt(regexp_replace(trim(coalesce(p_nombre1,'')),   '\s+',' ','g'));
  n2 text := public._taller_fmt(regexp_replace(trim(coalesce(p_nombre2,'')),   '\s+',' ','g'));
  a1 text := public._taller_fmt(regexp_replace(trim(coalesce(p_apellido1,'')), '\s+',' ','g'));
  a2 text := public._taller_fmt(regexp_replace(trim(coalesce(p_apellido2,'')), '\s+',' ','g'));
  c  text := lower(trim(coalesce(p_correo,'')));
  cfg public.taller_config;
begin
  select * into cfg from public.taller_config where id = 1;
  if not cfg.abierto then return jsonb_build_object('ok', false, 'error', 'cerrado'); end if;
  if translate(lower(trim(coalesce(p_clave,''))), 'áéíóúü', 'aeiouu')
     <> translate(lower(trim(cfg.clave)), 'áéíóúü', 'aeiouu') then
    return jsonb_build_object('ok', false, 'error', 'clave');
  end if;
  if n1 !~ '^[[:alpha:]]+([ ''’-][[:alpha:]]+)*$' or length(n1) < 2
     or (n2 <> '' and n2 !~ '^[[:alpha:]]+([ ''’-][[:alpha:]]+)*$')
     or a1 !~ '^[[:alpha:]]+([ ''’-][[:alpha:]]+)*$' or length(a1) < 2
     or a2 !~ '^[[:alpha:]]+([ ''’-][[:alpha:]]+)*$' or length(a2) < 2
     or c !~ '^[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$' then
    return jsonb_build_object('ok', false, 'error', 'datos');
  end if;
  insert into public.taller_lista (nombre, nombre1, nombre2, apellido1, apellido2, correo)
  values (concat_ws(' ', n1, nullif(n2,''), a1, a2), n1, nullif(n2,''), a1, a2, c)
  on conflict (correo) do update
    set nombre = excluded.nombre, nombre1 = excluded.nombre1, nombre2 = excluded.nombre2,
        apellido1 = excluded.apellido1, apellido2 = excluded.apellido2
    where public.taller_lista.estado <> 'ENVIADO';
  return jsonb_build_object('ok', true);
end $$;

revoke all on function public.taller_registrar(text,text,text,text,text,text) from public;
grant execute on function public.taller_registrar(text,text,text,text,text,text) to anon, authenticated;

-- ===== Envío automático del certificado (lo usa el flujo de n8n con la llave service_role) =====
alter table public.taller_lista add column if not exists tomado_en timestamptz;

create or replace function public.taller_liberar_atascados() returns int language sql security definer set search_path = public as $$
  with u as (update public.taller_lista set estado = 'PENDIENTE'
             where estado = 'ENVIANDO' and tomado_en < now() - interval '10 minutes' returning 1)
  select count(*)::int from u
$$;

create or replace function public.taller_tomar(p_limite int default 1)
returns table (id bigint, nombre text, correo text) language plpgsql security definer set search_path = public as $$
begin
  return query
  with t as (select l.id from public.taller_lista l
             where l.estado = 'PENDIENTE' and l.intentos < 3
             order by l.creado_en limit greatest(p_limite,1) for update skip locked)
  update public.taller_lista l set estado = 'ENVIANDO', tomado_en = now()
  from t where l.id = t.id
  returning l.id, l.nombre, l.correo;
end $$;

create or replace function public.taller_resultado(p_id bigint, p_ok boolean, p_error text default null) returns void
language sql security definer set search_path = public as $$
  update public.taller_lista set
    intentos  = intentos + 1,
    estado    = case when p_ok then 'ENVIADO' when intentos + 1 >= 3 then 'ERROR' else 'PENDIENTE' end,
    enviado_en = case when p_ok then now() else enviado_en end,
    error     = case when p_ok then null else left(p_error, 400) end
  where id = p_id
$$;

revoke all on function public.taller_liberar_atascados(), public.taller_tomar(int), public.taller_resultado(bigint,boolean,text) from public, anon, authenticated;
grant execute on function public.taller_liberar_atascados(), public.taller_tomar(int), public.taller_resultado(bigint,boolean,text) to service_role;

-- Ver quién se registró y a quién ya se le envió:
-- select nombre, correo, estado, creado_en from public.taller_lista order by creado_en;
