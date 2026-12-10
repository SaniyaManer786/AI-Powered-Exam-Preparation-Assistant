import { Check } from 'lucide-react'
import { useLocation } from 'react-router-dom'

const steps = [
  'Academic Details',
  'PYQ Analysis',
  'Question Selection',
  'Answer Generation',
  'PDF Download',
]

const routeSteps = {
  '/academic-details': 0,
  '/pyq-analysis': 1,
  '/questions': 2,
  '/select-questions': 2,
  '/generating-answers': 3,
  '/answers-preview': 3,
  '/document-ready': 4,
  '/pdf-preview': 4,
}

export default function WorkflowStepper() {
  const { pathname } = useLocation()
  const activeStep = routeSteps[pathname]

  if (activeStep === undefined) return null

  return (
    <nav className="workflow-stepper" aria-label="Workflow progress">
      <div className="workflow-inner">
        <div className="workflow-track">
          {steps.map((step, index) => {
            const state = index < activeStep ? 'is-complete' : index === activeStep ? 'is-current' : 'is-upcoming'

            return (
              <div className="workflow-step-wrap" key={step}>
                <div className={`workflow-step ${state}`} aria-current={index === activeStep ? 'step' : undefined}>
                  <span className="workflow-step-circle">
                    {index < activeStep ? <Check size={14} strokeWidth={3} /> : index + 1}
                  </span>
                  <span className="workflow-step-label">{step}</span>
                </div>
                {index < steps.length - 1 && (
                  <span className={`workflow-line ${index < activeStep ? 'is-complete' : ''}`} aria-hidden="true" />
                )}
              </div>
            )
          })}
        </div>
      </div>
    </nav>
  )
}
