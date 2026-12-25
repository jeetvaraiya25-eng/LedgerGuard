# Financial ingestion

Authenticated uploads accept a bank statement, an accounting ledger, or invoices. The first formats are canonical CSV and JSON. There is no PDF, OCR, Excel, or bank-specific parser.

Sample files:

- `backend/samples/bank_statement.csv`
- `backend/samples/ledger.csv`
- `backend/samples/invoice.csv`
- `backend/samples/bank_statement.json`

`GET /samples/{filename}` returns those four names only. The names are a whitelist.

## CSV columns

Required: `record_id`, `booked_on`, `counterparty`, `reference`, `description`, `direction`. `currency` is required when a file is parsed without a workspace currency. During upload, a missing currency inherits the dataset workspace currency. An explicit code must be one of `USD`, `INR`, `EUR`, `GBP`, `AED`, `SGD`, `CAD`, or `AUD` and must match that workspace.

One of `amount` or `amount_cents` is required. Both together are rejected. `account_id` is required for a bank statement and rejected for a ledger or invoice. `raw_row_hash` is optional. An omitted hash is computed. A supplied hash that does not match the row is rejected. Unknown columns are rejected.

`amount` must be a decimal with exactly two digits after the point, such as `50.00`. It is converted with `Decimal`, then stored as integer cents. `50.00` is 5000 cents. Floats, thousands separators, currency symbols, and a missing fraction are rejected. `amount_cents` must be a positive integer. A digit string is accepted. A JSON number with a fraction is rejected.

Supported currency codes are `USD`, `INR`, `EUR`, `GBP`, `AED`, `SGD`, `CAD`, and `AUD`. All eight use two decimal minor units. `amount_cents` stores those integer minor units. `₹12,50,000.50` and `$1,250,000.50` are the same integer when the major amount is equal; the stored currency keeps the records distinct. LedgerGuard does not convert currencies. `booked_on` is `YYYY-MM-DD`. `direction` follows the cash-v1 books: invoice `credit`, bank `debit`, ledger `credit` for the demonstration rows. `record_id` is a short token. Duplicate record ids in one dataset are rejected. Duplicate raw-row hashes are stored and left for the matcher, so a duplicate scenario is not silently deleted.

Descriptions are stored as data. They are not executed.

## Limits

A file must be UTF-8, non-empty, and at most 1 MB. A file must contain 1 to 5000 records. The filename must match a plain `name.csv` or `name.json` with no slash, backslash, or surrounding space. A path such as `../secret.csv` is rejected.

If any row is invalid, the whole file is rejected. The error body lists `row`, `field`, and `message`. A validation failure is also written to the audit log before the error is returned. Invalid rows are not dropped.

## Sample dataset

`POST /workspaces/{workspace_id}/datasets/sample` creates a dataset in the caller's workspace.

The default body uses a six-row demonstration: one exact 5000-minor-unit trio for `INV-100`, and one shortfall where the bank and ledger are 4000 and the invoice is 10000 for `INV-200`. Counterparty is `Northwind Supplies`, the date is `2026-03-01`, the currency is the workspace currency, and the bank account is `SYN-100`. Sample downloads omit `currency`, so an upload inherits the workspace currency. An explicit code that does not match is still rejected.

`preset` may be `small` or `medium`. Those presets call the existing synthetic generator and drop the labels before the rows are stored. `large` stays a generator CLI option. Ground-truth labels are not returned by the dataset, record, run, or tool APIs.

## What a run may do with these rows

The worker loads the stored rows and calls the existing matcher, investigator, verifier, and integrity gate. It does not parse the file again and it does not send labels to the model. See [workers.md](workers.md) and [review-workflow.md](review-workflow.md).
