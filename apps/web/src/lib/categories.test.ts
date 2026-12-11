import { Church, Circle, Zap } from 'lucide-react'
import { describe, expect, it } from 'vitest'
import { categoryIcon } from './categories'

describe('categoryIcon', () => {
  it('WHEN the starter list names church or zap THEN each draws its own icon', () => {
    expect(categoryIcon('church')).toBe(Church)
    expect(categoryIcon('zap')).toBe(Zap)
  })

  it('WHEN a key is unknown THEN it draws as a plain circle', () => {
    expect(categoryIcon('nope')).toBe(Circle)
  })
})
