import assert from 'node:assert/strict'
import test from 'node:test'
import { JSDOM } from 'jsdom'
import { ensureSvgSize, normalizeMermaid, renderMermaidSvg } from '../src/utils/mermaid.js'

const dom = new JSDOM('<!doctype html><html><body></body></html>', { pretendToBeVisual: true })
globalThis.window = dom.window
globalThis.document = dom.window.document
globalThis.DOMParser = dom.window.DOMParser
globalThis.XMLSerializer = dom.window.XMLSerializer
globalThis.Node = dom.window.Node
globalThis.Element = dom.window.Element
globalThis.HTMLElement = dom.window.HTMLElement
globalThis.SVGElement = dom.window.SVGElement

class TestStyleSheet {
  constructor() {
    this.cssRules = []
  }

  insertRule(rule, index = this.cssRules.length) {
    this.cssRules.splice(index, 0, { cssText: rule })
    return index
  }

  replaceSync(css) {
    this.cssRules = String(css)
      .split(/(?<=\})\s*/)
      .filter(Boolean)
      .map((cssText) => ({ cssText }))
  }
}

globalThis.CSSStyleSheet = TestStyleSheet
dom.window.SVGElement.prototype.getBBox = () => ({ x: 0, y: 0, width: 120, height: 40 })
dom.window.SVGElement.prototype.getComputedTextLength = () => 120

const RECURSIVE_NN_DIAGRAM =
  'flowchart TD\n  Root((Root/Target)) \n  H1((Hidden Node 1)) \n  H2((Hidden Node 2))\n  I1[Input A] \n  I2[Input B] \n  I3[Input C] \n  I4[Input D]\n  \n  I1 --> H1\n  I2 --> H1\n  I3 --> H2\n  I4 --> H2\n  H1 --> Root\n  H2 --> Root'

function textContent(svg) {
  return [...svg.matchAll(/<text[^>]*>([\s\S]*?)<\/text>/g)]
    .map((match) => match[1].replace(/<[^>]+>/g, '').trim())
    .join(' ')
}

test('normalizeMermaid strips code fences and unescapes newlines', () => {
  assert.equal(normalizeMermaid('```mermaid\nflowchart TD\\n A-->B\n```'), 'flowchart TD\n A-->B')
  assert.equal(normalizeMermaid(''), '')
})

test('ensureSvgSize adds explicit dimensions for the PDF renderer', () => {
  const sized = ensureSvgSize(
    '<svg xmlns="http://www.w3.org/2000/svg" width="100%" style="max-width: 300px;" viewBox="0 0 300 200"><g /></svg>',
  )
  assert.equal(sized.width, 300)
  assert.equal(sized.height, 200)
  assert.match(sized.svg, /width="300"/)
  assert.match(sized.svg, /height="200"/)
  assert.doesNotMatch(sized.svg, /width="100%"/)
})

test('existing Recursive Neural Network diagram renders as visual SVG without raw code', async () => {
  const { svg } = await renderMermaidSvg(RECURSIVE_NN_DIAGRAM, 'recursive-nn-test')
  assert.match(svg, /<svg/)
  assert.doesNotMatch(svg, /flowchart TD/)
  assert.doesNotMatch(svg, /foreignObject/)
  const labels = textContent(svg)
  assert.match(labels, /Root\/Target/)
  assert.match(labels, /Hidden Node 1/)
  assert.match(labels, /Input D/)
})

test('invalid Mermaid syntax is rejected for the fallback message', async () => {
  await assert.rejects(renderMermaidSvg('this is not a valid diagram', 'invalid-diagram-test'))
})
