## Parent issue

Reported during QA session

## What's wrong

Deleting a parent expense or income (the first installment of a series, `installment_number=1`) silently cascade-deletes all materialized child installments with no warning to the user.

The `Expense` and `Income` models both have `parent = ForeignKey('self', on_delete=models.CASCADE)`. When the parent is deleted, all children with `parent_id=<parent_id>` are automatically removed. The API endpoints `api_delete_expense` and `api_delete_income` do not check whether the record being deleted has children, nor do they warn the user.

A user who wants to delete a single past installment may accidentally delete an entire series of future installments.

## What I expected

When deleting an expense or income that has child installments, the API should either:
- Return a warning/error telling the user how many children will also be deleted, requiring confirmation, OR
- Allow deleting only the parent without affecting children (detach children first)

## Steps to reproduce

1. Create an expense with `repeat_times=12` (12 installments)
2. Wait for some future months to pass so materialized child records exist
3. Call `DELETE /api/treasury/expenses/<parent_id>` to delete the first installment
4. Observe that all 11 materialized child installments are also deleted
5. No warning or confirmation was given

## Additional context

The cascade behavior is a Django model-level constraint (`models.CASCADE`). The same behavior applies to `Income` via the `api_delete_income` endpoint. The frontend (`treasury.js:882-890` and `treasury.js:1027-1036`) calls `confirm()` before deleting, but the confirmation message ("Tem certeza que deseja deletar esta despesa?") doesn't mention that children will also be deleted.

This is an irreversible data loss scenario. While backups may exist, the user has no way to know they're about to delete more than just the single item they see on screen.
