create table if not exists public.app_roles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  role text not null default 'admin' check (role = 'admin'),
  created_at timestamptz not null default now()
);
create unique index if not exists app_roles_single_admin on public.app_roles (role);
alter table public.app_roles enable row level security;
revoke all on public.app_roles from anon, authenticated;
grant select on public.app_roles to authenticated;
drop policy if exists "Users can read their own role" on public.app_roles;
create policy "Users can read their own role" on public.app_roles
  for select to authenticated using ((select auth.uid()) = user_id);
