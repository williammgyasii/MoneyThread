import { describe, expect, it } from 'vitest'
import { blocks } from './answerText'

describe('blocks', () => {
  it('WHEN the answer is one sentence THEN it is one paragraph', () => {
    expect(blocks('You spent $214.60.')).toEqual([{ kind: 'paragraph', parts: [{ text: 'You spent $214.60.', bold: false }] }])
  })

  it('WHEN lines start with "- " THEN they are one list, between the paragraphs around them', () => {
    expect(blocks('**$362.80** in total.\n- Eating out: $214.60\n- Groceries: $148.20\nEating out is up.')).toEqual([
      { kind: 'paragraph', parts: [{ text: '$362.80', bold: true }, { text: ' in total.', bold: false }] },
      { kind: 'list', items: [[{ text: 'Eating out: $214.60', bold: false }], [{ text: 'Groceries: $148.20', bold: false }]] },
      { kind: 'paragraph', parts: [{ text: 'Eating out is up.', bold: false }] },
    ])
  })

  it('WHEN blank lines sit between parts THEN they are dropped', () => {
    expect(blocks('One.\n\n- A\n\n- B')).toEqual([
      { kind: 'paragraph', parts: [{ text: 'One.', bold: false }] },
      { kind: 'list', items: [[{ text: 'A', bold: false }], [{ text: 'B', bold: false }]] },
    ])
  })

  it('WHEN lines end in spaces THEN the spaces are dropped', () => {
    expect(blocks('One.  \n- A  ')).toEqual([
      { kind: 'paragraph', parts: [{ text: 'One.', bold: false }] },
      { kind: 'list', items: [[{ text: 'A', bold: false }]] },
    ])
  })

  it('WHEN a bold mark has come in but its end has not yet THEN the mark is not shown', () => {
    expect(blocks('You spent **$214')).toEqual([{ kind: 'paragraph', parts: [{ text: 'You spent $214', bold: false }] }])
  })
})
