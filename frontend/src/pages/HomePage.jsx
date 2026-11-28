
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Check,
  Globe2,
  LoaderCircle,
  Sparkles,
  Target,
  WandSparkles,
} from 'lucide-react'

import { startResearch } from '../services/researchService'
import AppShell from '../components/AppShell'

const prompts = [
  {
    icon: Globe2,
    label: 'Technology',
    text: 'What is the state of solid-state battery commercialization in 2026?',
  },
  {
    icon: BookOpen,
    label: 'Science',
    text: 'What does the latest evidence say about microplastics in drinking water?',
  },
  {
    icon: Target,
    label: 'Business',
    text: 'How are AI agents changing customer support operations?',
  },
]

export default function HomePage() {
  const [question, setQuestion] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')

  const navigate = useNavigate()

  async function submitResearch(value = question) {
    const cleaned = value.trim()

    if (!cleaned || submitting) return

    setSubmitting(true)
    setSubmitError('')

    try {
      const research = await startResearch(cleaned)

      navigate(`/research/${research.id}`)
    } catch (error) {
      setSubmitError(
        error.message || 'Research could not be started. Please try again.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AppShell>
      <div className="home-page mx-auto">
        <div className="home-hero">
          <div className="hero-label">
            <span className="hero-label-icon">
              <Sparkles size={13} />
            </span>
            YOUR RESEARCH DESK
          </div>

          <h1>
            What would you like
            <br />
            <em>to research?</em>
          </h1>

          <p className="hero-subtitle">
            Ask a complex question. Get a clear answer, grounded in evidence.
          </p>

          <form
            className="query-composer"
            onSubmit={(event) => {
              event.preventDefault()
              submitResearch()
            }}
          >
            <textarea
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (
                  (event.metaKey || event.ctrlKey) &&
                  event.key === 'Enter'
                ) {
                  event.preventDefault()
                  submitResearch()
                }
              }}
              placeholder="Ask anything you want to understand deeply…"
              rows={3}
              aria-label="Research question"
              disabled={submitting}
            />

            <div className="composer-bottom">
              <span className="composer-hint">
                <WandSparkles size={13} />
                ResearchAI will plan, search, and verify its findings
              </span>

              <button
                className="primary-button"
                type="submit"
                disabled={!question.trim() || submitting}
              >
                {submitting ? (
                  <>
                    <LoaderCircle size={15} className="animate-spin-slow" />
                    Researching…
                  </>
                ) : (
                  <>
                    Start research
                    <ArrowRight size={15} />
                  </>
                )}
              </button>
            </div>
          </form>

          {submitting && (
            <p className="composer-hint">
              Your research agent is working. This may take a few minutes.
              Please keep this page open.
            </p>
          )}

          {submitError && (
            <div className="form-error" role="alert">
              <span>{submitError}</span>
              <button
                type="button"
                onClick={() => submitResearch()}
                disabled={submitting}
              >
                Retry
              </button>
            </div>
          )}

          <div className="prompt-section">
            <div className="prompt-heading">
              <span>Need a starting point?</span>
              <span className="prompt-caption">TRY A RESEARCH PROMPT</span>
            </div>

            <div className="prompt-grid">
              {prompts.map(({ icon: Icon, label, text }) => (
                <button
                  type="button"
                  className="prompt-card"
                  key={label}
                  disabled={submitting}
                  onClick={() => {
                    setQuestion(text)
                    document
                      .querySelector('.query-composer textarea')
                      ?.focus()
                  }}
                >
                  <span className="prompt-icon">
                    <Icon size={15} />
                  </span>

                  <span className="prompt-card-text">
                    <span>{label}</span>
                    <strong>{text}</strong>
                  </span>

                  <ArrowUpRight size={14} className="prompt-arrow" />
                </button>
              ))}
            </div>
          </div>
        </div>

        <section className="how-it-works">
          <div className="how-heading">
            <div>
              <p className="eyebrow">BUILT FOR DEPTH</p>
              <h2>From open question to considered answer</h2>
            </div>

            <span className="how-note">
              A transparent research process
            </span>
          </div>

          <div className="process-grid">
            <div className="process-step">
              <span className="process-number">01</span>
              <div className="process-step-icon">
                <Target size={17} />
              </div>
              <h3>Plan with intent</h3>
              <p>
                Your question becomes a focused research plan with clear
                objectives.
              </p>
            </div>

            <div className="process-step">
              <span className="process-number">02</span>
              <div className="process-step-icon">
                <Globe2 size={17} />
              </div>
              <h3>Gather evidence</h3>
              <p>
                Sources are discovered, read, and assessed for relevance and
                quality.
              </p>
            </div>

            <div className="process-step">
              <span className="process-number">03</span>
              <div className="process-step-icon">
                <Check size={17} />
              </div>
              <h3>Verify and refine</h3>
              <p>
                Claims are cross-checked. Research continues when evidence
                needs more depth.
              </p>
            </div>

            <div className="process-step">
              <span className="process-number">04</span>
              <div className="process-step-icon">
                <BookOpen size={17} />
              </div>
              <h3>Read the full picture</h3>
              <p>
                A structured report brings findings, caveats, and citations
                together.
              </p>
            </div>
          </div>
        </section>

        <div className="home-footnote">
          <span className="footnote-dot" />
          Every finding links back to its source
          <span className="footnote-sep">·</span>
          Research can run multiple iterations
        </div>
      </div>
    </AppShell>
  )
}
