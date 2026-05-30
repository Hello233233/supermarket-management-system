# Realistic Data Seed Design

## Goal

Add a Python command-line seed generator that connects to the configured SQL Server database and creates a large, realistic, repeatable supermarket business dataset for course demonstration, report screenshots, LAN testing, and final verification.

The generator must support:

- deterministic output through `--seed`;
- selectable scale through `--scale`;
- explicit `--mode clear` and `--mode append`;
- compatibility with the current Flask login, inventory, promotion, sales, reporting, and audit-log behavior.

## Scope

- Create a Python CLI seed script under `scripts/`.
- Read the same `.env` / SQL Server configuration used by the application.
- Generate data for the core business tables:
  - `Staff`
  - `Suppliers`
  - `Products`
  - `ProductBatches`
  - `Members`
  - `PromotionStrategies`
  - `Orders`
  - `OrderDetails`
  - `PromotionRelations`
  - `SystemLogs`
- Preserve `HelpDoc`; do not create or preserve database dictionary objects. Status and type display meanings live in Python enums, while SQL keeps only business columns and CHECK constraints.
- Use `sql/006_comprehensive_seed_data.sql` only as a schema, category, and constraint reference. The new script does not reuse 006 rows as its primary dataset.
- Produce a post-generation validation summary and fail with a non-zero exit code when critical generated-data invariants are violated.

## Non-Goals

- No SQL schema changes.
- No web UI changes.
- No changes to `sql/006_comprehensive_seed_data.sql`.
- No changes to the old `作业提交/` directory.
- No production-grade anonymized-data import.
- No formal load testing. The generated data is for functional realism and report demonstration, not benchmark certification.

## CLI Design

Primary command:

```powershell
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260527 --scale large --mode clear --yes
```

Options:

- `--seed <int>`: defaults to `20260527` when omitted. The same seed, scale, mode, and `--as-of` date must generate the same logical dataset.
- `--scale small|medium|large`: defaults to `large`.
- `--mode clear|append`: defaults to `clear` for final demonstration use.
- `--as-of YYYY-MM-DD`: defaults to the current local date. It anchors promotion status, expiry windows, and the 12-month sales period.
- `--batch-size <int>`: optional implementation detail for transaction commits during large order generation.
- `--yes`: required for destructive `clear` mode so accidental deletion is harder.

The script loads `.env` before creating the Flask app or building the SQLAlchemy connection. It must use the same SQL Server driver, host, database, user, password, and trust-certificate settings as the running application.

## Scale Profiles

The exact numbers may vary slightly when business rules require it, but each profile must target these ranges:

