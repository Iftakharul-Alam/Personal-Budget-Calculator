# Personal Budget Calculator

An offline Python Tkinter desktop application for income and expense tracking, monthly budgets, savings goals, spending charts, and CSV export.

## Requirements

- Python 3.10 or newer
- Tkinter (included in many Python installations; on Debian/Ubuntu install `python3-tk` if missing)
- No third-party packages

## Run

```bash
python personal_budget_calculator.py
```

## How to use

1. Choose a month using `YYYY-MM` and click **Load Month**.
2. Open **Transactions** to add income and expenses. Use valid ISO dates (`YYYY-MM-DD`) and positive amounts.
3. Open **Budgets** to set category limits for the selected month.
4. Open **Dashboard** for spending, savings, and 50/30/20 guidance.
5. Open **Settings & Export** to change the displayed currency symbol, set a savings goal, and export a month's transactions to CSV.

## Storage and privacy

Data is stored locally in `budget.db` alongside the Python script. Back up this file to preserve your records. Currency symbols do not convert amounts. Use one currency per database. Amounts are stored as integer cents. No network access is required.

## Notes

The dashboard charts are drawn with Tkinter Canvas. The 50/30/20 guideline groups Housing, Food, Transport, Utilities, and Health as needs; all other expense categories are considered wants. This is a simple planning model, not financial advice. The savings figure is income minus expenses, not necessarily money deposited in a savings account.
