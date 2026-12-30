# Spec Delta

## Purpose

How Coin converses with the reader about his own money: the way it answers, what it may look into before answering, and
how the amounts it writes are checked against his data.

## ADDED Requirements

### Requirement: Answers read as conversation
Coin SHALL answer in plain sentences by default, and SHALL use a list only when the reader asks for one or when there are
several payments or dates to name.

#### Scenario: An open question
- **WHEN** he asks "Where am I bleeding money the most?"
- **THEN** the answer is written in sentences, says what is biggest and what Coin would look at first

#### Scenario: He asks for a breakdown
- **WHEN** he asks "Break down my spending this month"
- **THEN** the answer includes a list of categories with their amounts

#### Scenario: A plain question
- **WHEN** he asks "How much did I spend on Eating out in November?"
- **THEN** the answer gives the Categories page's number for November and stays short

### Requirement: Coin asks back when it can't tell
Coin SHALL ask at most one question in an answer, and only when his data doesn't say something that matters to the answer.

#### Scenario: A payment his data doesn't explain
- **WHEN** a large payment's name and category don't say what it was for
- **THEN** Coin says it can't tell, and asks him about it

### Requirement: Coin can look inside a category
Coin SHALL be able to read one category's payments for one month, with the same settled rows and money the
Categories page counts for it, and any pending charges apart.

#### Scenario: Opening a category
- **WHEN** Coin opens Other for December
- **THEN** it gets the count, the money in and out of every row, and the 20 largest with name, date and amount

#### Scenario: A charge is still pending
- **WHEN** Coin opens a category that has a pending charge
- **THEN** the charge is given apart, and the category's total is the one the Categories page shows

#### Scenario: A name that isn't one of his categories
- **WHEN** Coin opens "Fun" and he has no such category
- **THEN** it is told so with the names he does have, and nothing is read

#### Scenario: A month before his history starts
- **WHEN** Coin opens a category for a month that ended before his history starts
- **THEN** it is told there is no data for that month, not that the total is zero

#### Scenario: The answer says where it looked
- **WHEN** an answer used a category's payments
- **THEN** "How I got this" names Transactions and the month

#### Scenario: The wrong year
- **WHEN** he names a month without a year and Coin asks for that month in a year before his history
- **THEN** it is told there is no data and which month he most likely means

### Requirement: Coin knows when a month is only partly there
When a month is the one his history starts in, Coin SHALL be told so, and SHALL say it before comparing that month with
another.

#### Scenario: Compared with the first month
- **WHEN** his history starts on November 23 and he asks "Am I doing better than last month?" in December
- **THEN** the answer says November covers only part of the month

### Requirement: Every dollar amount is checked
The system SHALL compare each dollar amount in a finished answer with the amounts Coin was given: the tools' results, the
reader's own words, and earlier answers' amounts that were matched.

#### Scenario: Every amount matches
- **WHEN** each amount in the answer was in a tool's result
- **THEN** no warning is shown

#### Scenario: An amount Coin worked out itself
- **WHEN** the answer says $1,040.00 and nothing Coin was given holds that amount
- **THEN** the answer is kept as written and a warning under it names $1,040.00

#### Scenario: His own number
- **WHEN** he asks "Can I afford a $900 flight?" and the answer repeats $900
- **THEN** $900 is not flagged

#### Scenario: The same amount written differently
- **WHEN** a tool gave $12.00 and the answer says $12
- **THEN** it counts as a match

#### Scenario: A flagged amount said again
- **WHEN** an earlier answer's $1,040.00 was flagged and the next answer repeats it
- **THEN** it is flagged again

### Requirement: Ordinary talk gets an ordinary reply
A reply that read no page SHALL be shown as plain talk, without example questions, sources or the advice footnote.

#### Scenario: He explains something
- **WHEN** he replies "that was for my sister"
- **THEN** Coin replies to that, with no example questions and no "How I got this"

#### Scenario: Not about his money
- **WHEN** he asks "What's the weather tomorrow?"
- **THEN** Coin says it only knows his money, with no example questions

#### Scenario: Coin's own reading went wrong
- **WHEN** every page Coin tried to read failed
- **THEN** he sees "I couldn't work that out. Try rewording it." with example questions

### Requirement: Coin claims only what it did
Coin SHALL only read his data, and SHALL NOT say it changed, saved or will remember something.

#### Scenario: He asks for a change
- **WHEN** he says "move that payment to Family and gifts"
- **THEN** Coin says it can't change it and tells him where he can, and nothing in his data changes

### Requirement: A follow-up keeps the month being talked about
When a question names no month, Coin SHALL use the month of the conversation, then the page's month, then this month.

#### Scenario: The talk and the page differ
- **WHEN** the last answer was about November, the page shows December, and he asks "What about Groceries?"
- **THEN** the answer is November's
