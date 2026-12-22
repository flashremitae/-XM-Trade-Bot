create or replace function public.admin_review_payment_server(
  p_actor uuid,
  p_submission_id uuid,
  p_decision text,
  p_reason text default null
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_submission public.payment_submissions%rowtype;
  v_subscription public.subscriptions%rowtype;
  v_now timestamptz := now();
begin
  if p_actor is null or not exists (
    select 1 from public.app_roles
    where user_id = p_actor and role = 'admin'
  ) then
    raise exception 'Administrator access required' using errcode = '42501';
  end if;
  if p_decision is null or p_decision not in ('approve', 'reject') then
    raise exception 'Decision must be approve or reject' using errcode = '22023';
  end if;
  if p_reason is not null and char_length(p_reason) > 1000 then
    raise exception 'Review reason is too long' using errcode = '22023';
  end if;
  select * into v_submission from public.payment_submissions
  where id = p_submission_id for update;
  if not found then raise exception 'Payment submission not found' using errcode = 'P0002'; end if;
  if v_submission.status <> 'pending' then
    raise exception 'Payment submission has already been reviewed' using errcode = '55000';
  end if;
  update public.payment_submissions
  set status = case when p_decision = 'approve' then 'approved' else 'rejected' end,
      reviewed_at = v_now, reviewed_by = p_actor,
      review_reason = nullif(trim(p_reason), '')
  where id = p_submission_id;
  if p_decision = 'approve' then
    insert into public.subscriptions as current_subscription
      (user_id, status, starts_at, expires_at, updated_at, updated_by)
    values (v_submission.user_id, 'active', v_now, v_now + interval '1 month', v_now, p_actor)
    on conflict (user_id) do update
      set status = 'active',
          starts_at = case when current_subscription.status = 'active'
            and current_subscription.expires_at > v_now
            then current_subscription.starts_at else v_now end,
          expires_at = (case when current_subscription.status = 'active'
            and current_subscription.expires_at > v_now
            then current_subscription.expires_at else v_now end) + interval '1 month',
          updated_at = v_now, updated_by = p_actor
    returning * into v_subscription;
  end if;
  insert into public.admin_audit_logs
    (actor_user_id, target_user_id, event_type, entity_type, entity_id, details)
  values (
    p_actor, v_submission.user_id,
    case when p_decision = 'approve' then 'payment_approved' else 'payment_rejected' end,
    'payment_submission', p_submission_id::text,
    jsonb_build_object('decision', p_decision, 'reason', nullif(trim(p_reason), ''),
      'payment_reference', v_submission.payment_reference,
      'monthly_price', v_submission.monthly_price, 'currency', v_submission.currency)
  );
  return jsonb_build_object('success', true, 'decision', p_decision,
    'subscription_expires_at', v_subscription.expires_at);
end;
$$;

revoke all on function public.admin_review_payment(uuid, text, text) from public, anon, authenticated;
revoke all on function public.admin_review_payment_server(uuid, uuid, text, text) from public, anon, authenticated;
grant execute on function public.admin_review_payment_server(uuid, uuid, text, text) to service_role;
