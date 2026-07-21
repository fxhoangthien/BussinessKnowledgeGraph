function stripDiacritics(input: string): string {
  return input
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .replace(/[đĐ]/g, 'd')
}

function normalizeWhitespace(input: string): string {
  return input.replace(/\s+/g, ' ').trim()
}

function removePunctuation(input: string): string {
  // Keep letters/numbers and spaces only; remove punctuation/symbols.
  return input.replace(/[^\p{L}\p{N}\s]/gu, ' ')
}

const KNOWN_NOISE = ['dua', '(dua)'] // small MVP set

export function normalizeParishName(input: string): string {
  const raw = String(input ?? '')
  const lower = raw.toLowerCase()
  const noDiacritics = stripDiacritics(lower)
  const noNoise = KNOWN_NOISE.reduce((acc, n) => acc.replace(new RegExp(n, 'g'), ' '), noDiacritics)
  const noPunct = removePunctuation(noNoise)
  return normalizeWhitespace(noPunct)
}

export function normalizePlace(input: string): string {
  return normalizeParishName(input) // treat places similarly for now
}

export function normalizeGiaodanParent(input: string): string {
  // Cha/Mẹ fields often include annotations like "(đưa)"
  return normalizeParishName(input)
}

export { stripDiacritics, normalizeWhitespace, removePunctuation }
