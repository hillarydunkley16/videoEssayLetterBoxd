from unittest import mock

from django.test import SimpleTestCase

from movie_csv import db_security


class EnableRlsTests(SimpleTestCase):
    def _fake_connection(self, vendor):
        conn = mock.MagicMock()
        conn.vendor = vendor
        return conn

    def test_enables_rls_on_postgres(self):
        conn = self._fake_connection("postgresql")
        with mock.patch("django.db.connections", {"default": conn}):
            db_security.enable_rls_on_public_tables(using="default")
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.execute.assert_called_once_with(db_security.ENABLE_RLS_SQL)

    def test_noop_on_sqlite(self):
        conn = self._fake_connection("sqlite")
        with mock.patch("django.db.connections", {"default": conn}):
            db_security.enable_rls_on_public_tables(using="default")
        conn.cursor.assert_not_called()

    def test_sql_targets_public_tables_without_rls(self):
        sql = db_security.ENABLE_RLS_SQL
        self.assertIn("schemaname = 'public'", sql)
        self.assertIn("NOT rowsecurity", sql)
        self.assertIn("ENABLE ROW LEVEL SECURITY", sql)
        self.assertNotIn("FORCE", sql)
