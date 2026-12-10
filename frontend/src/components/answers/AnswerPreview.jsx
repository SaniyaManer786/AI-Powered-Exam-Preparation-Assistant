import AnswerAccordion from './AnswerAccordion'

export default function AnswerPreview({
  answers,
  onSave,
  onRegenerate,
  savingIds = [],
  regeneratingIds = [],
}) {
  if (answers.length === 0) {
    return <div className="empty-state">No answers have been generated yet.</div>
  }

  return (
    <div className="answer-scroll">
      {answers.map((item, index) => (
        <AnswerAccordion
          key={item.id}
          item={item}
          index={index}
          defaultOpen={index === 0}
          onSave={onSave}
          onRegenerate={onRegenerate}
          saving={savingIds.includes(item.id)}
          regenerating={regeneratingIds.includes(item.id)}
        />
      ))}
    </div>
  )
}
