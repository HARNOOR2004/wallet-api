import sqlite3
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.db import connect, initialize_database


MAX_AMOUNT_PAISE = 1_000_000_000_000


class AmountRequest(BaseModel):
    model_config = ConfigDict(strict=True)

    amount_paise: Annotated[StrictInt, Field(gt=0, le=MAX_AMOUNT_PAISE)]


class TransferRequest(AmountRequest):
    from_account_id: StrictInt
    to_account_id: StrictInt


def get_connection():
    connection = connect()
    try:
        yield connection
    finally:
        connection.close()


Connection = Annotated[sqlite3.Connection, Depends(get_connection)]


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Wallet API", lifespan=lifespan)


@app.post("/accounts", status_code=201)
def create_account(connection: Connection):
    cursor = connection.execute("INSERT INTO accounts DEFAULT VALUES")
    return {"id": cursor.lastrowid, "balance_paise": 0}


@app.get("/accounts/{account_id}")
def read_account(account_id: int, connection: Connection):
    account = connection.execute(
        "SELECT id, balance_paise FROM accounts WHERE id = ?", (account_id,)
    ).fetchone()
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return dict(account)


@app.post("/accounts/{account_id}/deposits")
def deposit(account_id: int, request: AmountRequest, connection: Connection):
    account = connection.execute(
        """
        UPDATE accounts
        SET balance_paise = balance_paise + ?
        WHERE id = ?
        RETURNING id, balance_paise
        """,
        (request.amount_paise, account_id),
    ).fetchone()
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return dict(account)


@app.post("/transfers")
def transfer(request: TransferRequest, connection: Connection):
    if request.from_account_id == request.to_account_id:
        raise HTTPException(status_code=422, detail="Accounts must be different")

    try:
        connection.execute("BEGIN IMMEDIATE")
        source = connection.execute(
            "SELECT id FROM accounts WHERE id = ?", (request.from_account_id,)
        ).fetchone()
        destination = connection.execute(
            "SELECT id FROM accounts WHERE id = ?", (request.to_account_id,)
        ).fetchone()
        if source is None or destination is None:
            raise HTTPException(status_code=404, detail="Account not found")

        debit = connection.execute(
            """
            UPDATE accounts
            SET balance_paise = balance_paise - ?
            WHERE id = ? AND balance_paise >= ?
            """,
            (request.amount_paise, request.from_account_id, request.amount_paise),
        )
        if debit.rowcount != 1:
            raise HTTPException(status_code=409, detail="Insufficient funds")

        connection.execute(
            "UPDATE accounts SET balance_paise = balance_paise + ? WHERE id = ?",
            (request.amount_paise, request.to_account_id),
        )
        cursor = connection.execute(
            """
            INSERT INTO transfers (from_account_id, to_account_id, amount_paise)
            VALUES (?, ?, ?)
            """,
            (request.from_account_id, request.to_account_id, request.amount_paise),
        )
        connection.execute("COMMIT")
        return {"id": cursor.lastrowid, "amount_paise": request.amount_paise}
    except Exception:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
