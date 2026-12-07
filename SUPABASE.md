# Supabase backend foundation

This repository currently packages a static ZipRide frontend. The Supabase setup here adds the database foundation; it does not provision a hosted Supabase project or connect UI forms yet.

## Included

- `supabase/migrations/20261207000000_initial_schema.sql`: profiles, driver applications, ride requests, role and status types, indexes, profile creation trigger, and row-level access policies.
- `supabase/config.toml`: local Supabase CLI configuration.
- `.env.example`: placeholders for client-side project URL and publishable/anon key.

## Local development

1. Install Docker and the Supabase CLI.
2. Start the local stack: `supabase start`.
3. Apply migrations: `supabase db reset`.
4. Copy `.env.example` to `.env.local` and fill in the local URL and anon key printed by `supabase status`.

For a hosted project, link the project with `supabase link --project-ref YOUR_PROJECT_REF`, then apply with `supabase db push`. Configure Authentication redirect URLs in the Supabase dashboard for each deployed frontend URL.

## Data model and access

- `profiles` is created automatically for each Auth user. New users always receive role `user`; user-supplied Auth metadata cannot assign privileged roles.
- `drivers` holds driver application and vehicle details. A driver begins in `pending` review status. Admin approval and role promotion are explicit privileged operations.
- `rides` holds rider requests, optional assigned driver, trip status, pickup/dropoff, and fare. Database triggers constrain non-admin status transitions.
- RLS is enabled on all three tables. Users see their own profile and rides; drivers need approved status to see open rides and operate assigned rides; admins can manage records.
- Column grants prevent clients from changing profile roles, driver review fields, ride assignment, or trip details. Admin-only row policies still apply to those privileged columns.

## Admin bootstrap

Promote the first trusted account from the Supabase SQL Editor only after verifying its Auth UUID. For example:

```sql
update public.profiles
set role = 'admin'
where id = 'AUTH_USER_UUID';
```

Do not make this query callable from the public client. Admins can approve a driver application and promote the corresponding profile after manual verification:

```sql
begin;
update public.drivers
set review_status = 'approved', reviewed_by = auth.uid(), reviewed_at = now()
where profile_id = 'DRIVER_AUTH_USER_UUID';
update public.profiles set role = 'driver'
where id = 'DRIVER_AUTH_USER_UUID';
commit;
```

Run privileged setup in the dashboard SQL Editor while signed in as a project owner/admin, not from an untrusted browser session. Keep the Supabase service-role/secret key out of source control and all client bundles. The public anon/publishable key is designed for browser use only in combination with the included RLS policies.

## Frontend integration

The checked-in build script references an external source HTML file, and the repository does not include that editable application source. Once the source UI is available, add the Supabase JavaScript client there using `SUPABASE_URL` and `SUPABASE_ANON_KEY`; do not place secrets in static frontend code. Never treat a client-side role check as authorization—the database policies are the enforcement boundary.

## Important production follow-ups

Before handling real rides, validate the schema and policies in a Supabase project, configure email/phone authentication and redirect URLs, define driver identity/document verification and retention requirements, and have the ride/payment workflow reviewed. Do not store raw identity documents, payment card details, or passwords in these tables.
