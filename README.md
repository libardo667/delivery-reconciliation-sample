# Delivery reconciliation sample

This is a confidentiality-safe reconstruction of a workflow pattern I used in
paid employer work. It is not the original source code, and it contains no
employer systems, credentials, customer records, business rules, or production
data.

The sample demonstrates a narrow ETL path:

1. load open work items and delivery events from separate CSV exports;
2. validate their schemas and normalize identifiers;
3. select the latest delivery event for each reference and item;
4. reconcile delivered quantities against requested quantities; and
5. write a review-ready operational report with explicit reasons.

All fixtures are synthetic. The tests validate this reconstruction only. They
do not establish the behavior, scale, or outcome of the historical employer
system.

## Run it

Python 3.11 or later is sufficient. The sample has no third-party dependencies.

```bash
cd examples/delivery-reconciliation
python -m unittest discover -s tests -v
python pipeline.py \
  fixtures/work_items.csv \
  fixtures/delivery_events.csv \
  /tmp/reconciliation-report.csv
```

The command prints a small status summary and writes one row per work item. The
output distinguishes ready records from missing, incomplete, and non-delivered
evidence so an operator can review exceptions instead of receiving a silent
partial result.

## Provenance boundary

The workflow shape is grounded in Levi Banks's original work. The names, sample
records, schemas, validation rules, implementation, and tests in this directory
were written as a new public artifact. Nothing here should be read as a client
case study, production benchmark, or disclosure of an employer's process.
