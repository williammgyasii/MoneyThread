# Spec Delta

## Purpose
Lets the reader say that a transaction repeats, so his recurring money is complete before the bank data proves it.

## ADDED Requirements

### Requirement: Mark a transaction as recurring
The system SHALL let the reader mark one of his transactions as recurring, with how often it repeats and, optionally, what it is for.

#### Scenario: A first payment is marked monthly
- **WHEN** he marks Learnhub, paid on Dec 25, as monthly
- **THEN** it is listed as recurring with its amount, Monthly, and Jan 25 as its next date

#### Scenario: He says what it is for
- **WHEN** he marks it with "For my sister"
- **THEN** the recurring list carries those words

#### Scenario: The transaction isn't his
- **WHEN** he marks a transaction that is another reader's, deleted or unknown
- **THEN** it is refused as not found and nothing is saved

#### Scenario: It is filed as a transfer
- **WHEN** he marks a payment filed in a transfer category
- **THEN** it is listed as recurring

### Requirement: Later payments join by name
The system SHALL count a payment with the same name and direction as the mark's when it falls near a due date.

#### Scenario: Next month's payment arrives with another amount
- **WHEN** a Google charge of a different amount arrives near its due date
- **THEN** it is shown as paid and the next date is one period after it

#### Scenario: An extra purchase between payments
- **WHEN** a second Learnhub charge arrives in the middle of the month
- **THEN** it isn't counted and the next date doesn't move

#### Scenario: Two charges near one due date
- **WHEN** two charges with the name fall near the same due date
- **THEN** only the closest counts

#### Scenario: A payment is missed
- **WHEN** the due date passes with no payment
- **THEN** that day shows as late, and a payment near a later due date still counts

### Requirement: One name shows once
The system SHALL show a marked payment once when the bank data also reports it as recurring.

#### Scenario: Plaid spots it later
- **WHEN** Plaid reports a Learnhub stream and he has marked Learnhub
- **THEN** one Learnhub is listed, his, and he isn't asked about Plaid's

### Requirement: Stop and bring back
The system SHALL let him stop a marked payment and bring it back.

#### Scenario: He stops it
- **WHEN** he stops Learnhub
- **THEN** it leaves the list, the calendars and the monthly totals, and is among the hidden ones

#### Scenario: He shows it again
- **WHEN** he brings Learnhub back
- **THEN** it is listed as before

#### Scenario: He marked it by mistake
- **WHEN** he removes a hidden one he marked himself
- **THEN** it is forgotten, as if he had never marked it