| Scale | Staff | Suppliers | Products | Batches | Members | Promotions | Orders | Order Details | System Logs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` | 8-12 | 8-12 | 60-100 | 150-300 | 200-400 | 15-25 | 800-1500 | 1800-4500 | 300-800 |
| `medium` | 12-16 | 20-30 | 180-280 | 500-900 | 1000-1600 | 35-45 | 5000-8000 | 13000-25000 | 1500-3000 |
| `large` | 20 | 40 | about 500 | about 1500 | about 3000 | 50 | about 20000 | about 50000-70000 | at least 5000 |

`large` is the main final-demonstration profile. It should be large enough to make pagination, filtering, charts, and inventory alerts meaningful without making the local SQL Server course environment impractical.

## Clear And Append Modes

### Clear Mode

`--mode clear` deletes generated and existing 006-style business data from core tables, then recreates a full coherent dataset. It must not delete `HelpDoc`; it must not create or depend on database dictionary objects.

Deletion order must follow foreign keys:

1. `PromotionRelations`
2. `OrderDetails`
3. `Orders`
4. `PromotionStrategies`
5. `ProductBatches`
6. `Products`
7. `Members`
8. `Suppliers`
9. `SystemLogs`
10. `Staff`

After deleting identity-backed tables, the script may reset identities for `PromotionRelations`, `OrderDetails`, and `SystemLogs` so local demos are easier to inspect. Identity reset is not required for correctness, but if implemented it must only touch these generated-data tables.

Clearing `Staff` is allowed only because the script immediately recreates login-compatible staff records before generating dependent rows.

### Append Mode

`--mode append` keeps existing data and inserts an additional generated batch with a deterministic ID prefix derived from the seed and run parameters. Append mode is experimental only. It must not complicate the main clear-mode generation path, and final demonstration data should use clear mode because it is easier to explain and reproduce.

Append mode must fail fast before inserting any rows if uniqueness cannot be guaranteed. This includes primary keys, unique keys, staff accounts, member phones, order IDs, product IDs, batch IDs, supplier IDs, strategy IDs, and any generated relation references.

Append mode must not partially insert data. If preflight checks detect any possible collision or ambiguous uniqueness condition, the script must stop with a clear error and leave the database unchanged.

## Staff And Login Compatibility

Because `Staff` is required by authentication, role checks, orders, and audit logs, the script must preserve known demo entry points after clear mode.

Required accounts:

| Account | Password | Role |
| --- | --- | --- |
| `admin01` | `password123` | 管理员 |
| `cashier01` | `password123` | 收银员 |
| `warehouse01` | `password123` | 仓库员 |
| `finance01` | `password123` | 财务 |

Passwords must be hashed through `app.utils.security.hash_password()` or the same hashing path used by application staff creation. The generator must not hard-code a new incompatible hash algorithm.

Additional generated staff may be added for sales and logs, but at least one active account for each role must always exist. The post-generation validation must verify that the four required accounts can be found, are active, and have the expected role values.

## Business Logic Boundary

The generator must not create transaction-looking data by manually inventing totals, discounts, stock deltas, member levels, or audit effects with unrelated rules.

The generator will directly create master data such as suppliers, products, batches, members, staff, and promotion strategies because those rows are mostly static reference data.

For transaction data, the generator will reuse the same core services and calculations as the application:

- `PromotionEngine.evaluate(..., when=transaction_time)` calculates totals, discounts, actual amounts, and applied promotions.
- `StockService.sell()` deducts shelf stock and records stock-sale audit logs.
- `PointsService.accrue()` adds points and updates member levels through `MemberLevelService`.
- Void request, approval, and rejection flows should use the existing void services where practical so status transitions, stock rollback, point rollback, and audit logs match the application.

The generator should not call `CheckoutService.checkout()` for every historical order because that service intentionally generates today's order IDs and timestamps. A realistic seed needs orders spread across a full year and more than 9999 orders in some runs. The seed script may create `Order`, `OrderDetail`, and `PromotionRelation` rows itself, but it must use the existing promotion, stock, and point services for the business effects around those rows.

## Historical Time Propagation

Historical order time must propagate through all service-generated side effects. The generated dataset must not contain orders dated across the past year while stock-sale logs, point-accrual logs, void-review logs, or supplemental audit logs all appear on the script execution date.

Current service capability at design time:

- `SystemRepository.add_log()` already accepts an optional `operation_time`.
- `AuditLogService.record()` does not yet expose an optional timestamp and currently records `datetime.utcnow()`.
- `StockService.sell()` does not yet accept a historical occurrence time for the stock-sale audit log.
- `PointsService.accrue()` does not yet accept a historical occurrence time for the points audit log.
- `VoidRequestService.submit()`, `VoidApprovalService.approve()`, and `VoidRejectionService.reject()` do not yet accept historical occurrence times for their audit logs.

The implementation may extend these services with optional timestamp parameters, such as `occurred_at` or `operation_time`, for seed and other controlled historical workflows. These parameters must default to `None` and preserve current production behavior when omitted. Normal web requests must continue to record current time without any caller changes.

Required propagation behavior:

- generated `Order.TransactionTime` is the source time for checkout-like effects;
- `StockService.sell(..., occurred_at=transaction_time)` records `stock.sale` logs at the order's historical sale time;
- `PointsService.accrue(..., occurred_at=transaction_time)` records `points.accrue` logs at the order's historical sale time;
- void request, approval, and rejection service calls receive explicit historical review times after the original sale time, for example sale time plus minutes, hours, or days depending on the simulated workflow;
- approved void rollback effects, including `stock.rollback_sale` and `points.rollback`, use the approval time rather than the script execution time;
- supplemental `SystemLogs` must be written with explicit historical `operation_time` values spread across the 12-month window.

The post-generation validation must verify that service-generated log timestamps align with the generated historical period. At minimum, the summary must report the minimum and maximum `SystemLogs.OperationTime` and fail if all service-generated logs collapse to the script execution date in a `large` run.

## Product And Batch Generation

Products should cover realistic supermarket categories such as dairy, bakery, beverages, snacks, grain and oil, fresh food, frozen food, household goods, personal care, stationery, and seasonal goods.

Product distribution must be uneven:

- a small number of high-frequency products appear in many orders;
- many normal products appear occasionally;
- some long-tail products have low sales or only stock records.

Batches must also be uneven:

- most products have 2-4 batches;
- fast-moving products may have more batches;
- slow-moving or historical products may have only one batch;
- some active batches are sellable;
- some batches are low-stock, near-expiry, expired, or archived to exercise inventory alerts and status display.

Stock must never become negative. The generator must allocate enough initial shelf stock for planned sales, then let `StockService.sell()` perform deductions. Expired or archived batches must not be selected for sellable order lines.

## Shelf Location Rules

Shelf locations must follow the current application parser in `StockService.normalize_shelf_location()`.

Allowed generated values:

- area: one of `A`, `B`, `C`, `D`, `H`, `R`, `S`;
- shelf number: `01` through `30`;
- shelf level: `01` through `07`;
- final format: `<AREA>-<SHELF>-<LEVEL>`, for example `A-01-01`.

The generator must not produce invalid locations such as `ABC-03-02`, `A-123456-23344`, `Z-01-01`, `A-31-01`, or `A-01-08`.

Generation should use a small helper that chooses from the legal Cartesian product and then validates every non-empty shelf location through `StockService.normalize_shelf_location()`.

The post-generation summary must include:

- total non-empty shelf locations;
- valid shelf locations;
- invalid shelf locations.

Invalid shelf location count must be `0`; otherwise the script fails.

## Order Time Distribution

`large` data must cover the most recent complete 12-month business window ending at `--as-of`. The intent is to make the sales report line charts meaningful at day, week, month, and year granularities.

Distribution requirements:

- orders span all 12 months in the window;
- month-level aggregation has data for every month;
- week-level aggregation has data for most weeks in the window;
- day-level aggregation has broad coverage rather than concentrating in one or a few days;
- weekends have higher traffic than weekdays;
- selected holidays, month starts, month ends, summer beverage demand, and winter hot-food or household demand may receive weighting;
- generated timestamps should include varied business hours instead of using midnight-only timestamps.

The exact simulated business story may be imperfect because the data is synthetic, but the generated report should have explainable trends rather than obvious clustering artifacts.

## Promotion Generation

`large` should generate exactly 50 promotion strategies unless a future implementation note changes this number.

Promotion types must include:

- `discount`;
- `reduction`;
- `bogo`.

Promotion scopes must include:

- product-specific promotions;
- order-threshold promotions;
- member-level promotions.

Promotion status distribution for `large` should be approximately:

- active now: about 28;
- not started: about 8;
- expired: about 10;
- disabled/inactive: about 4.

The script must derive these states using the same status semantics as `PromotionRepository.list_filtered()` and `PromotionAdminService.derive_business_status()`:

- inactive means `RecordStatus.INACTIVE`;
- not started means active record with `StartTime > as_of`;
- expired means active non-permanent record with `EndTime < as_of`;
- active means active record whose start/end window includes `as_of` or a permanent active record.

Promotion time windows must be planned together with the historical order distribution, not only with the final `as_of` status distribution.

Historical matching requirements:

- active-now promotions should have realistic start dates before `as_of`, not all start on the seed run date;
- expired promotions may and should be active during earlier parts of the 12-month order window so historical orders can naturally match them;
- not-started promotions must start after `as_of` and therefore must not match any generated historical order;
- inactive promotions may exist for page display and filtering, but transaction generation must not rely on them for discounts;
- product-specific, order-threshold, `bogo`, and member-level promotions must each have at least some historical orders whose `transaction_time` falls inside the promotion window and whose cart/member data can trigger the promotion.

Order carts should be generated so some multi-product and high-value orders naturally trigger active, historically-valid promotions. `PromotionRelations` must be created from the result of `PromotionEngine.evaluate(..., when=transaction_time)` rather than from a separate random rule.

## Order Status Distribution

Most generated orders should remain `OrderStatus.COMPLETED`.

`large` must also include at least several dozen refund/void-related orders, with each non-completed status represented:

- `PENDING_VOID`: at least 15;
- `VOIDED`: at least 15;
- `VOID_REJECTED`: at least 15.

Where practical, the generator should create these through existing void request, approval, and rejection services:

- completed order -> pending void;
- pending void -> voided;
- pending void -> void rejected.

Approved void orders must have stock and points rollback effects consistent with the application. Sales reports already exclude voided orders where appropriate, so this distribution helps verify status filters, review pages, badges, and report summaries.

## Members And Points

Members should include all defined levels from `MemberLevelService`: standard, bronze, silver, gold, platinum, and diamond.

Initial members may start with low or zero points, but transaction generation should use `PointsService.accrue()` so points and derived member levels remain consistent with current rules.

Member usage must be uneven:

- some members are frequent shoppers;
- many members have a few orders;
- some orders are non-member walk-in sales;
- high-level members should appear often enough to trigger member-level promotions.

The post-generation validation must verify that all generated member levels are known to `MemberLevelService`.

## System Logs

`SystemLogs` may be cleared and regenerated in clear mode because the goal is a coherent demonstration dataset.

Logs should come from two sources:

- real service calls such as stock sale, point accrual, void request, void approval, and void rejection;
- supplemental generated logs for login-like activity, inventory maintenance, report export, data backup, and staff operations.

Supplemental logs must use operation types and JSON-style descriptions compatible with the current system log page and filters. They should look like backend audit records rather than arbitrary prose rows.

The generated logs must be spread across the same 12-month period. Service-generated logs must use the historical operation time passed through the services described in the historical time propagation section, not the wall-clock time at which the seed script runs.

## Validation Summary

After generation, the script must print a concise validation summary. At minimum it must include:

- row counts for all generated core tables;
- required demo staff account check;
- legal shelf location count and illegal shelf location count;
- order date minimum and maximum;
- system log date minimum and maximum;
- day/week/month aggregation coverage counts;
- promotion business-status distribution;
- historical promotion hit distribution by promotion type and scope;
- order status distribution;
- member level distribution;
- count of negative stock rows, which must be `0`;
- count of invalid promotion relations, which must be `0`;
- count of order total mismatches beyond a small rounding tolerance, which must be `0`;
- count or warning status for service-generated logs outside the expected historical window;
- append or clear mode used;
- seed, scale, and as-of date used.

Critical validation failures must make the script exit with a non-zero status. Critical failures include:

- invalid shelf locations;
- missing required demo accounts;
- negative stock;
- unknown member levels;
- missing required order statuses;
- missing required promotion statuses;
- missing required historical promotion hits for discount, reduction, bogo, or member-level promotions in `large`;
- not-started promotions appearing in generated `PromotionRelations`;
- generated orders failing to cover the expected 12-month window in `large`;
- service-generated logs collapsing to the script execution date in `large`;
- mismatched order totals or promotion relation references.

## Error Handling

The script must fail early when:

- the target database is missing required core tables;
- SQL Server connection settings are incomplete or invalid;
- `--mode clear` is requested without `--yes`;
- append mode cannot guarantee unique IDs;
- validation detects critical invariants are broken.

Large generation can use chunked commits for practicality. If a later chunk fails, the error message must tell the user to rerun `--mode clear` for a clean deterministic regeneration.

## Testing

Automated tests should focus on deterministic generation and invariants without requiring SQL Server for every unit test.

Expected test coverage:

- same seed and scale produce the same generated IDs and counts in pure generator helpers;
- different seeds produce different but valid generated samples;
- shelf location generation only emits values accepted by `StockService.normalize_shelf_location()`;
- date distribution for `large` covers 12 months and has day/week/month aggregation data;
- promotion status planning includes active, not-started, expired, and inactive states;
- promotion time-window planning allows historical orders to hit expired and active-now promotions while preventing not-started promotions from matching generated historical orders;
- order status planning includes completed, pending void, voided, and void rejected;
- generated cart plans include single-item and multi-item orders;
- optional historical timestamp parameters preserve current default behavior when omitted;
- stock, points, and void workflow logs use supplied historical timestamps when provided;
- validation summary fails on injected invalid shelf locations, missing demo accounts, negative stock, and missing required status categories.

SQL Server integration verification can remain manual or opt-in, similar to the existing SQL Server smoke tests. The final implementation should document the exact command used to seed the local SQL Server database.

## Files

Expected implementation files:

- Create: `scripts/seed_realistic_data.py`
- Test: focused unit tests under `tests/unit/`
- Modify: `docs/operations.md` or a seed-data section in project documentation

No application route or template changes are expected unless implementation discovers an existing bug exposed by the generated data.

## Risks

The main implementation risk is generating data that is internally consistent but not consistent with the actual application services. The design reduces that risk by reusing promotion, stock, point, and void workflow services for transaction effects.

The second risk is generation time. `large` is intentionally substantial but still bounded for a local course environment. Chunked commits and scale profiles provide fallback options.

The third risk is destructive clear mode. The script must make this explicit and must preserve `HelpDoc` and fixed demo login accounts after regeneration without relying on database dictionary objects.

The fourth risk is report distortion from synthetic randomness. The generator should add enough seasonality and date coverage to make charts useful, while accepting that synthetic trends are illustrative rather than real business evidence.
