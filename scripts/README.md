# Scripts Usage

## Realistic Demo Seed Data

Run from the project root:

```powershell
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260528 --scale large --mode clear --as-of 2026-05-28 --yes
```

This command reads SQL Server settings from `.env`, clears and regenerates core business demo data, and preserves `HelpDoc` plus reference tables.

Generated login accounts:

```text
admin01 / password123
cashier01 / password123
warehouse01 / password123
finance01 / password123
```

Useful variants:

```powershell
# Faster smoke run with less data
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260528 --scale small --mode clear --as-of 2026-05-28 --yes

# Medium-size demo
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260528 --scale medium --mode clear --as-of 2026-05-28 --yes
```

Important options:

- `--seed`: repeatable random seed.
- `--scale`: `small`, `medium`, or `large`.
- `--mode clear`: final demo mode. Destructively clears generated business tables, then inserts fresh data in one transaction.
- `--mode append`: experimental preflight only. It checks identity conflicts and then stops before insertion.
- `--as-of`: anchor date for the 12-month order window, batches, promotions, and logs.
- `--yes`: required for destructive `clear` mode.

After the script finishes, check the printed validation summary. Any validation failure rolls back the generated data.

Full operational notes are in `docs/operations.md`.
