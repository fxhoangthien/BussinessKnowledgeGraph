import { expectTypeOf, test } from 'vitest'
import type { ParishNode, ParishNodeType } from './types'

test('ParishNode has expected shape', () => {
  expectTypeOf<ParishNode>().toEqualTypeOf<{
    id: string
    type: ParishNodeType
    label: string
    aliases?: string[]
    properties?: Record<string, unknown>
  }>()
})
