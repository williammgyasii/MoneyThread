/** A run of an answer's words, bold or not. */
export type Part = { text: string; bold: boolean }

export type Block = { kind: 'paragraph'; parts: Part[] } | { kind: 'list'; items: Part[][] }

/** Coin's answer as paragraphs and lists. It writes only two marks, **bold** and lines starting "- ", and the text
 * is read as plain words otherwise, so nothing it writes can become a link or HTML. Also read while it streams in,
 * so a bold mark whose end hasn't come yet is left out rather than shown. */
export function blocks(text: string): Block[] {
  const read: Block[] = []
  for (const line of text.split('\n').map((raw) => raw.trimEnd())) {
    if (!line) continue
    if (line.startsWith('- ')) {
      const last = read.at(-1)
      const item = parts(line.slice(2))
      if (last?.kind === 'list') last.items.push(item)
      else read.push({ kind: 'list', items: [item] })
    } else {
      read.push({ kind: 'paragraph', parts: parts(line) })
    }
  }
  return read
}

function parts(line: string): Part[] {
  // Splitting on the marks leaves plain words at even places and bold words at odd ones.
  const pieces = line.split('**')
  const closed = pieces.length % 2 === 1 ? pieces : [...pieces.slice(0, -2), pieces.slice(-2).join('')]
  return closed.map((text, at) => ({ text, bold: at % 2 === 1 })).filter((part) => part.text !== '')
}
