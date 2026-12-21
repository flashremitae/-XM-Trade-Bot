-- Monthly manual subscriptions with server-enforced administrator review.
-- This migration does not create or promote an administrator account.
-- The existing app_roles seed remains the sole source of administrator authority.

create table if not exists public.subscription_settings (
  singleton boolean primary key default true check (singleton),
  monthly_price numeric(12,2),
  currency text,
  payment_instructions text,
  updated_by uuid references auth.users(id) on delete set null,
  updated_at timestamptz not null default now(),
  constraint subscription_settings_price_positive
    check (monthly_price is null or monthly_price > 0),
  constraint subscription_settings_currency_format
    check (currency is null or currency ~ '^[A-Z]{3}$')
);

insert into public.subscription_settings (singleton)
values (true)
on conflict (singleton) do nothing;

create table if not exists public.subscriptions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null unique references auth.users(id) on delete cascade,
  status text not null default 'expired'
    check (status in ('active', 'suspended', 'expired', 'revoked')),
  starts_at timestamptz,
  expires_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users(id) on delete set null,
  constraint subscriptions_valid_period
    check (expires_at is null or starts_at is null or expires_at > starts_at)
);

create table if not exists public.payment_submissions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  payment_reference text not null
    check (char_length(trim(payment_reference)) between 4 and 120),
  payment_note text
    check (payment_note is null or char_length(payment_note) <= 1000),
  monthly_price numeric(12,2) not null check (monthly_price > 0),
  currency text not null check (currency ~ '^[A-Z]{3} not null default 'pending'
    check (status in ('pending', 'approved', 'rejected')),
  submitted_at timestamptz not null default now(),
  reviewed_at timestamptz,
  reviewed_by uuid references auth.users(id) on delete set null,
  review_reason text
    check (review_reason is null or char_length(review_reason) <= 1000)
);

create unique index if not exists payment_submissions_reference_ci
  on public.payment_submissions (lower(trim(payment_reference)));

create index if not exists payment_submissions_user_submitted
  on public.payment_submissions (user_id, submitted_at desc);

create unique index if not exists payment_submissions_one_pending_per_user
  on public.payment_submissions (user_id) where status = 'pending';

