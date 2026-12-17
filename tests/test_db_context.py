import os
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import Column, ForeignKey, Integer, MetaData, String, Table, create_engine


class DbContextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["DB_CONTEXT_DATA"] = self.tmp.name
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

    def test_list_and_search(self):
        from io import StringIO
        from contextlib import redirect_stdout

        buf = StringIO()
        with redirect_stdout(buf):
            code = self.main(["search", "shop", "customer"])
        self.assertEqual(code, 0)
        text = buf.getvalue()
        self.assertIn("orders.customer_id", text)
        self.assertIn("customers", text)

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


if __name__ == "__main__":
    unittest.main()
