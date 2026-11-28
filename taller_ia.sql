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
  nombre text not null,
  correo text not null unique,
  estado text not null default 'PENDIENTE' check (estado in ('PENDIENTE','ENVIANDO','ENVIADO','ERROR')),
  intentos int not null default 0,
  error text,
  creado_en timestamptz not null default now(),
  enviado_en timestamptz
);

alter table public.taller_config enable row level security;
alter table public.taller_lista  enable row level security;   -- sin políticas: solo accede el service role / funciones

create or replace function public.taller_registrar(p_nombre text, p_correo text, p_clave text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare v_n text := regexp_replace(trim(coalesce(p_nombre,'')), '\s+', ' ', 'g');
        v_c text := lower(trim(coalesce(p_correo,'')));
        cfg public.taller_config;
begin
  select * into cfg from public.taller_config where id = 1;
  if not cfg.abierto then return jsonb_build_object('ok', false, 'error', 'cerrado'); end if;
  if translate(lower(trim(coalesce(p_clave,''))), 'áéíóúü', 'aeiouu')
     <> translate(lower(trim(cfg.clave)), 'áéíóúü', 'aeiouu') then
    return jsonb_build_object('ok', false, 'error', 'clave');
  end if;
  if length(v_n) < 5 or position(' ' in v_n) = 0 or v_c !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then
    return jsonb_build_object('ok', false, 'error', 'datos');
  end if;
  insert into public.taller_lista (nombre, correo) values (v_n, v_c)
  on conflict (correo) do update set nombre = excluded.nombre
    where public.taller_lista.estado <> 'ENVIADO';
  return jsonb_build_object('ok', true);
end $$;

revoke all on function public.taller_registrar(text,text,text) from public;
grant execute on function public.taller_registrar(text,text,text) to anon, authenticated;

-- Ver quién se registró y a quién ya se le envió:
-- select nombre, correo, estado, creado_en from public.taller_lista order by creado_en;
