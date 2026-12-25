-- Ghanti schema. Run in Supabase SQL Editor.
create table if not exists public.waitlist (
  id bigint generated always as identity primary key,
  email text unique not null,
  joined_at timestamptz not null default now()
);
create table if not exists public.users (
  id bigint generated always as identity primary key,
  email text unique not null,
  password_hash text not null,
  created_at timestamptz not null default now()
);
create table if not exists public.calls (
  id text primary key,
  user_id bigint references public.users(id),
  summary text, question text, context text, event text,
  source text, agent_name text, status text,
  user_response text, transcript jsonb,
  created_at timestamptz not null default now()
);
create table if not exists public.devices (
  id bigint generated always as identity primary key,
  user_id bigint references public.users(id),
  name text not null, api_key_hash text unique,
  conditions jsonb not null default '{}'::jsonb,
  phone text, created_at timestamptz not null default now()
);
create table if not exists public.settings (
  user_id bigint primary key references public.users(id),
  owner_name text, owner_phone text,
  conditions jsonb not null default '{}'::jsonb
);
alter table public.waitlist enable row level security;
alter table public.users enable row level security;
alter table public.calls enable row level security;
alter table public.devices enable row level security;
alter table public.settings enable row level security;
-- No public policies. Service-role key (server only) bypasses RLS.
