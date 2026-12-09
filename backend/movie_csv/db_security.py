"""Keep Supabase's auto-generated Data API (PostgREST) locked out of our tables.

Supabase exposes every table in the `public` schema over its REST API to the
`anon` and `authenticated` roles. This app never uses that API; Django talks to
Postgres directly as the table owner. Enabling Row-Level Security with no
policies denies those API roles every row, while the owner role Django uses is
unaffected (RLS is not FORCEd).

Run after every `migrate` so tables added by future migrations are covered too.
"""

ENABLE_RLS_SQL = """
DO $$
DECLARE r record;
BEGIN
    FOR r IN
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public' AND NOT rowsecurity
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', r.tablename);
    END LOOP;
END $$;
"""


def enable_rls_on_public_tables(using="default", **kwargs):
    from django.db import connections

    connection = connections[using]
    if connection.vendor != "postgresql":
        return
    with connection.cursor() as cursor:
        cursor.execute(ENABLE_RLS_SQL)
