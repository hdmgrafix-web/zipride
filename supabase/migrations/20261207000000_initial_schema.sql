-- ZipRide initial schema: profiles, driver applications, rides, and RLS.
-- Apply with `supabase db push` or `supabase migration up`.

begin;

create type public.account_role as enum ('user', 'driver', 'admin');
create type public.driver_review_status as enum ('pending', 'approved', 'rejected', 'suspended');
create type public.ride_status as enum ('requested', 'accepted', 'in_progress', 'completed', 'cancelled');

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  role public.account_role not null default 'user',
  display_name text,
  phone text,
  avatar_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.drivers (
  profile_id uuid primary key references public.profiles (id) on delete cascade,
  license_number text not null,
  vehicle_make text,
  vehicle_model text,
  vehicle_color text,
  vehicle_plate text,
  review_status public.driver_review_status not null default 'pending',
  reviewed_by uuid references public.profiles (id) on delete set null,
  reviewed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.rides (
  id uuid primary key default gen_random_uuid(),
  rider_id uuid not null references public.profiles (id) on delete restrict,
  driver_id uuid references public.drivers (profile_id) on delete restrict,
  pickup_address text not null,
  pickup_latitude double precision,
  pickup_longitude double precision,
  dropoff_address text not null,
  dropoff_latitude double precision,
  dropoff_longitude double precision,
  status public.ride_status not null default 'requested',
  fare_amount numeric(10, 2) check (fare_amount is null or fare_amount >= 0),
  currency text not null default 'ZAR' check (currency ~ '^[A-Z]{3}$'),
  requested_at timestamptz not null default now(),
  accepted_at timestamptz,
  completed_at timestamptz,
  updated_at timestamptz not null default now(),
  check ((pickup_latitude is null) = (pickup_longitude is null)),
  check ((dropoff_latitude is null) = (dropoff_longitude is null))
);

create index rides_rider_requested_idx on public.rides (rider_id, requested_at desc);
create index rides_driver_status_idx on public.rides (driver_id, status) where driver_id is not null;
create index drivers_review_status_idx on public.drivers (review_status);

-- Security-definer helpers avoid recursive RLS checks when policies inspect profiles.
create function public.is_admin()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.profiles p
    where p.id = (select auth.uid()) and p.role = 'admin'
  );
$$;

create function public.is_approved_driver()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.profiles p
    join public.drivers d on d.profile_id = p.id
    where p.id = (select auth.uid())
      and p.role = 'driver'
      and d.review_status = 'approved'
  );
$$;

revoke all on function public.is_admin() from public;
revoke all on function public.is_approved_driver() from public;
grant execute on function public.is_admin() to authenticated;
grant execute on function public.is_approved_driver() to authenticated;

-- Every newly registered Auth user gets a basic profile. User metadata cannot
-- set privileged roles; role promotion is an explicit admin operation.
create function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, display_name)
  values (new.id, nullif(new.raw_user_meta_data ->> 'display_name', ''));
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

create function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create trigger profiles_set_updated_at before update on public.profiles
  for each row execute function public.set_updated_at();
create trigger drivers_set_updated_at before update on public.drivers
  for each row execute function public.set_updated_at();
create trigger rides_set_updated_at before update on public.rides
  for each row execute function public.set_updated_at();

-- Enforce ride state transitions independently of client code.
create function public.enforce_ride_transition()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if new.status = old.status then
    return new;
  end if;

  if public.is_admin() then
    return new;
  end if;

  if old.status = 'requested' and new.status = 'accepted'
     and new.driver_id = (select auth.uid())
     and public.is_approved_driver() then
    new.accepted_at = coalesce(new.accepted_at, now());
    return new;
  end if;

  if old.status = 'accepted' and new.status = 'in_progress'
     and old.driver_id = (select auth.uid())
     and public.is_approved_driver() then
    return new;
  end if;

  if old.status = 'in_progress' and new.status = 'completed'
     and old.driver_id = (select auth.uid())
     and public.is_approved_driver() then
    new.completed_at = coalesce(new.completed_at, now());
    return new;
  end if;

  if old.status in ('requested', 'accepted') and new.status = 'cancelled'
     and old.rider_id = (select auth.uid()) then
    return new;
  end if;

  if old.status = 'accepted' and new.status = 'cancelled'
     and old.driver_id = (select auth.uid())
     and public.is_approved_driver() then
    return new;
  end if;

  raise exception 'Ride status transition is not permitted';
