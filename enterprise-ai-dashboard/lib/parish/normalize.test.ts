import { expect, test } from 'vitest'
import {
  normalizeGiaodanParent,
  normalizeParishName,
  normalizePlace,
  normalizeWhitespace,
  removePunctuation,
  stripDiacritics,
} from './normalize'

test('stripDiacritics removes Vietnamese diacritics', () => {
  expect(stripDiacritics('Trần Khắc Minh')).toBe('Tran Khac Minh')
  expect(stripDiacritics('Nguyễn-Thị')).toBe('Nguyen-Thi')
})

test('removePunctuation strips symbols and keeps letters', () => {
  expect(removePunctuation('Nguyễn-Thị (đưa)')).toBe('Nguyễn Thị  đưa ')
})

test('normalizeWhitespace collapses runs and trims edges', () => {
  expect(normalizeWhitespace('  a   b   c  ')).toBe('a b c')
})

test('normalizeParishName removes diacritics and punctuation', () => {
  expect(normalizeParishName('Carôlô Trần Khắc Minh')).toBe('carolo tran khac minh')
  expect(normalizeParishName('  (đưa) Maria  Nguyễn-Thị  Thái  ')).toBe('maria nguyen thi thai')
})

test('normalizeParishName collapses whitespace', () => {
  expect(normalizeParishName('Nguyễn   Văn   A')).toBe('nguyen van a')
})

test('normalizeParishName removes known noise tokens', () => {
  expect(normalizeParishName('(đưa) Trần Văn A')).toBe('tran van a')
  expect(normalizeParishName('đưa Nguyễn Thị B')).toBe('nguyen thi b')
})

test('normalizePlace applies same rules as parish names', () => {
  expect(normalizePlace('  Giáo Xứ   Quy Nhơn  ')).toBe('giao xu quy nhon')
})

test('normalizeGiaodanParent cleans Cha/Mẹ annotations', () => {
  expect(normalizeGiaodanParent('  (đưa) Carôlô Trần Khắc Minh  ')).toBe('carolo tran khac minh')
})
