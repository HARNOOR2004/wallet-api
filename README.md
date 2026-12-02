# Wallet API

A small wallet service built with FastAPI and SQLite. Accounts hold a balance in integer paise, and money moves between them. A transfer can never take a balance below zero.

Built with Codex, from a plan I reviewed and pushed back on before any code was written.

## Run

Requires Python 3.10+ (tested on 3.12 and 3.14).

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The API is now at http://127.0.0.1:8000, with interactive docs at http://127.0.0.1:8000/docs.

Data is stored in `wallet.db` (gitignored) in the working directory, so it survives restarts. Set `WALLET_DB_PATH` to use a different file.

## Test

```bash
python -m pytest
```

Each test uses its own temporary database.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/accounts` | Create an account with a zero balance |
| GET | `/accounts/{id}` | Read an account and its balance |
| POST | `/accounts/{id}/deposits` | Deposit `amount_paise` |
| POST | `/transfers` | Move `amount_paise` from one account to another |

Status codes: invalid input (non-integer, zero, negative, over the cap, same account on both sides) returns 422, a missing account returns 404, and insufficient funds returns 409. Amounts must be integers from 1 to 1,000,000,000,000 paise.

Example:

```bash
curl -X POST http://127.0.0.1:8000/accounts
curl -X POST http://127.0.0.1:8000/accounts
curl -X POST http://127.0.0.1:8000/accounts/1/deposits -H "Content-Type: application/json" -d '{"amount_paise": 1000}'
curl -X POST http://127.0.0.1:8000/transfers -H "Content-Type: application/json" -d '{"from_account_id": 1, "to_account_id": 2, "amount_paise": 250}'
curl http://127.0.0.1:8000/accounts/1
```

## How transfers stay correct

- Amounts are integer paise everywhere. No floats.
- Each transfer runs in one `BEGIN IMMEDIATE` transaction, so the write lock is taken before anything is read or changed.
- The debit is a single conditional `UPDATE ... WHERE balance_paise >= amount`. If no row changes, the transfer is refused with 409 and rolled back.
- The database also enforces `balance_paise >= 0` as a second guard.
- Deposits are one atomic `UPDATE balance_paise = balance_paise + ?`, with no read-modify-write.

## Status

Done: the full core, a successful-transfer test, a refused-transfer test, validation tests, a concurrent-transfer test, and persistence across restarts.

The concurrency test starts the source account with 1,000 paise and fires 40 parallel transfers of 100. It asserts that exactly 10 succeed, 30 are refused with 409, the source ends at 0, and the total money across accounts is unchanged.

Not done: idempotency keys, and a deposit ledger.

## One thing I'd change

SQLite with `BEGIN IMMEDIATE` serializes every write, so this service has a single-writer bottleneck. It is correct, but it will not scale with heavy traffic. For real load I would move to Postgres and lock the two account rows with `SELECT ... FOR UPDATE` in a fixed order (lowest id first, to avoid deadlocks), so unrelated transfers can run in parallel.