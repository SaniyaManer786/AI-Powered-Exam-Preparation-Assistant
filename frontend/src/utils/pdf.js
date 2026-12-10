const PAGE_WIDTH = 595
const PAGE_HEIGHT = 842
const MARGIN = 52
const BOTTOM = 58
const LEADING = 15
const MAX_IMAGE_WIDTH = 470
const MAX_IMAGE_HEIGHT = 270
const PAGE_OBJECT_START = 7

const COLORS = {
  primary: '0.145 0.388 0.922',
  primaryDark: '0.090 0.145 0.329',
  heading: '0.059 0.090 0.165',
  text: '0.059 0.090 0.165',
  muted: '0.392 0.455 0.545',
  border: '0.788 0.765 0.847',
}

function ascii(value) {
  return new TextEncoder().encode(value)
}

function stripCitations(value) {
  return String(value ?? '')
    .replace(/\[\s*S\d+[^\]]*\]/gi, '')
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/\s+([.,;:])/g, '$1')
    .trim()
}

export function buildPdfFilename(academic = {}) {
  const clean = (value) =>
    String(value ?? '')
      .replace(/[<>:"/\\|?*\u0000-\u001f]/g, ' ')
      .replace(/\s+/g, '_')
      .replace(/_+/g, '_')
      .replace(/^[_\s.]+|[_\s.]+$/g, '')
  const year = clean(academic.year) || 'Year'
  const subject = clean(academic.subject) || 'Subject'
  return `${year}_${subject}.pdf`
}

function safeText(value) {
  return String(value ?? '')
    .replace(/[^\x20-\x7E]/g, '?')
    .replace(/\\/g, '\\\\')
    .replace(/\(/g, '\\(')
    .replace(/\)/g, '\\)')
}

function wrapText(text, maxChars) {
  const words = String(text).split(/\s+/).filter(Boolean)
  if (words.length === 0) return ['']
  const lines = []
  let current = ''
  words.forEach((word) => {
    const candidate = current ? `${current} ${word}` : word
    if (candidate.length <= maxChars) {
      current = candidate
    } else {
      if (current) lines.push(current)
      current = word.length > maxChars ? word.slice(0, maxChars) : word
    }
  })
  if (current) lines.push(current)
  return lines
}

function pushLine(lines, text, options = {}) {
  const size = options.size ?? 10
  const maxChars =
    options.maxChars ??
    Math.floor((PAGE_WIDTH - 2 * MARGIN - (options.indent ?? 0)) / (size * 0.52))
  wrapText(stripCitations(text), maxChars).forEach((part, index) => {
    lines.push({
      kind: 'text',
      text: index === 0 ? part : `${options.bullet ? '   ' : ''}${part}`,
      size,
      bold: Boolean(options.bold),
      center: Boolean(options.center),
      serif: Boolean(options.serif),
      color: options.color ?? COLORS.text,
      indent: options.indent ?? 0,
      spaceBefore: index === 0 ? options.spaceBefore ?? 0 : 0,
    })
  })
}

function pushImageBlock(lines, imageKey, image, caption, options = {}) {
  const maxWidth = options.maxWidth ?? MAX_IMAGE_WIDTH
  const maxHeight = options.maxHeight ?? MAX_IMAGE_HEIGHT
  const ratio = Math.min(
    maxWidth / image.width,
    maxHeight / image.height,
    1,
  )
  const width = Math.max(1, Math.round(image.width * ratio))
  const height = Math.max(1, Math.round(image.height * ratio))
  lines.push({
    kind: 'image',
    imageKey,
    image,
    caption,
    width,
    height,
    spaceBefore: 10,
  })
  pushLine(lines, caption, {
    size: 9,
    bold: true,
    color: COLORS.primary,
    spaceBefore: 4,
  })
}

function pushRule(lines, options = {}) {
  lines.push({
    kind: 'rule',
    color: options.color ?? COLORS.border,
    spaceBefore: options.spaceBefore ?? 0,
  })
}

export function buildDocumentBlocks({ academic, answers, imageMap = {} }) {
  const blocks = []

  pushLine(blocks, 'ExamPrep AI', {
    size: 16,
    bold: true,
    center: true,
    color: COLORS.primaryDark,
    spaceBefore: 4,
  })
  pushLine(blocks, 'SPPU Exam Preparation - Model Answers', {
    size: 18,
    bold: true,
    center: true,
    color: COLORS.primary,
    spaceBefore: 6,
  })
  pushLine(blocks, 'Generated answers with diagrams from your selected subject material.', {
    size: 9,
    center: true,
    color: COLORS.muted,
    spaceBefore: 4,
  })
  pushRule(blocks, { spaceBefore: 10, color: '0.820 0.796 0.863' })
  pushLine(blocks, `Branch: ${academic.branchLabel || academic.branchId || '-'}`, {
    size: 10,
    serif: true,
    spaceBefore: 10,
  })
  pushLine(blocks, `Year: ${academic.year || '-'}`, { size: 10, serif: true })
  pushLine(blocks, `Pattern: ${academic.pattern || '-'}`, { size: 10, serif: true })
  pushLine(blocks, `Semester: ${academic.semester || '-'}`, { size: 10, serif: true })
  pushLine(blocks, `Subject: ${academic.subject || '-'}`, { size: 10, serif: true })
  pushRule(blocks, { spaceBefore: 10, color: '0.820 0.796 0.863' })

  answers.forEach((item, index) => {
    pushLine(blocks, `Q${index + 1}. ${item.questionText}   (${item.marks} Marks)`, {
      size: 12,
      bold: true,
      serif: true,
      color: COLORS.heading,
      spaceBefore: 16,
    })
    pushLine(blocks, `Section ${item.section} | ${item.edited ? 'Edited answer' : 'Generated answer'}`, {
      size: 8,
      color: COLORS.muted,
      spaceBefore: 2,
    })
    pushLine(blocks, 'Answer:', {
      size: 12,
      bold: true,
      serif: true,
      color: COLORS.heading,
      spaceBefore: 8,
    })

    if (item.answer) {
      pushLine(blocks, item.answer.intro, {
        size: 10.5,
        serif: true,
        color: COLORS.text,
        spaceBefore: 4,
      })
      if (item.answer.insufficientContext) {
        pushLine(blocks, 'Note: the retrieved source context was insufficient for part of this question.', {
          size: 8.5,
          color: COLORS.muted,
          spaceBefore: 3,
        })
      }
      item.answer.sections.forEach((section) => {
        pushLine(blocks, section.heading, {
          size: 11,
          bold: true,
          serif: true,
          color: COLORS.heading,
          spaceBefore: 8,
        })
        section.points.forEach((point) => {
          pushLine(blocks, `- ${point}`, {
            size: 10.5,
            serif: true,
            color: COLORS.text,
            indent: 12,
            bullet: true,
          })
        })
      })
      if (item.answer.diagram?.code) {
        const diagramKey = `${item.id}:diagram`
        const diagram = imageMap[diagramKey]
        const title = item.answer.diagram.title || 'Generated diagram'
        if (diagram) {
          pushImageBlock(blocks, diagramKey, diagram, `Generated Diagram: ${title}`, {
            maxHeight: 320,
          })
        } else {
          pushLine(blocks, `Generated Diagram: ${title}`, {
            size: 10,
            bold: true,
            serif: true,
            color: COLORS.primary,
            spaceBefore: 8,
          })
          pushLine(blocks, 'The diagram could not be rendered for this PDF.', {
            size: 8.5,
            color: COLORS.muted,
            indent: 12,
          })
        }
      }
    } else {
      pushLine(blocks, item.error || 'Answer was not generated.', {
        size: 9,
        color: COLORS.muted,
      })
    }
  })

  return blocks
}

function blockHeight(block) {
  if (block.kind === 'image') return block.height + 8
  if (block.kind === 'rule') return 6
  return LEADING
}

function paginate(blocks) {
  const pages = []
  let current = []
  let y = PAGE_HEIGHT - MARGIN

  blocks.forEach((block) => {
    y -= block.spaceBefore || 0
    const height = blockHeight(block)
    if (y - height < BOTTOM) {
      pages.push(current)
      current = []
      y = PAGE_HEIGHT - MARGIN
    }
    if (block.kind === 'image') {
      current.push({ ...block, y: y - block.height })
      y -= block.height + 8
    } else if (block.kind === 'rule') {
      current.push({ ...block, y })
      y -= 6
    } else {
      current.push({ ...block, y })
      y -= LEADING
    }
  })

  if (current.length > 0 || pages.length === 0) pages.push(current)
  return pages
}

function contentForPage(blocks, pageNumber, totalPages, imageObjectIds, pageImages) {
  const commands = []
  blocks.forEach((block) => {
    if (block.kind === 'rule') {
      commands.push(`${block.color || COLORS.border} RG 0.8 w ${MARGIN} ${block.y.toFixed(2)} m ${PAGE_WIDTH - MARGIN} ${block.y.toFixed(2)} l S`)
      return
    }
    if (block.kind === 'image') {
      const name = pageImages.get(block.imageKey)
      const objectId = imageObjectIds.get(block.imageKey)
      if (!name || !objectId) return
      const x = (PAGE_WIDTH - block.width) / 2
      commands.push('0.886 0.91 0.941 RG 0.7 w')
      commands.push(`${(x - 2).toFixed(2)} ${(block.y - 2).toFixed(2)} ${(block.width + 4).toFixed(2)} ${(block.height + 4).toFixed(2)} re S`)
      commands.push(
        `q ${block.width} 0 0 ${block.height} ${x.toFixed(2)} ${block.y.toFixed(2)} cm /${name} Do Q`,
      )
      return
    }
    const font = block.bold ? (block.serif ? '/F4' : '/F2') : (block.serif ? '/F3' : '/F1')
    const textWidth = safeText(block.text).length * block.size * 0.5
    const x = block.center ? (PAGE_WIDTH - textWidth) / 2 : MARGIN + block.indent
    commands.push(
      `BT ${font} ${block.size} Tf ${block.color || COLORS.text} rg 1 0 0 1 ${x.toFixed(2)} ${block.y.toFixed(2)} Tm (${safeText(block.text)}) Tj ET`,
    )
  })
  commands.push(
    `BT /F1 8 Tf ${COLORS.muted} rg 1 0 0 1 ${MARGIN} 30 Tm (ExamPrep AI | Page ${pageNumber} of ${totalPages}) Tj ET`,
  )
  return commands.join('\n')
}

function imageObject(image) {
  const header = `<< /Type /XObject /Subtype /Image /Width ${image.width} /Height ${image.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${image.bytes.length + 1} >>\nstream\n`
  return [ascii(header), image.bytes, ascii('\nendstream')]
}

export function createPdfBlob({ academic, answers, imageMap = {} }) {
  const blocks = buildDocumentBlocks({ academic, answers, imageMap })
  const pages = paginate(blocks)
  const pageIds = pages.map((_, index) => PAGE_OBJECT_START + index * 2)
  const imageKeys = [
    ...new Set(
      pages.flatMap((page) =>
        page.filter((block) => block.kind === 'image').map((block) => block.imageKey),
      ),
    ),
  ]
  const imageObjectIds = new Map()
  const imageStartId = PAGE_OBJECT_START + pages.length * 2
  imageKeys.forEach((key, index) => imageObjectIds.set(key, imageStartId + index))

  const objects = []
  objects.push(ascii('<< /Type /Catalog /Pages 2 0 R >>'))
  const kids = pageIds.map((id) => `${id} 0 R`).join(' ')
  objects.push(ascii(`<< /Type /Pages /Kids [${kids}] /Count ${pages.length} >>`))
  objects.push(ascii('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'))
  objects.push(ascii('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>'))
  objects.push(ascii('<< /Type /Font /Subtype /Type1 /BaseFont /Times-Roman >>'))
  objects.push(ascii('<< /Type /Font /Subtype /Type1 /BaseFont /Times-Bold >>'))

  pages.forEach((pageBlocks, index) => {
    const pageId = pageIds[index]
    const contentId = pageId + 1
    const pageImages = new Map()
    let imageIndex = 0
    pageBlocks.forEach((block) => {
      if (block.kind !== 'image' || pageImages.has(block.imageKey)) return
      pageImages.set(block.imageKey, `Im${imageIndex}`)
      imageIndex += 1
    })
    const xobjects = [...pageImages.entries()]
      .map(([key, name]) => `/${name} ${imageObjectIds.get(key)} 0 R`)
      .join(' ')
    const content = contentForPage(
      pageBlocks,
      index + 1,
      pages.length,
      imageObjectIds,
      pageImages,
    )
    objects.push(
      ascii(
        `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PAGE_WIDTH} ${PAGE_HEIGHT}] /Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R /F4 6 0 R >> /XObject << ${xobjects} >> >> /Contents ${contentId} 0 R >>`,
      ),
    )
    objects.push(
      ascii(`<< /Length ${ascii(content).length + 1} >>\nstream\n${content}\nendstream`),
    )
  })

  imageKeys.forEach((key) => {
    objects.push(imageObject(imageMap[key]))
  })

  const chunks = []
  const offsets = [0]
  let length = 0
  const push = (chunk) => {
    chunks.push(chunk)
    length += chunk.length
  }

  push(ascii('%PDF-1.4\n'))
  objects.forEach((object, index) => {
    offsets.push(length)
    push(ascii(`${index + 1} 0 obj\n`))
    if (Array.isArray(object)) object.forEach(push)
    else push(object)
    push(ascii('\nendobj\n'))
  })

  const xrefOffset = length
  let xref = `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`
  offsets.slice(1).forEach((offset) => {
    xref += `${String(offset).padStart(10, '0')} 00000 n \n`
  })
  xref += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF`
  push(ascii(xref))

  return new Blob(chunks, { type: 'application/pdf' })
}

export async function createAnswersPdf(academic, answers) {
  const { prepareAnswerImages } = await import('./pdfImages.js')
  const imageMap = await prepareAnswerImages(answers)
  return createPdfBlob({ academic, answers, imageMap })
}

export function downloadPdfBlob(blob, academic) {
  if (!blob) throw new Error('Create the PDF before downloading it.')
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = buildPdfFilename(academic)
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1500)
}

export async function downloadAnswersPdf(academic, answers) {
  const blob = await createAnswersPdf(academic, answers)
  downloadPdfBlob(blob, academic)
  return blob
}
