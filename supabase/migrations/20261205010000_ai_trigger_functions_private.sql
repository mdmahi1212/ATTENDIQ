-- The AI-review enqueue functions are trigger functions only; do not expose them as /rest/v1/rpc endpoints
-- (Supabase security advisor 0028/0029 after 20261202090000).
revoke all on function public.enqueue_ai_live_review() from public, anon, authenticated;
revoke all on function public.enqueue_ai_verification_review() from public, anon, authenticated;
revoke all on function public.enqueue_ai_final_review() from public, anon, authenticated;
