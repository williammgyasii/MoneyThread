## ADDED Requirements

### Requirement: A transaction remembers when it was first seen

A transaction SHALL keep the moment MoneyThread first stored it. Later syncs SHALL NOT change it.

#### Scenario: A new row arrives
- **WHEN** a sync stores a transaction Plaid hasn't sent before
- **THEN** its `first_seen_at` is the time of that sync

#### Scenario: The row comes again
- **WHEN** a later sync sends the same transaction, changed or not
- **THEN** its `first_seen_at` stays the same

#### Scenario: A row from before the change
- **WHEN** a row was stored before migration 0006
- **THEN** its `first_seen_at` is null, and the sheet says "Seen by MoneyThread: Not recorded", with no changed line
  (its `updated_at` is only the last sync before 0006, not a real change)

### Requirement: A transaction's changed time moves only on a change

#### Scenario: Plaid sends it unchanged
- **WHEN** a sync sends a transaction whose fields all match what is stored
- **THEN** its `updated_at` stays the same

#### Scenario: Plaid changes it
- **WHEN** a sync sends it with a different amount, name, category or pending state
- **THEN** the new values are stored and `updated_at` is the time of that sync

### Requirement: Rows new since the last visit are marked

#### Scenario: Rows arrived since the last visit
- **WHEN** the reader opens Transactions and some rows were first seen after their previous visit
- **THEN** those rows show a **New** tag, and the visit is recorded

#### Scenario: First visit ever
- **WHEN** the reader has never opened Transactions
- **THEN** no row is tagged New

#### Scenario: Strangers' visits
- **WHEN** another user records a visit
- **THEN** the reader's own marker is unchanged

### Requirement: Each bank says how fresh its data is

#### Scenario: Plaid reports its last update
- **WHEN** a sync runs
- **THEN** the bank link stores Plaid's `last_successful_update` for transactions, and Accounts shows it ("Plaid checked 3 h ago")

#### Scenario: Plaid can't say
- **WHEN** `/item/get` fails or has no update time
- **THEN** the sync still succeeds and the last known time is kept

### Requirement: Categories show as badges

#### Scenario: A row with a category
- **WHEN** a row has a category
- **THEN** it shows as a shadcn badge with the category's colour dot and plain words
