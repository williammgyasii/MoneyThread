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
  ['features/home/components/ThisMonthCard.tsx -> features/planning/api', 'This month adds up recurring money'],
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
