import { useEffect, useState } from 'react'
import { ensureSvgSize, normalizeMermaid, renderMermaidSvg } from '../../utils/mermaid'

let diagramCounter = 0

export default function MermaidDiagram({ code, title, className = '' }) {
  const normalized = normalizeMermaid(code)
  const [result, setResult] = useState({ code: '', svg: '', error: false })

  useEffect(() => {
    if (!normalized) return undefined
    let active = true
    const renderId = `mermaid-diagram-${Date.now()}-${++diagramCounter}`
    renderMermaidSvg(normalized, renderId)
      .then((rendered) => {
        if (!active) return
        const sized = ensureSvgSize(rendered.svg)
        setResult({ code: normalized, svg: sized.svg, error: false })
      })
      .catch(() => {
        if (active) setResult({ code: normalized, svg: '', error: true })
      })
    return () => {
      active = false
    }
  }, [normalized])

  if (!normalized || (result.error && result.code === normalized)) {
    return (
      <p className="notice-text mermaid-fallback">
        The diagram could not be rendered for this answer.
      </p>
    )
  }

  if (result.code !== normalized || !result.svg) {
    return <p className="notice-text">Rendering diagram...</p>
  }

  return (
    <div
      className={`mermaid-diagram ${className}`.trim()}
      role="img"
      aria-label={title || 'Generated diagram'}
      dangerouslySetInnerHTML={{ __html: result.svg }}
    />
  )
}
