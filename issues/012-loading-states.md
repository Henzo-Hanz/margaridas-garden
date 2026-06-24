# [UX] Missing loading indicators on Garden and Treasury pages

## What's wrong

Both the Garden (password vault) and Treasury (financial management) pages have no loading indicators during API fetch operations. When a user navigates to either page, the page renders immediately with its HTML shell but the content areas — credential list, expenses list, incomes list, charts — remain completely blank while JavaScript fetches data from the API. Depending on database response time (especially on a cold Vercel start or slow Supabase query), the user sees an empty white area for several seconds with no feedback that data is being loaded.

This is a UI/UX error that makes the application appear broken or unresponsive.

## What I expected

Each content area should show a loading indicator (spinner, skeleton, or progress bar) while awaiting API responses. Common patterns:
- The credentials list in Garden should show skeleton rows while `/api/passwords` is being fetched.
- The expenses and incomes lists in Treasury should show skeleton rows while `/api/treasury/expenses` and `/api/treasury/incomes` are being fetched.
- The analytics charts should show a loading placeholder while analytics data loads.
- If a request fails or times out, a user-facing error message should replace the loading indicator.

## Steps to reproduce

1. Log in and navigate to `/garden/` (or `/treasury/`).
2. Observe the content area — credential list / expense list / income list is empty.
3. After a variable delay (depending on server response time), the data appears.
4. During the waiting period, there is no visual feedback that the page is loading.

## Additional context

The issue occurs on both pages because neither the `garden.html` nor the `treasury.html` template contains loading markup, and neither the `garden.js` nor the `treasury.js` scripts insert loading indicators before making API calls. The same applies to all API-dependent sections: expenses, incomes, analytics summary, monthly totals, method breakdown, and patrimony projection.
