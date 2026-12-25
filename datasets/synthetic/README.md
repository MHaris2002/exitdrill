# Synthetic Business Datasets

These datasets contain fictional business records created
for ExitDrill development and testing.

## Field Services

- 20 customers
- 30 jobs
- 14 invoices

Intentional anomalies:

- Customer C-007 has no email address.
- JOB-030 references a missing customer.
- Completed JOB-015 has no matching invoice.

## Retail

- 10 inventory records
- 20 orders
- 19 payments

Intentional anomalies:

- ORD-020 references an unavailable product record.
- ORD-020 has no matching payment record.

These anomalies will be used to evaluate future dependency
and recovery verification modules.

No genuine customer data is included.