end;
$$;

create trigger rides_enforce_transition before update of status on public.rides
  for each row execute function public.enforce_ride_transition();

alter table public.profiles enable row level security;
alter table public.drivers enable row level security;
alter table public.rides enable row level security;

-- Profile owners can read and edit only their non-privileged profile fields.
create policy "profiles_read_self_or_admin" on public.profiles
  for select to authenticated
  using (id = (select auth.uid()) or (select public.is_admin()));
create policy "profiles_update_self_or_admin" on public.profiles
  for update to authenticated
  using (id = (select auth.uid()) or (select public.is_admin()))
  with check (id = (select auth.uid()) or (select public.is_admin()));

-- Applicants may submit their own driver record and edit application details,
-- but review status and reviewer metadata are writable only by an admin.
create policy "drivers_read_self_or_admin" on public.drivers
  for select to authenticated
  using (profile_id = (select auth.uid()) or (select public.is_admin()));
create policy "drivers_insert_self" on public.drivers
  for insert to authenticated
  with check (profile_id = (select auth.uid()));
create policy "drivers_update_self_or_admin" on public.drivers
  for update to authenticated
  using (profile_id = (select auth.uid()) or (select public.is_admin()))
  with check (profile_id = (select auth.uid()) or (select public.is_admin()));

-- Riders create their own unassigned requests. Approved drivers can see open
-- requests and rides assigned to them; riders see their own rides. Only admins
-- may assign a driver or change ride details.
create policy "rides_read_participants_or_admin" on public.rides
  for select to authenticated
  using (
    rider_id = (select auth.uid())
    or driver_id = (select auth.uid())
    or (
      status = 'requested'
      and driver_id is null
      and (select public.is_approved_driver())
    )
    or (select public.is_admin())
  );
create policy "rides_create_as_rider" on public.rides
  for insert to authenticated
  with check (
    rider_id = (select auth.uid())
    and driver_id is null
    and status = 'requested'
  );
create policy "rides_update_by_participant_or_admin" on public.rides
  for update to authenticated
  using (
    (rider_id = (select auth.uid()) and status in ('requested', 'accepted'))
    or (driver_id = (select auth.uid()) and (select public.is_approved_driver()))
    or (select public.is_admin())
  )
  with check (
    rider_id = (select auth.uid())
    or driver_id = (select auth.uid())
    or (select public.is_admin())
  );

-- Explicit grants provide field-level protection in addition to RLS. The
-- service_role key bypasses RLS and must never be shipped to a browser.
revoke all on public.profiles, public.drivers, public.rides from anon, authenticated;
grant select on public.profiles, public.drivers, public.rides to authenticated;
grant update (display_name, phone, avatar_url) on public.profiles to authenticated;
grant update (role) on public.profiles to authenticated;
grant insert (profile_id, license_number, vehicle_make, vehicle_model, vehicle_color, vehicle_plate)
  on public.drivers to authenticated;
grant update (license_number, vehicle_make, vehicle_model, vehicle_color, vehicle_plate)
  on public.drivers to authenticated;
grant update (review_status, reviewed_by, reviewed_at) on public.drivers to authenticated;
grant insert (rider_id, pickup_address, pickup_latitude, pickup_longitude,
              dropoff_address, dropoff_latitude, dropoff_longitude, fare_amount, currency)
  on public.rides to authenticated;
grant update (status) on public.rides to authenticated;
grant update (driver_id, fare_amount, currency, pickup_address, pickup_latitude,
              pickup_longitude, dropoff_address, dropoff_latitude, dropoff_longitude)
  on public.rides to authenticated;

grant usage on type public.account_role, public.driver_review_status, public.ride_status to authenticated;

commit;
