<!--
Sync Impact Report
- Version change: N/A -> 1.0.0
- Defined principles:
  - Principle I. Technology Stack Constraint
  - Principle II. RBAC Permission Control
  - Principle III. Batch-Based Inventory System
  - Principle IV. Transaction Consistency
  - Principle V. System Logging
- Added sections:
  - Development Workflow Principles
  - Governance
- Removed sections:
  - None
- Templates requiring updates:
  - pending: .specify/templates/plan-template.md
  - pending: .specify/templates/spec-template.md
  - pending: .specify/templates/tasks-template.md
- Follow-up TODOs:
  - None
-->
# Supermarket Project Constitution

## Core Principles

### Principle I. Technology Stack Constraint
The project MUST use a fixed and unified technology stack. The backend MUST be
implemented with Python and Flask. The frontend MUST be implemented with HTML,
CSS, and JavaScript, rendered through Jinja2 templates, and styled with
Bootstrap 5. The database MUST use SQL Server. No feature, subsystem, or
utility may introduce an alternative backend framework, frontend rendering
framework, CSS framework, or database engine without a formal constitution
amendment. This principle exists to control architectural complexity, reduce
integration cost, and ensure maintainable long-term delivery.

### Principle II. RBAC Permission Control
The system MUST implement role-based access control (RBAC) as a mandatory
security baseline. At minimum, the system MUST define and enforce the roles of
Administrator, Cashier, Warehouse Clerk, and Finance Staff. All protected
operations MUST be authorized on the server side, and no client-side visibility
rule may be treated as sufficient access control. Role permissions MUST be
explicitly mapped to business actions, endpoints, and sensitive data access.
Any new protected capability MUST declare its permitted roles before
implementation. This principle exists to prevent privilege escalation,
unauthorized data manipulation, and inconsistent security behavior.

### Principle III. Batch-Based Inventory System
All inventory records MUST be batch-based and MUST use BatchID as a core
tracking dimension. The inventory model MUST explicitly distinguish between
WarehouseStock and ShelfStock, and business logic MUST preserve that
distinction throughout stock intake, transfer, sale, return, adjustment, and
write-off operations. All inventory changes MUST be traceable, including the
source batch, quantity delta, stock location type, related business document,
operator, timestamp, and reason code where applicable. Aggregated inventory
views MAY be provided for reporting, but they MUST be derived from traceable
batch-level records rather than replacing them. This principle exists to ensure
reliable stock audits, reconciliation, spoilage analysis, and operational
accountability.

### Principle IV. Transaction Consistency
Order processing, inventory updates, and member points changes MUST remain
transactionally consistent. Any operation that affects more than one of these
domains MUST succeed or fail as a single atomic unit. A voided or cancelled
order MUST roll back both inventory effects and member points effects so that
no partial business state remains. Concurrency risks, duplicate submissions,
and failure recovery paths MUST be explicitly handled in service logic and data
access design. This principle exists to prevent overselling, incorrect points
balances, orphaned records, and financial discrepancies.

### Principle V. System Logging
All critical operations MUST be recorded in `SystemLogs`. Critical operations
include, at minimum, login and permission-related actions, order creation,
order voiding, inventory adjustments, stock transfers, promotion changes,
member points changes, and any administrative configuration updates. Each log
entry MUST record the actor, operation type, target entity, business context,
timestamp, and operation result. Logging MUST be durable, queryable, and
designed to support auditing, troubleshooting, and accountability. No critical
state-changing business action may be implemented without corresponding
`SystemLogs` coverage.

## Development Workflow Principles

Development MUST follow the sequence of `plan` -> `tasks` -> `implement`.
Planning is mandatory and MUST NOT be skipped. No implementation work may begin
until an implementation plan has been produced and reviewed. No task breakdown
may begin until the plan exists. No direct coding may begin from raw ideas,
informal discussion, or partially defined requirements without first passing
through the planning stage. This principle exists to ensure architectural
consistency, traceable execution, and controlled delivery quality.

## Governance

This constitution is the highest engineering authority for the project and
supersedes conflicting local practices, ad hoc decisions, and undocumented team
habits. All plans, task breakdowns, code reviews, schema changes, and
implementation decisions MUST be checked against it.

Any amendment to this constitution MUST be made explicitly in this document and
approved before conflicting implementation proceeds. Versioning follows semantic
versioning for governance changes: MAJOR for incompatible principle changes or
removals, MINOR for new principles or materially expanded rules, and PATCH for
clarifications that do not change enforcement intent.

Compliance review MUST occur during planning, before implementation, during
code review, and before release of any change affecting permissions, inventory,
orders, member points, or logging behavior. Any exception MUST be documented
with rationale, scope, risk, and an approved remediation plan.

**Version**: 1.0.0 | **Ratified**: 2026-04-11 | **Last Amended**: 2026-04-11
