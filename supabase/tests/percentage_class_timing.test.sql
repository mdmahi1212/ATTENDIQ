begin;
create extension if not exists pgtap;
select plan(8);

select is(public.class_seconds_for_percent(interval '90 minutes', 11.11), 600,
  '11.11% of a 90-minute class preserves the 10-minute present window');
select is(public.class_seconds_for_percent(interval '90 minutes', 33.33), 1800,
  '33.33% of a 90-minute class preserves the 30-minute late window');
select is(public.class_seconds_for_percent(interval '6 minutes', 11.11), 40,
  'present threshold scales to 40 seconds in a 6-minute demo');
select is(public.class_seconds_for_percent(interval '6 minutes', 5.56), 20,
  '5.56% count-check timing scales to 20 seconds in a 6-minute demo');
select is(public.class_minutes_for_percent(interval '90 minutes', 5.56), 5,
  'minute-based scheduler keeps the existing 5-minute interval for a 90-minute class');
select is(public.class_minutes_for_percent(interval '6 minutes', 5.56), 1,
  'short-demo scheduled timers retain a one-minute minimum');
select ok(
  exists (select 1 from pg_trigger where tgname = 'occupancy_samples_check_attendance' and not tgisinternal),
  'stable occupancy samples invoke count checks between the minute ticks'
);
select ok(
  position('Count does not match' in pg_get_functiondef('public.run_count_checks(uuid,timestamp with time zone)'::regprocedure)) > 0
  and position('open_verification_request(p_session, ''recheck''' in pg_get_functiondef('public.run_count_checks(uuid,timestamp with time zone)'::regprocedure)) = 0,
  'the final count check alerts the professor without automatically opening a student recheck'
);

select * from finish();
rollback;
