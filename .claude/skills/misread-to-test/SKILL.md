---
name: misread-to-test
description: Use when a store or the owner reports that core-credits-checker read a document wrong. The misread can be a wrong or missing control ticket, part number, amount, quantity, date or page total. The document can be a GCRS shipper scan, a credit memo, a DealerCONNECT file, a Mopar invoice or a DMS receipts file.
---

# Misread to test

## Overview

A reported misread becomes a test first. Then you change the parser. The test
keeps that misread fixed.

The repo is public. The real document never goes into it.

## Steps

1. Get the facts as text: what the document shows, and what the app showed.
   Ask for the one line or the one page total. Do not ask for the document.
2. Find the parser and its test file in the table below.
3. Make the line again with made-up data. Keep the shape of the misread: the
   same wrong character, the same glued tokens, the same missing column.
4. Replace each real ticket, part number, amount, claim, VIN, dealer code and
   name. Use the style of the test file: tickets like `C400000001`, parts like
   `11111111AA`, dealer `12345`.
5. Write the test in that test file. Use the helpers of the file. Name the
   test as a sentence about the behavior.
6. Run the test. It must fail, and the failure must show the misread.
7. Change the parser. Make the smallest change that makes the test pass.
8. Run `bash scripts/test-all.sh`. A fix for one misread must not change a
   different reading.
9. Tell the owner in plain words: what the app read before, what it reads
   now, and if a store must run a week again.

## Where each document is read

| Document | Parser | Test file | Helpers in the test file |
|---|---|---|---|
| GCRS shipper scan, Full Reconciliation | `recon/shipper.py`: `parse_line`, `parse_page`, `total_amounts`, `total_counts`, `ocr_part`. `recon/common.py`: `ocr_ticket` | `tests/test_recon.py` | `W`, `ocr_line`, `page_line`, `total_page`, `scan_line`, `scan_page` |
| Credit memo, Full Reconciliation | `recon/memo.py`: `parse_memo_text` | `tests/test_recon.py` | `MEMO_HEADER`, `MEMO_TEXT` |
| DealerCONNECT payment data | `recon/dealerconnect.py`: `read_dc_text`, `read_dc_file` | `tests/test_recon.py` | |
| Master workbook | `recon/master.py`: `read_master`, `write_master` | `tests/test_recon.py` | `make_master`, `row` |
| Shipper and credit memo, Quick Check | `app.py`: `parse_shipper`, `parse_credits`, `normalize_part_number`, `parts_match` | `test_part_number.py` | |
| Mopar parts invoice | `shortage/invoice.py`: `parse_invoice_text` | `tests/test_shortage.py` | `head`, `block`, `item`, `subtotal`, `summary` |
| DMS receipts file | `shortage/receipts.py`: `read_receipts`, `part_key` | `tests/test_shortage.py` | `csv_row` |
| Billed against received | `shortage/match.py`: `match` | `tests/test_shortage.py` | `line`, `receipt` |

## Example

A store reports a shipper line. The scan lost the first letter of the ticket,
and it glued the quantity to the amount. The test gives `parse_line` the same
shape with made-up data:

```python
def test_a_ticket_with_no_c_and_a_glued_quantity_is_still_read(self):
    r = parse_line(W('400000044', '11111111AA', 'SHAFT', '1-75.00'))
    self.assertEqual((r['ticket'], r['qty'], r['amount']),
                     ('C400000044', 1, 75.0))
```

## Common mistakes

| Mistake | Correction |
|---|---|
| The real line pasted into a test | Make it again with made-up data. Keep only the shape. |
| The parser changed first | Write the test first. A test that never failed proves nothing. |
| A rule that fits only this one line | Find why the reader got it wrong. Fix that cause. |
| Only the new test run | Run `bash scripts/test-all.sh`. The other reads must stay the same. |
