import assert from 'node:assert/strict'
import test from 'node:test'
import { buildDocumentBlocks, buildPdfFilename, createPdfBlob } from '../src/utils/pdf.js'

const academic = {
  branchLabel: 'Information Technology',
  branchId: 'IT',
  year: 'BE',
  pattern: '2019 Pattern',
  semester: 'Semester 7',
  subject: 'Deep Learning',
}

const diagramCode =
  'flowchart TD\n  Root((Root/Target))\n  H1((Hidden Node 1))\n  H2((Hidden Node 2))\n  I1[Input A]\n  I2[Input B]\n  I1 --> H1\n  I2 --> H1\n  H1 --> Root\n  H2 --> Root'

function answerItem() {
  return {
    id: 30,
    questionText: 'Describe Recursive Neural Network and types of Recursive Neural Network.',
    marks: 9,
    section: 'A',
    edited: false,
    answer: {
      intro: 'A recursive neural network processes structured inputs.',
      sections: [{ heading: 'Structure', points: ['It builds a tree over the inputs.'] }],
      diagram: {
        type: 'mermaid',
        title: 'Recursive Neural Network Tree Structure',
        code: diagramCode,
      },
      insufficientContext: false,
    },
    sources: [],
  }
}

const diagramImage = {
  bytes: new Uint8Array([0xff, 0xd8, 0xff, 0xd9]),
  width: 400,
  height: 300,
}

test('PDF blocks include the rendered diagram image and never the raw Mermaid code', () => {
  const blocks = buildDocumentBlocks({
    academic,
    answers: [answerItem()],
    imageMap: { '30:diagram': diagramImage },
  })
  const diagramBlock = blocks.find(
    (block) => block.kind === 'image' && block.imageKey === '30:diagram',
  )
  assert.ok(diagramBlock)
  assert.equal(diagramBlock.image, diagramImage)
  assert.ok(blocks.some((block) => block.text === 'Generated Diagram: Recursive Neural Network Tree Structure'))
  assert.ok(blocks.every((block) => !String(block.text ?? '').includes('flowchart TD')))
})

test('PDF blocks use a clean fallback when the diagram cannot be rendered', () => {
  const blocks = buildDocumentBlocks({ academic, answers: [answerItem()], imageMap: {} })
  assert.ok(
    blocks.some((block) => block.text === 'The diagram could not be rendered for this PDF.'),
  )
  assert.ok(blocks.every((block) => !String(block.text ?? '').includes('flowchart TD')))
})

test('PDF blocks exclude retrieved textbook image assets', () => {
  const item = answerItem()
  item.sources = [
    {
      sourceFilename: 'Deep Learning.pdf',
      pageNumber: 4,
      used: true,
      imageAssets: [{ pageNumber: 4 }],
    },
  ]
  const blocks = buildDocumentBlocks({
    academic,
    answers: [item],
    imageMap: { '30:diagram': diagramImage, '30:0': diagramImage },
  })
  assert.equal(
    blocks.filter((block) => block.kind === 'image' && block.imageKey === '30:0').length,
    0,
  )
  assert.ok(blocks.every((block) => !String(block.text ?? '').includes('Reference image')))
})

test('PDF strips citations/references and uses dynamic filename', () => {
  const item = answerItem()
  item.questionText = 'Explain CNN? [S1]'
  item.answer.intro = 'CNN is useful. [S2] [S3]'
  item.answer.sections = [
    { heading: 'Definition [S1]', points: ['A CNN extracts features. [S2]'] },
  ]
  item.sources = [{ sourceFilename: 'Deep Learning.pdf', pageNumber: 4, used: true, imageAssets: [] }]
  const blocks = buildDocumentBlocks({ academic, answers: [item], imageMap: { '30:diagram': diagramImage } })
  assert.ok(blocks.every((block) => !String(block.text ?? '').includes('[S')))
  assert.ok(blocks.every((block) => !String(block.text ?? '').includes('References')))
  assert.ok(blocks.every((block) => !String(block.text ?? '').includes('Deep Learning.pdf')))
  assert.equal(
    buildPdfFilename({ year: 'BE', subject: 'Deep Learning: Basics / CNN?' }),
    'BE_Deep_Learning_Basics_CNN.pdf',
  )
})

test('PDF blob embeds the diagram as an image object without raw Mermaid code', async () => {
  const blob = createPdfBlob({
    academic,
    answers: [answerItem()],
    imageMap: { '30:diagram': diagramImage },
  })
  assert.equal(blob.type, 'application/pdf')
  const bytes = new Uint8Array(await blob.arrayBuffer())
  const text = new TextDecoder('latin1').decode(bytes)
  assert.ok(text.startsWith('%PDF-1.4'))
  assert.ok(text.includes('/Subtype /Image'))
  assert.ok(text.includes('/Filter /DCTDecode'))
  assert.ok(text.includes('Generated Diagram: Recursive Neural Network Tree Structure'))
  assert.ok(!text.includes('flowchart TD'))
})
