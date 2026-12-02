# Wallet API

A small FastAPI wallet service. Balances and transfer amounts are integer paise; the service uses SQLite for persistence.

## Run

Install dependencies into the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The database defaults to `wallet.db` in the working directory. Set `WALLET_DB_PATH` to use another file. The local database is gitignored.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Tests each use a temporary database.

## API examples

Create two accounts:

```powershell
curl.exe -X POST http://127.0.0.1:8000/accounts
curl.exe -X POST http://127.0.0.1:8000/accounts
```

Deposit 1,000 paise into account 1:

```powershell
curl.exe -X POST http://127.0.0.1:8000/accounts/1/deposits -H "Content-Type: application/json" -d '{"amount_paise":1000}'
```

Transfer 250 paise from account 1 to account 2, then read the balance:

```powershell
curl.exe -X POST http://127.0.0.1:8000/transfers -H "Content-Type: application/json" -d '{"from_account_id":1,"to_account_id":2,"amount_paise":250}'
curl.exe http://127.0.0.1:8000/accounts/1
```

Invalid amounts return 422, missing accounts return 404, and transfers with insufficient funds return 409. Amounts must be positive integers no greater than 1,000,000,000,000 paise.

## One thing I'd change

For a larger service, I would add idempotency keys and a ledger for deposits as well as transfers, so clients can safely retry requests and every balance change has an audit record.