create table if not exists public.admin_audit_logs (
  id bigint generated always as identity primary key,
  actor_user_id uuid references auth.users(id) on delete set null,
  target_user_id uuid references auth.users(id) on delete set null,
  event_type text not null,
  entity_type text not null,
  entity_id text,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists admin_audit_logs_created_at
  on public.admin_audit_logs (created_at desc);


create or replace function public.set_subscription_settings_audit_fields()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $
begin
  new.updated_by := auth.uid();
  new.updated_at := now();
  return new;
end;
$;

drop trigger if exists subscription_settings_audit_fields on public.subscription_settings;
create trigger subscription_settings_audit_fields
before update on public.subscription_settings
for each row execute function public.set_subscription_settings_audit_fields();

revoke all on function public.set_subscription_settings_audit_fields() from public, anon, authenticated;


create or replace function public.prepare_payment_submission()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $
declare
  v_settings public.subscription_settings%rowtype;
begin
  select * into v_settings
  from public.subscription_settings
  where singleton = true;

  if not found
    or v_settings.monthly_price is null
    or v_settings.monthly_price <= 0
    or v_settings.currency is null
    or nullif(trim(v_settings.payment_instructions), '') is null
  then
    raise exception 'Subscription payment instructions are not configured'
      using errcode = '55000';
  end if;

  new.monthly_price := v_settings.monthly_price;
  new.currency := v_settings.currency;
  return new;
end;
$;

drop trigger if exists payment_submission_prepare on public.payment_submissions;
create trigger payment_submission_prepare
before insert on public.payment_submissions
for each row execute function public.prepare_payment_submission();

revoke all on function public.prepare_payment_submission() from public, anon, authenticated;

alter table public.subscription_settings enable row level security;
alter table public.subscriptions enable row level security;
alter table public.payment_submissions enable row level security;
alter table public.admin_audit_logs enable row level security;

revoke all on public.subscription_settings from anon, authenticated;
revoke all on public.subscriptions from anon, authenticated;
revoke all on public.payment_submissions from anon, authenticated;
revoke all on public.admin_audit_logs from anon, authenticated;

grant select on public.subscription_settings to authenticated;
grant update (monthly_price, currency, payment_instructions)
  on public.subscription_settings to authenticated;

grant select on public.subscriptions to authenticated;

grant select on public.payment_submissions to authenticated;
grant insert (user_id, payment_reference, payment_note)
  on public.payment_submissions to authenticated;

grant select on public.admin_audit_logs to authenticated;

drop policy if exists "Authenticated users read subscription settings"
  on public.subscription_settings;
create policy "Authenticated users read subscription settings"
  on public.subscription_settings for select to authenticated
  using (true);

drop policy if exists "Admins update subscription settings"
  on public.subscription_settings;
create policy "Admins update subscription settings"
  on public.subscription_settings for update to authenticated
  using (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  )
  with check (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  );

drop policy if exists "Users read own subscription"
  on public.subscriptions;
create policy "Users read own subscription"
  on public.subscriptions for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists "Admins read all subscriptions"
  on public.subscriptions;
create policy "Admins read all subscriptions"
  on public.subscriptions for select to authenticated
  using (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  );

drop policy if exists "Users read own payment submissions"
  on public.payment_submissions;
create policy "Users read own payment submissions"
  on public.payment_submissions for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists "Admins read all payment submissions"
  on public.payment_submissions;
create policy "Admins read all payment submissions"
  on public.payment_submissions for select to authenticated
  using (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  );

drop policy if exists "Users submit own payment reference"
  on public.payment_submissions;
create policy "Users submit own payment reference"
  on public.payment_submissions for insert to authenticated
  with check (user_id = (select auth.uid()));

drop policy if exists "Admins read audit logs"
  on public.admin_audit_logs;
create policy "Admins read audit logs"
  on public.admin_audit_logs for select to authenticated
  using (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  );


create or replace function public.audit_subscription_settings_change()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $
begin
  insert into public.admin_audit_logs (
    actor_user_id, event_type, entity_type, entity_id, details
  )
  values (
    auth.uid(),
    'subscription_settings_updated',
    'subscription_settings',
    'singleton',
    jsonb_build_object(
      'monthly_price', new.monthly_price,
      'currency', new.currency,
      'payment_instructions_changed', coalesce(new.payment_instructions, '') <> coalesce(old.payment_instructions, '')
    )
  );
  return new;
end;
$;

drop trigger if exists subscription_settings_audit_log on public.subscription_settings;
create trigger subscription_settings_audit_log
after update on public.subscription_settings
for each row execute function public.audit_subscription_settings_change();

revoke all on function public.audit_subscription_settings_change() from public, anon, authenticated;

create or replace function public.admin_review_payment(
  p_submission_id uuid,
  p_decision text,
  p_reason text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_actor uuid := auth.uid();
  v_submission public.payment_submissions%rowtype;
  v_subscription public.subscriptions%rowtype;
  v_now timestamptz := now();
begin
  if v_actor is null or not exists (
    select 1 from public.app_roles
    where user_id = v_actor and role = 'admin'
  ) then
    raise exception 'Administrator access required' using errcode = '42501';
  end if;

  if p_decision is null or p_decision not in ('approve', 'reject') then
    raise exception 'Decision must be approve or reject' using errcode = '22023';
  end if;

  if p_reason is not null and char_length(p_reason) > 1000 then
    raise exception 'Review reason is too long' using errcode = '22023';
  end if;

  select * into v_submission
  from public.payment_submissions
  where id = p_submission_id
  for update;

  if not found then
    raise exception 'Payment submission not found' using errcode = 'P0002';
  end if;

  if v_submission.status <> 'pending' then
    raise exception 'Payment submission has already been reviewed' using errcode = '55000';
  end if;

  update public.payment_submissions
  set status = case when p_decision = 'approve' then 'approved' else 'rejected' end,
      reviewed_at = v_now,
      reviewed_by = v_actor,
      review_reason = nullif(trim(p_reason), '')
  where id = p_submission_id;

  if p_decision = 'approve' then
    insert into public.subscriptions as current_subscription (
      user_id, status, starts_at, expires_at, updated_at, updated_by
    )
    values (
      v_submission.user_id, 'active', v_now, v_now + interval '1 month', v_now, v_actor
    )
    on conflict (user_id) do update
      set status = 'active',
          starts_at = case
            when current_subscription.status = 'active'
              and current_subscription.expires_at > v_now
            then current_subscription.starts_at
            else v_now
          end,
          expires_at = (
            case
              when current_subscription.status = 'active'
                and current_subscription.expires_at > v_now
              then current_subscription.expires_at
              else v_now
            end
          ) + interval '1 month',
          updated_at = v_now,
          updated_by = v_actor
    returning * into v_subscription;
  end if;

  insert into public.admin_audit_logs (
    actor_user_id, target_user_id, event_type, entity_type, entity_id, details
  )
  values (
    v_actor,
    v_submission.user_id,
    case when p_decision = 'approve' then 'payment_approved' else 'payment_rejected' end,
    'payment_submission',
    p_submission_id::text,
    jsonb_build_object(
      'decision', p_decision,
      'reason', nullif(trim(p_reason), ''),
      'payment_reference', v_submission.payment_reference,
      'monthly_price', v_submission.monthly_price,
      'currency', v_submission.currency
    )
  );

  return jsonb_build_object(
    'success', true,
    'decision', p_decision,
    'subscription_expires_at', v_subscription.expires_at
  );
end;
$$;

revoke all on function public.admin_review_payment(uuid, text, text) from public, anon;
grant execute on function public.admin_review_payment(uuid, text, text) to authenticated;
),
  status text not null default 'pending'
    check (status in ('pending', 'approved', 'rejected')),
  submitted_at timestamptz not null default now(),
  reviewed_at timestamptz,
  reviewed_by uuid references auth.users(id) on delete set null,
  review_reason text
    check (review_reason is null or char_length(review_reason) <= 1000)
);

