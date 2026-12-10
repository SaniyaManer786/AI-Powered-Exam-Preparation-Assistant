import { renderMermaidToJpeg } from './mermaid.js'

export async function prepareAnswerImages(answers) {
  const imageMap = {}
  for (const item of answers) {
    if (item.answer?.diagram?.code) {
      const diagramKey = `${item.id}:diagram`
      try {
        imageMap[diagramKey] = await renderMermaidToJpeg(item.answer.diagram.code)
      } catch {
        imageMap[diagramKey] = null
      }
    }
  }
  return imageMap
}
