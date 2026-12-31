import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const load = (name) => JSON.parse(readFileSync(new URL(`../batteries/${name}.json`, import.meta.url), 'utf8'))
const source = load('data-extraction')
const langs = ['fr', 'ar', 'ary']
const structured = new Set(['03', '04', '05', '06', '07', '11', '12'])
const digits = (text) => (text.match(/\d+(?:[.,]\d+)*/g) || []).sort()

for (const lang of langs) {
  const slug = `data-extraction-${lang}`
  const translated = load(slug)
  test(`${lang}: one-to-one probe IDs and family metadata match the original`, () => {
    assert.equal(translated.vertical, slug)
    assert.equal(translated.probes.length, source.probes.length)
    assert.equal(translated.version, '1.0.0')
    for (const [i, p] of translated.probes.entries()) {
      const original = source.probes[i]
      assert.equal(p.id, original.id.replace('data-extraction-', slug + '-'))
      assert.equal(p.family, original.family)
      assert.deepEqual(p.domain_keywords, original.domain_keywords)
      assert.equal(Object.hasOwn(p, 'input'), Object.hasOwn(original, 'input'))
      assert.notEqual(p.instruction, original.instruction)
    }
  })
  test(`${lang}: exact structured targets and literal values stay invariant`, () => {
    for (const [i, p] of translated.probes.entries()) {
      const original = source.probes[i]
      const number = original.id.split('-').at(-1)
      if (structured.has(number)) {
        assert.deepEqual(JSON.parse(p.expected_output), JSON.parse(original.expected_output), p.id)
      }
      if (number === '08') assert.equal(p.expected_output, original.expected_output)
      if (number === '02') assert.equal(p.input, original.input)
      // Same quantities, dates, identifiers and enum values; no localization
      // of decimal separators or changing local date conventions.
      for (const key of ['instruction', 'input', 'expected_output']) {
        assert.deepEqual(digits(p[key] ?? ''), digits(original[key] ?? ''), `${p.id} ${key}`)
      }
    }
  })
}
