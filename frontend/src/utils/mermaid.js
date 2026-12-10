let mermaidPromise = null
let renderCounter = 0

const MERMAID_CONFIG = {
  startOnLoad: false,
  securityLevel: 'strict',
  suppressErrorRendering: true,
  htmlLabels: false,
  theme: 'base',
  fontFamily: '"Trebuchet MS", Verdana, Arial, sans-serif',
  themeVariables: {
    background: '#ffffff',
    primaryColor: '#eef2ff',
    primaryTextColor: '#1f2937',
    primaryBorderColor: '#6366f1',
    secondaryColor: '#f8fafc',
    tertiaryColor: '#ffffff',
    lineColor: '#64748b',
    fontSize: '14px',
  },
  flowchart: {
    htmlLabels: false,
    useMaxWidth: true,
    curve: 'basis',
    nodeSpacing: 45,
    rankSpacing: 45,
    padding: 14,
  },
  sequence: {
    useMaxWidth: true,
    wrap: true,
    mirrorActors: false,
    actorMargin: 48,
    boxMargin: 8,
    messageMargin: 32,
  },
  block: { useMaxWidth: true, padding: 14 },
  class: { useMaxWidth: true },
  state: { useMaxWidth: true },
  er: { useMaxWidth: true },
  gantt: { useMaxWidth: true },
  mindmap: { useMaxWidth: true },
  timeline: { useMaxWidth: true },
}

function loadMermaid() {
  if (!mermaidPromise) {
    mermaidPromise = import('mermaid').then((module) => {
      const mermaid = module.default
      mermaid.initialize(MERMAID_CONFIG)
      return mermaid
    })
  }
  return mermaidPromise
}

export function normalizeMermaid(input) {
  if (input == null) return ''
  let code = String(input).trim()
  if (!code) return ''
  code = code
    .replace(/^```[a-zA-Z0-9_-]*\s*\n?/, '')
    .replace(/\n?```\s*$/, '')
    .trim()
  if (!code.includes('\n') && /\\n/.test(code)) {
    code = code.replace(/\\n/g, '\n').replace(/\\t/g, '\t')
  }
  code = code.replace(/^mermaid\s*\n+/i, '')
  return code.trim()
}

export async function renderMermaidSvg(code, id) {
  const normalized = normalizeMermaid(code)
  if (!normalized) throw new Error('Empty Mermaid diagram.')
  const mermaid = await loadMermaid()
  const renderId = id || `mermaid-diagram-${Date.now()}-${++renderCounter}`
  try {
    const result = await mermaid.render(renderId, normalized)
    const svg = String(result?.svg ?? '')
    if (!svg.includes('<svg')) throw new Error('Mermaid returned an empty diagram.')
    return { svg, code: normalized, id: renderId }
  } finally {
    if (typeof document !== 'undefined') {
      const leftover = document.getElementById(renderId)
      if (leftover && leftover.tagName !== 'SVG') leftover.remove()
    }
  }
}

export function ensureSvgSize(svg) {
  const source = String(svg ?? '')
  if (!source.includes('<svg')) throw new Error('Invalid SVG.')
  const viewBoxMatch = source.match(/viewBox="([^"]+)"/i)
  let viewWidth = 0
  let viewHeight = 0
  if (viewBoxMatch) {
    const parts = viewBoxMatch[1].trim().split(/[\s,]+/).map(Number)
    if (parts.length === 4 && parts[2] > 0 && parts[3] > 0) {
      viewWidth = parts[2]
      viewHeight = parts[3]
    }
  }
  if (!viewWidth || !viewHeight) {
    const widthMatch = source.match(/\bwidth="([\d.]+)"/i)
    const heightMatch = source.match(/\bheight="([\d.]+)"/i)
    viewWidth = widthMatch ? Number(widthMatch[1]) : 800
    viewHeight = heightMatch ? Number(heightMatch[1]) : 600
  }
  const width = Math.max(1, Math.round(viewWidth))
  const height = Math.max(1, Math.round(viewHeight))
  const viewBox = viewBoxMatch ? viewBoxMatch[1] : `0 0 ${width} ${height}`
  const output = source.replace(/<svg\b([^>]*)>/i, (match, attrs) => {
    let next = String(attrs)
      .replace(/\swidth="[^"]*"/i, '')
      .replace(/\sheight="[^"]*"/i, '')
      .replace(/\sstyle="[^"]*"/i, '')
      .replace(/\sviewBox="[^"]*"/i, '')
    if (!/\sxmlns=/.test(next)) next += ' xmlns="http://www.w3.org/2000/svg"'
    return `<svg${next} width="${width}" height="${height}" viewBox="${viewBox}">`
  })
  return { svg: output, width, height }
}

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image()
    image.onload = () => resolve(image)
    image.onerror = () => reject(new Error('Could not decode the rendered diagram.'))
    image.src = url
  })
}

export async function renderMermaidToJpeg(code, options = {}) {
  const { svg } = await renderMermaidSvg(code)
  const sized = ensureSvgSize(svg)
  const svgBlob = new Blob([sized.svg], { type: 'image/svg+xml;charset=utf-8' })
  const url = URL.createObjectURL(svgBlob)
  try {
    const image = await loadImage(url)
    const maxSize = options.maxSize ?? 1600
    const scale = Math.min(maxSize / sized.width, maxSize / sized.height, 1)
    const width = Math.max(1, Math.round(sized.width * scale))
    const height = Math.max(1, Math.round(sized.height * scale))
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const context = canvas.getContext('2d')
    context.fillStyle = '#ffffff'
    context.fillRect(0, 0, width, height)
    context.imageSmoothingEnabled = true
    context.imageSmoothingQuality = 'high'
    context.drawImage(image, 0, 0, width, height)
    const jpeg = await new Promise((resolve, reject) => {
      canvas.toBlob(
        (value) => (value ? resolve(value) : reject(new Error('Could not encode the diagram.'))),
        'image/jpeg',
        options.quality ?? 0.92,
      )
    })
    return {
      bytes: new Uint8Array(await jpeg.arrayBuffer()),
      width,
      height,
    }
  } finally {
    URL.revokeObjectURL(url)
  }
}
