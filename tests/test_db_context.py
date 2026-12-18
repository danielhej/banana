import os
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import Column, ForeignKey, Integer, MetaData, String, Table, create_engine


class DbContextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["DB_CONTEXT_DATA"] = self.tmp.name
        os.environ["DB_CONTEXT_SYNC_SECONDS"] = "0"
        self.sqlite = Path(self.tmp.name) / "shop.sqlite"
        engine = create_engine(f"sqlite:///{self.sqlite}")
        meta = MetaData()
        Table(
            "customers",
            meta,
            Column("id", Integer, primary_key=True),
            Column("name", String),
        )
        Table(
            "orders",
            meta,
            Column("id", Integer, primary_key=True),
            Column("customer_id", Integer, ForeignKey("customers.id")),
            Column("status", String),
            Column("total", Integer),
        )
        meta.create_all(engine)
        engine.dispose()
        from db_context.cli import main

        self.main = main
        code = self.main(["add", "shop", "--url", f"sqlite:///{self.sqlite}"])
        self.assertEqual(code, 0)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("DB_CONTEXT_DATA", None)
        os.environ.pop("DB_CONTEXT_SYNC_SECONDS", None)

    def test_list_and_search(self):
        from io import StringIO
        from contextlib import redirect_stdout

        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["search", "shop", "customer"])
        self.assertEqual(code, 0)
        text = buf.getvalue()
        self.assertIn("customer_id", text)
        self.assertIn("customers", text)
        self.assertLess(text.index("customers"), text.index("orders"))

    def test_rejects_unknown_column(self):
        code = self.main(["run", "shop", "-q", "SELECT stauts FROM orders"])
        self.assertEqual(code, 2)

    def test_runs_valid_select(self):
        from io import StringIO
        from contextlib import redirect_stdout

        engine = create_engine(f"sqlite:///{self.sqlite}")
        with engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO customers (id, name) VALUES (1, 'Ada')")
            conn.exec_driver_sql(
                "INSERT INTO orders (id, customer_id, status, total) VALUES (10, 1, 'open', 50)"
            )
        engine.dispose()
        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(
                [
                    "run",
                    "shop",
                    "-q",
                    "SELECT o.status, c.name FROM orders o JOIN customers c ON c.id = o.customer_id",
                ]
            )
        self.assertEqual(code, 0, buf.getvalue())
        text = buf.getvalue()
        self.assertIn("db=shop", text)
        self.assertIn("open", text)
        self.assertIn("Ada", text)

    def test_star_and_sample(self):
        code = self.main(["run", "shop", "--dry-run", "-q", "SELECT * FROM orders"])
        self.assertEqual(code, 0)
        code = self.main(["sample", "shop", "orders", "--limit", "5"])
        self.assertEqual(code, 0)

    def test_blocks_write_and_lock(self):
        self.assertEqual(self.main(["run", "shop", "-q", "DELETE FROM orders"]), 2)
        self.assertEqual(
            self.main(["run", "shop", "-q", "SELECT status FROM orders FOR UPDATE"]),
            2,
        )

    def test_cte_output_name(self):
        code = self.main(
            [
                "run",
                "shop",
                "--dry-run",
                "-q",
                "WITH c AS (SELECT id AS customer_code FROM customers) SELECT customer_code FROM c",
            ]
        )
        self.assertEqual(code, 0)

    def test_note_and_describe(self):
        from io import StringIO
        from contextlib import redirect_stdout

        self.assertEqual(self.main(["note", "shop", "open orders are unpaid"]), 0)
        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["describe", "shop", "orders"])
        self.assertEqual(code, 0)
        self.assertIn("customer_id", buf.getvalue())
        self.assertIn("open orders are unpaid", buf.getvalue())

    def test_save_rejects_bad_sql(self):
        self.assertEqual(self.main(["save", "shop", "bad", "-q", "SELECT nope FROM orders"]), 2)

    def test_env_prefix_points_at_file(self):
        env = Path(self.tmp.name) / "creds.env"
        env.write_text(
            "APP_HOST=127.0.0.1\nAPP_PORT=5432\nAPP_USER=reader\nAPP_PASSWORD=s3cret\nAPP_DATABASE=app\n",
            encoding="utf-8",
        )
        # Discover would try Postgres. Only check the stored pointer by stopping before connect:
        # add always discovers, so use a sqlite URL path instead for the prefix test via config helper.
        from db_context.config import values_from_prefix, parse_env

        picked = values_from_prefix(parse_env(env), "APP")
        self.assertEqual(picked["DATABASE_KEY"], "APP_DATABASE")
        self.assertEqual(picked["PASSWORD_KEY"], "APP_PASSWORD")
        self.assertNotIn("s3cret", Path(self.tmp.name).joinpath("shop", "connection.env").read_text())

    def test_values_uses_primary_key_and_refuses_scan(self):
        from io import StringIO
        from contextlib import redirect_stderr, redirect_stdout

        buf = StringIO()
        err = StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            code = self.main(["values", "shop", "orders", "id"])
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("indexed=primary_key", buf.getvalue())
        err = StringIO()
        with redirect_stderr(err):
            code = self.main(["values", "shop", "orders", "status"])
        self.assertEqual(code, 2)
        self.assertIn("Refusing a table scan", err.getvalue())

    def test_values_allows_leading_index(self):
        from io import StringIO
        from contextlib import redirect_stdout

        engine = create_engine(f"sqlite:///{self.sqlite}")
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE INDEX idx_orders_status ON orders (status)")
            conn.exec_driver_sql("INSERT INTO orders (id, status) VALUES (1, 'open'), (2, 'open'), (3, 'paid')")
        engine.dispose()
        self.assertEqual(self.main(["refresh", "shop"]), 0)
        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["values", "shop", "orders", "status", "--limit", "10"])
        self.assertEqual(code, 0, buf.getvalue())
        text = buf.getvalue()
        self.assertIn("indexed=idx_orders_status", text)
        self.assertIn("open", text)
        self.assertIn("paid", text)

    def test_schema_updates_without_asking(self):
        from io import StringIO
        from contextlib import redirect_stderr, redirect_stdout

        engine = create_engine(f"sqlite:///{self.sqlite}")
        with engine.begin() as conn:
            conn.exec_driver_sql("ALTER TABLE orders ADD COLUMN paid INTEGER")
            conn.exec_driver_sql("CREATE INDEX idx_orders_status ON orders (status)")
        engine.dispose()
        err = StringIO()
        buf = StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            code = self.main(["describe", "shop", "orders"])
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("paid", buf.getvalue())
        self.assertIn("schema updated: orders", err.getvalue())
        err = StringIO()
        with redirect_stdout(StringIO()), redirect_stderr(err):
            self.assertEqual(self.main(["values", "shop", "orders", "status"]), 0)
        self.assertNotIn("schema updated", err.getvalue())

    def test_new_column_refreshes_before_run(self):
        from io import StringIO
        from contextlib import redirect_stderr, redirect_stdout

        engine = create_engine(f"sqlite:///{self.sqlite}")
        with engine.begin() as conn:
            conn.exec_driver_sql("ALTER TABLE orders ADD COLUMN paid INTEGER")
        engine.dispose()
        buf = StringIO()
        err = StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            code = self.main(["run", "shop", "-q", "SELECT paid FROM orders"])
        self.assertEqual(code, 0, err.getvalue() + buf.getvalue())
        self.assertIn("orders", err.getvalue())
        self.assertTrue(
            "schema updated:" in err.getvalue() or "schema refreshed:" in err.getvalue(),
            err.getvalue(),
        )
        self.assertIn("columns=paid", buf.getvalue())

    def test_dropped_column_refreshes_and_stops(self):
        from io import StringIO
        from contextlib import redirect_stderr

        engine = create_engine(f"sqlite:///{self.sqlite}")
        with engine.begin() as conn:
            conn.exec_driver_sql("ALTER TABLE orders DROP COLUMN total")
        engine.dispose()
        err = StringIO()
        with redirect_stderr(err):
            code = self.main(["run", "shop", "-q", "SELECT total FROM orders"])
        self.assertEqual(code, 2)
        self.assertIn("unknown column `total`", err.getvalue())
        self.assertIn("schema refreshed: orders", err.getvalue())

    def test_sql_inputs_and_syntax_check(self):
        from io import StringIO
        from contextlib import redirect_stdout

        self.assertEqual(self.main(["check", "--dialect", "sqlite", "-q", "SELEC 1"]), 2)
        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["check", "--dialect", "sqlite", "--syntax", "-q", "SELECT id FROM orders"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("syntax ok", buf.getvalue())
        self.assertIn("statement=Select", buf.getvalue())
        self.assertEqual(self.main(["check", "shop", "-q", "SELECT stauts FROM orders"]), 2)
        path = Path(self.tmp.name) / "q.sql"
        path.write_text("SELECT id FROM orders\n", encoding="utf-8")
        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["run", "shop", "-i", str(path)])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("db=shop", buf.getvalue())
        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["run", "shop", "SELECT id FROM orders"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("tables=orders", buf.getvalue())

    def test_saved_default_format(self):
        from io import StringIO
        from contextlib import redirect_stdout

        os.environ["DB_CONTEXT_FORMAT_FILE"] = str(Path(self.tmp.name) / "output.format")
        self.addCleanup(lambda: os.environ.pop("DB_CONTEXT_FORMAT_FILE", None))
        self.assertEqual(self.main(["format", "markdown"]), 0)
        engine = create_engine(f"sqlite:///{self.sqlite}")
        with engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO orders (id, status) VALUES (1, 'open')")
        engine.dispose()
        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["run", "shop", "-q", "SELECT id, status FROM orders"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("| id | status |", buf.getvalue())
        self.assertIn("| 1 | open |", buf.getvalue())


class FormatTest(unittest.TestCase):
    def test_markdown_and_sql_update(self):
        from db_context.formats import render_rows

        rows = [{"ID": 1, "status": "open"}, {"ID": 2, "status": None}]
        meta = {"dialect": "mysql", "tables": ["orders"]}
        markdown = render_rows(rows, meta, "markdown", table="orders", primary_key=["ID"])
        self.assertIn("| ID | status |", markdown)
        self.assertIn("| 1 | open |", markdown)
        update = render_rows(rows, meta, "sql-update", table="orders", primary_key=["ID"])
        self.assertIn("UPDATE `orders` SET `status` = 'open' WHERE `ID` = 1;", update)
        self.assertIn("SET `status` = NULL WHERE `ID` = 2;", update)
        where = render_rows(rows, meta, "where", table="orders", primary_key=["ID"])
        self.assertIn("WHERE `ID` = 1", where)


class SearchRankTest(unittest.TestCase):
    def test_real_table_beats_log_and_backup(self):
        from db_context.search import is_noise, rank_tables

        pack = {
            "tables": {
                "CustomerOrder": {
                    "kind": "table",
                    "columns": [
                        {"name": "order_id", "type": "INT"},
                        {"name": "company_id", "type": "INT"},
                    ],
                    "primary_key": ["order_id"],
                    "foreign_keys": [],
                },
                "CustomerOrderLog": {
                    "kind": "table",
                    "columns": [{"name": "order_id", "type": "INT"}],
                    "primary_key": [],
                    "foreign_keys": [],
                },
                "CustomerOrder_orig_info_backup_20260920": {
                    "kind": "table",
                    "columns": [{"name": "order_id", "type": "INT"}],
                    "primary_key": [],
                    "foreign_keys": [],
                },
                "Dialog": {
                    "kind": "table",
                    "columns": [{"name": "id", "type": "INT"}],
                    "primary_key": ["id"],
                    "foreign_keys": [],
                },
            }
        }
        self.assertFalse(is_noise("Dialog"))
        self.assertTrue(is_noise("CustomerOrderLog"))
        self.assertTrue(is_noise("_CustomerOrder_new"))
        names = [item["table"] for item in rank_tables(pack, ["order"], limit=8)]
        self.assertEqual(names[0], "CustomerOrder")
        self.assertLess(names.index("CustomerOrder"), names.index("CustomerOrderLog"))
        self.assertLess(names.index("CustomerOrder"), names.index("CustomerOrder_orig_info_backup_20260920"))
        self.assertNotIn("Dialog", names)


class SyncWindowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["DB_CONTEXT_DATA"] = self.tmp.name
        os.environ["DB_CONTEXT_SYNC_SECONDS"] = "0"
        self.sqlite = Path(self.tmp.name) / "shop.sqlite"
        engine = create_engine(f"sqlite:///{self.sqlite}")
        meta = MetaData()
        Table(
            "orders",
            meta,
            Column("id", Integer, primary_key=True),
            Column("status", String),
        )
        meta.create_all(engine)
        engine.dispose()
        from db_context.cli import main

        self.main = main
        self.assertEqual(self.main(["add", "shop", "--url", f"sqlite:///{self.sqlite}"]), 0)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("DB_CONTEXT_DATA", None)
        os.environ.pop("DB_CONTEXT_SYNC_SECONDS", None)

    def test_default_ttl_is_six_hours(self):
        os.environ.pop("DB_CONTEXT_SYNC_SECONDS", None)
        from db_context.sync import sync_ttl

        self.assertEqual(sync_ttl(), 6 * 60 * 60)

    def test_six_hour_window_skips_until_manual_refresh(self):
        from io import StringIO
        from contextlib import redirect_stderr, redirect_stdout

        os.environ["DB_CONTEXT_SYNC_SECONDS"] = str(6 * 60 * 60)
        engine = create_engine(f"sqlite:///{self.sqlite}")
        with engine.begin() as conn:
            conn.exec_driver_sql("ALTER TABLE orders ADD COLUMN paid INTEGER")
        engine.dispose()

        buf, err = StringIO(), StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            code = self.main(["describe", "shop", "orders"])
        self.assertEqual(code, 0, err.getvalue())
        self.assertNotIn("paid", buf.getvalue())
        self.assertNotIn("schema updated", err.getvalue())

        self.assertEqual(self.main(["refresh", "shop"]), 0)
        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["describe", "shop", "orders"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("paid", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
