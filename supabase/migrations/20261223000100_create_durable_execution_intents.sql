-- Durable, idempotent demo execution intents. No broker orders are submitted by this migration.
create table if not exists public.execution_intents (
    id uuid primary key default gen_random_uuid(),
    idempotency_key text not null unique check (length(btrim(idempotency_key)) between 8 and 200),
    signal_id uuid,
    environment text not null default 'demo' check (environment = 'demo'),
    broker_server text not null default 'XMGlobalMU-MT5 2' check (broker_server = 'XMGlobalMU-MT5 2'),
    symbol text not null,
    direction text not null check (direction in ('BUY', 'SELL')),
    payload jsonb not null check (jsonb_typeof(payload) = 'object'),
    status text not null default 'queued'
        check (status in ('queued','claimed','dry_run','rejected','submitted','filled','unknown','cancelled','expired')),
    attempt_count integer not null default 0 check (attempt_count >= 0),
    claimed_by text,
    lease_until timestamptz,
    expires_at timestamptz not null,
    broker_order_id bigint,
    broker_deal_id bigint,
    executor_result jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    submitted_at timestamptz,
    completed_at timestamptz,
    constraint execution_intents_expiry_after_create check (expires_at > created_at)
);

create index if not exists execution_intents_claim_idx
    on public.execution_intents (status, lease_until, created_at);
create index if not exists execution_intents_signal_idx
    on public.execution_intents (signal_id);

alter table public.execution_intents enable row level security;
revoke all on table public.execution_intents from public, anon, authenticated;
grant all on table public.execution_intents to service_role;

create or replace function public.enqueue_execution_intent(
    p_idempotency_key text,
    p_signal_id uuid,
    p_symbol text,
    p_direction text,
    p_payload jsonb,
    p_expires_at timestamptz
)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
    v_row public.execution_intents;
begin
    if p_symbol not in ('GOLD','SILVER','BTCUSD','ETHUSD','GER40Cash','US100Cash','US30Cash') then
        raise exception 'Unsupported XM symbol';
    end if;
    if p_direction not in ('BUY','SELL') then
        raise exception 'Unsupported direction';
    end if;
    if p_expires_at <= now() or p_expires_at > now() + interval '15 minutes' then
        raise exception 'Intent expiry must be within the next 15 minutes';
    end if;
    if jsonb_typeof(p_payload) <> 'object' then
        raise exception 'Intent payload must be a JSON object';
    end if;

    insert into public.execution_intents (
        idempotency_key, signal_id, symbol, direction, payload, expires_at
    )
    values (
        p_idempotency_key, p_signal_id, p_symbol, p_direction, p_payload, p_expires_at
    )
    on conflict (idempotency_key) do nothing;

    select * into v_row
    from public.execution_intents
    where idempotency_key = p_idempotency_key;

    if v_row.symbol <> p_symbol
       or v_row.direction <> p_direction
       or v_row.signal_id is distinct from p_signal_id
       or v_row.payload <> p_payload then
        raise exception 'Idempotency key was already used for a different intent';
    end if;

    return to_jsonb(v_row);
end;
$$;

create or replace function public.claim_execution_intent(
    p_worker_id text,
    p_lease_seconds integer default 30
)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
    v_id uuid;
    v_row public.execution_intents;
begin
    if length(btrim(p_worker_id)) < 3 or length(p_worker_id) > 120 then
        raise exception 'Invalid worker id';
    end if;
    if p_lease_seconds < 10 or p_lease_seconds > 120 then
        raise exception 'Invalid lease duration';
    end if;

    select id into v_id
    from public.execution_intents
    where expires_at > now()
      and (status = 'queued' or (status = 'claimed' and lease_until < now()))
    order by created_at
    limit 1
    for update skip locked;

    if v_id is null then
        return null;
    end if;

    update public.execution_intents
    set status = 'claimed',
        claimed_by = p_worker_id,
        lease_until = now() + make_interval(secs => p_lease_seconds),
        attempt_count = attempt_count + 1,
        updated_at = now()
    where id = v_id
    returning * into v_row;

    return to_jsonb(v_row);
end;
$$;

create or replace function public.ack_execution_intent(
    p_intent_id uuid,
    p_worker_id text,
    p_status text,
    p_result jsonb default '{}'::jsonb
)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
    v_row public.execution_intents;
begin
    if p_status not in ('dry_run','rejected','unknown') then
        raise exception 'This executor phase only permits dry_run, rejected, or unknown acknowledgements';
    end if;

    update public.execution_intents
    set status = p_status,
        executor_result = coalesce(p_result, '{}'::jsonb),
        lease_until = null,
        updated_at = now(),
        completed_at = now()
    where id = p_intent_id
      and status = 'claimed'
      and claimed_by = p_worker_id
    returning * into v_row;

    if not found then
        raise exception 'Intent is not claimed by this worker';
    end if;

    return to_jsonb(v_row);
end;
$$;

revoke all on function public.enqueue_execution_intent(text, uuid, text, text, jsonb, timestamptz) from public, anon, authenticated;
revoke all on function public.claim_execution_intent(text, integer) from public, anon, authenticated;
revoke all on function public.ack_execution_intent(uuid, text, text, jsonb) from public, anon, authenticated;
grant execute on function public.enqueue_execution_intent(text, uuid, text, text, jsonb, timestamptz) to service_role;
grant execute on function public.claim_execution_intent(text, integer) to service_role;
grant execute on function public.ack_execution_intent(uuid, text, text, jsonb) to service_role;
