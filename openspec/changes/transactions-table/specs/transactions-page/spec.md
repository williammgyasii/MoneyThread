## ADDED Requirements

### Requirement: Transactions are listed a page at a time by the server
The API SHALL return transactions in pages of at most 200, ordered by date, amount or name in either direction,
with a cursor for the next page and the total that match.

#### Scenario: Newest first by default
- **WHEN** the page opens with no view in the address
- **THEN** it asks for `sort=date&dir=desc` and shows 50 rows and "50 of N transactions"

#### Scenario: Scrolling loads the next page
- **WHEN** the end of the list scrolls into view and more remain
- **THEN** the next page is asked for with the last cursor and appended with no repeats

#### Scenario: A cursor from another sort
- **WHEN** a cursor made under one sort is sent with another
- **THEN** the API answers 422

### Requirement: The view lives in the address
Sort, search, filters and the open transaction SHALL be kept in the address so a reload or link shows the same view.

#### Scenario: Reload keeps the view
- **WHEN** the address is `/transactions?sort=amount&dir=desc&q=uber&category=TRANSPORTATION&t=<id>`
- **THEN** the page asks for that view and opens that transaction's sheet

### Requirement: Filters narrow the list on the server
The API SHALL filter by accounts, primary categories, money in or out, pending or settled, a date range, and
hiding own transfers; each filter combines with the others and with search.

#### Scenario: Category and date filter
- **WHEN** Transportation and the last 90 days are picked
- **THEN** only Transportation rows from the last 90 days show, the count says how many, and chips can clear each

#### Scenario: Nothing matches
- **WHEN** no transaction matches the filters
- **THEN** the page says no transactions match and offers to clear the filters

### Requirement: Each row shows who, what kind, where and what it did to the balance
A row SHALL show its date (with the year unless this year), the merchant's logo or initial and a description
cut to fit, a coloured category badge, the account with its bank's logo or colour, the amount signed + or −,
a Pending tag when pending, and the balance after it for settled rows on depository and credit accounts.

#### Scenario: Last year's date
- **WHEN** a transaction is dated 2025-12-02 and today is in 2026
- **THEN** its date reads "Dec 2, 2025"

#### Scenario: Pending row
- **WHEN** a transaction is pending
- **THEN** it shows an amber Pending tag and no balance after

#### Scenario: Unknown category
- **WHEN** Plaid sends a primary category the app doesn't know
- **THEN** the badge is neutral and reads the category's words

### Requirement: A transaction opens in a side sheet
Clicking a row SHALL open a side sheet with everything kept about it; the API SHALL answer 404 for a
transaction that isn't the reader's.

#### Scenario: Open and close
- **WHEN** a row is clicked
- **THEN** the sheet shows its amount, status, merchant, dates, category and confidence, account and bank,
  balance before and after, channel, location and payment details, and the address gains `t=<id>`
- **WHEN** Escape is pressed
- **THEN** the sheet closes and `t` leaves the address

#### Scenario: Someone else's transaction
- **WHEN** `GET /api/transactions/{id}` names another user's transaction
- **THEN** the API answers 404

### Requirement: Sync keeps what Plaid sends and each bank's branding
Sync SHALL store time, channel, logo, website, location, payment details, counterparties, original description
and category confidence; a bank link SHALL keep its bank's logo and brand colour, fetched once.

#### Scenario: Re-pull after an upgrade
- **WHEN** a bank link's sync version is behind
- **THEN** the next sync starts from no cursor, fills the new fields on every transaction, and records the version

#### Scenario: Branding unavailable
- **WHEN** Plaid can't return the bank's metadata
- **THEN** the sync still succeeds and the bank shows an initial

### Requirement: Own transfers say where the money went
A transaction that moves money between the reader's own accounts SHALL name the other account when a matching
opposite transaction exists within 3 days.

#### Scenario: Checking to savings
- **WHEN** −$500 leaves SoFi Checking on Dec 1 and +$500 reaches SoFi Savings on Dec 2
- **THEN** the first reads "To SoFi Savings ••8238", the second "From SoFi Checking ••1234", and each sheet links the other