create unique index if not exists payment_submissions_reference_ci
  on public.payment_submissions (lower(trim(payment_reference)));

create index if not exists payment_submissions_user_submitted
  on public.payment_submissions (user_id, submitted_at desc);

create table if not exists public.admin_audit_logs (
  id bigint generated always as identity primary key,
  actor_user_id uuid references auth.users(id) on delete set null,
  target_user_id uuid references auth.users(id) on delete set null,
  event_type text not null,
  entity_type text not null,
  entity_id text,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists admin_audit_logs_created_at
  on public.admin_audit_logs (created_at desc);


create or replace function public.set_subscription_settings_audit_fields()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $
begin
  new.updated_by := auth.uid();
  new.updated_at := now();
  return new;
end;
$;

drop trigger if exists subscription_settings_audit_fields on public.subscription_settings;
create trigger subscription_settings_audit_fields
before update on public.subscription_settings
for each row execute function public.set_subscription_settings_audit_fields();

revoke all on function public.set_subscription_settings_audit_fields() from public, anon, authenticated;

alter table public.subscription_settings enable row level security;
alter table public.subscriptions enable row level security;
alter table public.payment_submissions enable row level security;
alter table public.admin_audit_logs enable row level security;

revoke all on public.subscription_settings from anon, authenticated;
revoke all on public.subscriptions from anon, authenticated;
revoke all on public.payment_submissions from anon, authenticated;
revoke all on public.admin_audit_logs from anon, authenticated;

grant select on public.subscription_settings to authenticated;
grant update (monthly_price, currency, payment_instructions)
  on public.subscription_settings to authenticated;

grant select on public.subscriptions to authenticated;

grant select on public.payment_submissions to authenticated;
grant insert (user_id, payment_reference, payment_note)
  on public.payment_submissions to authenticated;

grant select on public.admin_audit_logs to authenticated;

drop policy if exists "Authenticated users read subscription settings"
  on public.subscription_settings;
create policy "Authenticated users read subscription settings"
  on public.subscription_settings for select to authenticated
  using (true);

drop policy if exists "Admins update subscription settings"
  on public.subscription_settings;
create policy "Admins update subscription settings"
  on public.subscription_settings for update to authenticated
  using (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  )
  with check (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  );

drop policy if exists "Users read own subscription"
  on public.subscriptions;
create policy "Users read own subscription"
  on public.subscriptions for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists "Admins read all subscriptions"
  on public.subscriptions;
create policy "Admins read all subscriptions"
  on public.subscriptions for select to authenticated
  using (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  );

drop policy if exists "Users read own payment submissions"
  on public.payment_submissions;
create policy "Users read own payment submissions"
  on public.payment_submissions for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists "Admins read all payment submissions"
  on public.payment_submissions;
create policy "Admins read all payment submissions"
  on public.payment_submissions for select to authenticated
  using (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  );

drop policy if exists "Users submit own payment reference"
  on public.payment_submissions;
create policy "Users submit own payment reference"
  on public.payment_submissions for insert to authenticated
  with check (user_id = (select auth.uid()));

drop policy if exists "Admins read audit logs"
  on public.admin_audit_logs;
create policy "Admins read audit logs"
  on public.admin_audit_logs for select to authenticated
  using (
    exists (
      select 1 from public.app_roles r
      where r.user_id = (select auth.uid()) and r.role = 'admin'
    )
  );


create or replace function public.audit_subscription_settings_change()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $
begin
  insert into public.admin_audit_logs (
    actor_user_id, event_type, entity_type, entity_id, details
  )
  values (
    auth.uid(),
    'subscription_settings_updated',
    'subscription_settings',
    'singleton',
    jsonb_build_object(
      'monthly_price', new.monthly_price,
      'currency', new.currency,
      'payment_instructions_changed', coalesce(new.payment_instructions, '') <> coalesce(old.payment_instructions, '')
    )
  );
  return new;
end;
$;

drop trigger if exists subscription_settings_audit_log on public.subscription_settings;
create trigger subscription_settings_audit_log
after update on public.subscription_settings
for each row execute function public.audit_subscription_settings_change();

revoke all on function public.audit_subscription_settings_change() from public, anon, authenticated;

create or replace function public.admin_review_payment(
  p_submission_id uuid,
  p_decision text,
  p_reason text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_actor uuid := auth.uid();
  v_submission public.payment_submissions%rowtype;
  v_subscription public.subscriptions%rowtype;
  v_now timestamptz := now();
begin
  if v_actor is null or not exists (
    select 1 from public.app_roles
    where user_id = v_actor and role = 'admin'
  ) then
    raise exception 'Administrator access required' using errcode = '42501';
  end if;

  if p_decision is null or p_decision not in ('approve', 'reject') then
    raise exception 'Decision must be approve or reject' using errcode = '22023';
  end if;

  if p_reason is not null and char_length(p_reason) > 1000 then
    raise exception 'Review reason is too long' using errcode = '22023';
  end if;

  select * into v_submission
  from public.payment_submissions
  where id = p_submission_id
  for update;

  if not found then
    raise exception 'Payment submission not found' using errcode = 'P0002';
  end if;

  if v_submission.status <> 'pending' then
    raise exception 'Payment submission has already been reviewed' using errcode = '55000';
  end if;

  update public.payment_submissions
  set status = case when p_decision = 'approve' then 'approved' else 'rejected' end,
      reviewed_at = v_now,
      reviewed_by = v_actor,
      review_reason = nullif(trim(p_reason), '')
  where id = p_submission_id;

  if p_decision = 'approve' then
    insert into public.subscriptions as current_subscription (
      user_id, status, starts_at, expires_at, updated_at, updated_by
    )
    values (
      v_submission.user_id, 'active', v_now, v_now + interval '1 month', v_now, v_actor
    )
    on conflict (user_id) do update
      set status = 'active',
          starts_at = case
            when current_subscription.status = 'active'
              and current_subscription.expires_at > v_now
            then current_subscription.starts_at
            else v_now
          end,
          expires_at = (
            case
              when current_subscription.status = 'active'
                and current_subscription.expires_at > v_now
              then current_subscription.expires_at
              else v_now
            end
          ) + interval '1 month',
          updated_at = v_now,
          updated_by = v_actor
    returning * into v_subscription;
  end if;

  insert into public.admin_audit_logs (
    actor_user_id, target_user_id, event_type, entity_type, entity_id, details
  )
  values (
    v_actor,
    v_submission.user_id,
    case when p_decision = 'approve' then 'payment_approved' else 'payment_rejected' end,
    'payment_submission',
    p_submission_id::text,
    jsonb_build_object(
      'decision', p_decision,
      'reason', nullif(trim(p_reason), ''),
      'payment_reference', v_submission.payment_reference
    )
  );

  return jsonb_build_object(
    'success', true,
    'decision', p_decision,
    'subscription_expires_at', v_subscription.expires_at
  );
end;
$$;

revoke all on function public.admin_review_payment(uuid, text, text) from public, anon;
grant execute on function public.admin_review_payment(uuid, text, text) to authenticated;
