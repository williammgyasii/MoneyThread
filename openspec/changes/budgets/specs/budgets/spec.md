## Purpose

A monthly amount on each of William's expense and income categories, and one Budget page that shows, month by
month, how much of each is spent or received and how much is left.

## ADDED Requirements

### Requirement: He sets, changes and clears a category's monthly budget
An expense or income category SHALL hold at most one monthly amount, the same for every month, greater than zero.
Clearing it SHALL leave the category unbudgeted. A transfer category SHALL NOT take one.

#### Scenario: Setting a budget
- **WHEN** William sets Eating out to $300
- **THEN** the Budget page lists Eating out with a $300.00 budget, and a reload keeps it

#### Scenario: Clearing a budget
- **WHEN** William clears Eating out's amount
- **THEN** Eating out moves under Not budgeted with its spend, and no other category changes

#### Scenario: A transfer category
- **WHEN** a budget is set on "Between my accounts"
- **THEN** the API answers 422 and nothing is saved

#### Scenario: Zero, negative or not a number
- **WHEN** a budget of $0, -$5 or "abc" is sent
- **THEN** the API answers 422 and nothing is saved

#### Scenario: Someone else's category
- **WHEN** a budget is set on a category that isn't the reader's
- **THEN** the API answers 404

### Requirement: The Budget page shows one month against the budgets
The page SHALL show one month, this month first. Each budgeted expense row SHALL show spent, budget, and left (or
over); each budgeted income row SHALL show received of expected. Spent and received SHALL be the category's settled
rows in that month, refunds net, as the Categories page counts them. Categories with no budget SHALL be listed under
Not budgeted with their spend. Totals SHALL show expenses budgeted, spent and left, and income expected and received.

#### Scenario: Spent and left
- **WHEN** Eating out has a $300 budget and $186.10 of settled spend in December
- **THEN** its row reads $186.10 of $300.00 and $113.90 left

#### Scenario: Over
- **WHEN** Transport has a $250 budget and $261.40 spent
- **THEN** its row reads $11.40 over

#### Scenario: A refund
- **WHEN** a $40 refund lands in Shopping
- **THEN** Shopping's spent is $40 lower

#### Scenario: A pending charge
- **WHEN** a $25 Eating out charge is still pending
- **THEN** it isn't counted until it settles

#### Scenario: Not budgeted
- **WHEN** Groceries has $148.20 spent and no budget
- **THEN** it is listed under Not budgeted with $148.20, and its spend isn't in the budgeted totals

#### Scenario: Archived
- **WHEN** Coffee has a $60 budget and is archived
- **THEN** Coffee leaves the page, and its $60 is back when he restores it

### Requirement: Each row's colour says where it stands
An expense row SHALL be green while on pace, amber when the share spent is ahead of the share of the month gone and
not yet over, red when over. A month that has ended SHALL show green or red only. An income row SHALL be green once
the expected amount is received, and plain before that.

#### Scenario: Ahead of pace
- **WHEN** on Dec 10 Eating out has spent $186.10 of $300 (62%, with 10 of 31 days gone)
- **THEN** its bar is amber

#### Scenario: On pace
- **WHEN** on Dec 10 Groceries has spent $90 of $400
- **THEN** its bar is green

#### Scenario: A past month
- **WHEN** November is shown and Eating out spent $250 of $300
- **THEN** its bar is green, never amber

#### Scenario: Income
- **WHEN** Paycheck expects $4,800 and $2,400 has come in
- **THEN** it reads $2,400.00 of $4,800.00 with no amber or red, and turns green at $4,800

### Requirement: A new budget is prefilled
Setting a budget on an unbudgeted category SHALL start from the larger of last month's total and this month's so far
for that category (money out for an expense, money in for income), rounded up to whole dollars; blank when both
are zero.

#### Scenario: December so far beats November's eight days
- **WHEN** Groceries spent $41.10 in November and $148.20 in December so far
- **THEN** Set budget opens with $149

#### Scenario: Nothing to go on
- **WHEN** a new category has no rows in either month
- **THEN** Set budget opens blank

### Requirement: He steps between months
The page SHALL step back to earlier months and forward up to this month, and the month SHALL stay in the address.

#### Scenario: Stepping back
- **WHEN** William steps back to November
- **THEN** each row compares November's spend with today's amount, and a reload stays on November

#### Scenario: No month after this one
- **WHEN** this month is shown
- **THEN** there is no step forward, and the API answers 422 for a later month
