import { z } from 'zod'

// Money travels as a string of exact cents ("-5.40"); a JSON number can't hold cents exactly.
export const money = z.string().regex(/^-?\d+\.\d{2}$/)

export const month = z.string().regex(/^\d{4}-(0[1-9]|1[0-2])$/)
