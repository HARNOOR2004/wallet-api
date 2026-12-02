import os
import sqlite3


DEFAULT_DB_PATH = "wallet.db"


def database_path() -> str:
    return os.environ.get("WALLET_DB_PATH", DEFAULT_DB_PATH)


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(
        database_path(),
        isolation_level=None,
        timeout=5,
        check_same_thread=False,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database() -> None:
    connection = connect()
    try:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY,
                balance_paise INTEGER NOT NULL DEFAULT 0
                    CHECK (balance_paise >= 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS transfers (
                id INTEGER PRIMARY KEY,
                from_account_id INTEGER NOT NULL REFERENCES accounts(id),
                to_account_id INTEGER NOT NULL REFERENCES accounts(id),
                amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK (from_account_id <> to_account_id)
            );
            """
        )
    finally:
        connection.close()
