import { describe, expect, it } from 'vitest'

// The folder rules, read from each file's imports: shared code knows no feature, a feature keeps to itself
// except through its schemas, and the app is what puts features together.
const SOURCES = Object.fromEntries(
  Object.entries(
    import.meta.glob<string>('./**/*.{ts,tsx}', { query: '?raw', import: 'default', eager: true }),
  ).map(([path, text]) => [path.slice(2), text]),
)

// Each place one feature uses another's code, and why. Adding a line is a design decision.
const CROSS_FEATURE = new Map([
  ['features/home/components/RecentTransactionsCard.tsx -> features/transactions/api', 'Home asks for the newest few'],
  ['features/home/components/RecentTransactionsCard.tsx -> features/transactions/TransactionRow', 'and lists them the same way'],
  ['features/home/components/SpendingCard.tsx -> features/categories/api', 'Spending names and colours his categories'],
  ['features/categories/CategorySheet.tsx -> features/transactions/FilteredRows', "a category's sheet lists the rows it adds up"],
  ['features/accounts/AccountSheet.tsx -> features/transactions/FilteredRows', "and an account's sheet lists its rows"],
  ['features/planning/StreamPaymentsSheet.tsx -> features/transactions/FilteredRows', 'and a recurring stream lists its payments'],
  ['features/planning/RecurringDay.tsx -> features/transactions/TransactionSheet', 'a payment that came in opens its details on Recurring'],
  ['features/planning/RecurringDay.tsx -> features/transactions/api', 'and a category picked there is saved'],
  ['features/planning/RecurringCalendar.tsx -> features/home/api', 'Recurring shows the same days due as Home’s calendar'],
  ['features/planning/RecurringCalendar.tsx -> features/categories/api', 'in the colour of each payment’s category'],
  ['features/home/components/ThisMonthCard.tsx -> features/planning/api', 'This month adds up recurring money'],
  ['features/transactions/RowMenu.tsx -> features/planning/api', "a row's ⋯ knows whether it is recurring, and stops it"],
  ['features/transactions/RowMenu.tsx -> features/planning/MakeRecurring', 'and makes it recurring'],
  ['features/transactions/RowMenu.tsx -> features/planning/streams', 'by the name both show'],
  ['features/transactions/FilterBar.tsx -> features/categories/api', 'the Category filter lists his categories by type'],
  ['features/transactions/TransactionsTable.tsx -> features/categories/CategoryPicker', "a row's category is picked in place"],
  ['features/transactions/TransactionSheet.tsx -> features/categories/CategoryPicker', 'and in its sheet'],
  ['features/transactions/TransactionsPage.tsx -> features/categories/RuleOffer', 'after a pick, it offers a rule for rows like it'],
  ['features/transactions/TransactionsPage.tsx -> features/categories/RulesPanel', 'his rules sit beside the rows they file'],
  ['features/transactions/TransactionsPage.tsx -> features/payers/PayersSheet', 'and his payers beside the rows they name'],
])

// The shell loads the ledger once and hands it to its pages; tests may build the app's store.
const SHELL_CONTRACT = 'app/layout/useShell'

function sourceFiles(): string[] {
  return Object.keys(SOURCES)
}

function importsOf(file: string): string[] {
  return [...SOURCES[file].matchAll(/from '@\/([^']+)'/g)].map((match) => match[1])
}

const featureOf = (path: string) => path.match(/^features\/([^/]+)\//)?.[1]
const isTest = (file: string) => /\.test\.tsx?$/.test(file)

describe('folder rules', () => {
  it('WHEN shared code imports THEN it never reaches into a feature or the app', () => {
    const shared = sourceFiles().filter((file) => /^(lib|components)\//.test(file))
    const reaches = shared.flatMap((file) =>
      importsOf(file).filter((target) => /^(features|app)\//.test(target)).map((target) => `${file} -> ${target}`),
    )

    expect(reaches).toEqual([])
  })

  it('WHEN a feature imports another feature THEN it is the schemas or a listed use', () => {
    const reaches = sourceFiles()
      .filter((file) => featureOf(file))
      .flatMap((file) =>
        importsOf(file)
          .filter((target) => featureOf(target) && featureOf(target) !== featureOf(file))
          .filter((target) => !target.endsWith('/schemas'))
          .map((target) => `${file} -> ${target}`),
      )

    expect(reaches.filter((reach) => !CROSS_FEATURE.has(reach))).toEqual([])
    expect([...CROSS_FEATURE.keys()].filter((listed) => !reaches.includes(listed))).toEqual([])
  })

  it('WHEN a feature imports THEN it reaches up into the app only for what the shell hands its pages', () => {
    const reaches = sourceFiles()
      .filter((file) => featureOf(file) && !isTest(file))
      .flatMap((file) =>
        importsOf(file)
          .filter((target) => target.startsWith('app/') && target !== SHELL_CONTRACT)
          .map((target) => `${file} -> ${target}`),
      )

    expect(reaches).toEqual([])
  })

  it('WHEN the rules read the tree THEN every file sits in app, features, lib or components', () => {
    const entryFiles = ['main.tsx', 'test-setup.ts', 'importRules.test.ts', 'vite-env.d.ts']
    const loose = sourceFiles().filter((file) => !/^(app|features|lib|components)\//.test(file) && !entryFiles.includes(file))

    expect(loose).toEqual([])
  })
})
