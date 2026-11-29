
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  getScreeningResult,
  saveHRDecision,
} from '../services/api'

function formatScore(value) {
  return typeof value === 'number' ? `${value.toFixed(1)}%` : '\u2014'
}

function Section({ title, children }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="mb-4 font-semibold text-slate-800">{title}</h2>
      {children}
    </section>
  )
}

function DetailList({ items, emptyMessage = 'No information available.' }) {
  if (!items?.length) {
    return <p className="text-sm text-slate-500">{emptyMessage}</p>
  }

  return (
    <ul className="space-y-3">
      {items.map((item, index) => (
        <li
          key={index}
          className="rounded-lg bg-slate-50 p-3 text-sm text-slate-700"
        >
          {typeof item === 'string' ? item : (
            <pre className="whitespace-pre-wrap font-sans">
              {JSON.stringify(item, null, 2)}
            </pre>
          )}
        </li>
      ))}
    </ul>
  )
}

function SkillList({ title, skills, emptyMessage }) {
  return (
    <div>
      <h3 className="mb-3 text-sm font-semibold text-slate-700">{title}</h3>

      {!skills?.length ? (
        <p className="text-sm text-slate-500">{emptyMessage}</p>
      ) : (
        <div className="space-y-3">
          {skills.map((item, index) => (
            <div
              key={`${item.skill}-${index}`}
              className="rounded-lg border border-slate-200 p-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium text-slate-800">
                  {item.skill}
                </span>
                <span className="text-xs text-slate-500">
                  {item.match_type || 'Skill'}
                  {typeof item.credit === 'number'
                    ? ` \u00b7 ${formatScore(item.credit * 100)}`
                    : ''}
                </span>
              </div>

              {item.evidence && (
                <p className="mt-2 text-sm text-slate-600">
                  Evidence: {item.evidence}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function CandidateDetailPage() {
  const { resultId } = useParams()
  const navigate = useNavigate()

  const [candidate, setCandidate] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [decision, setDecision] = useState('needs_more_review')
  const [comment, setComment] = useState('')
  const [saving, setSaving] = useState(false)
  const [decisionMessage, setDecisionMessage] = useState('')

  async function loadCandidate() {
    try {
      setLoading(true)
      setError('')

      const result = await getScreeningResult(resultId)
      setCandidate(result)
      setDecision(result.hr_decision || 'needs_more_review')
    } catch (err) {
      setError(err.message || 'Unable to load candidate details.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadCandidate()
  }, [resultId])

  async function handleDecisionSubmit(event) {
    event.preventDefault()

    try {
      setSaving(true)
      setDecisionMessage('')

      await saveHRDecision(
        Number(resultId),
        decision,
        comment.trim() || null
      )

      setDecisionMessage('HR decision saved successfully.')
      await loadCandidate()
      setComment('')
    } catch (err) {
      setDecisionMessage(err.message || 'Unable to save HR decision.')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="py-16 text-center text-slate-500">
        Loading candidate details...
      </div>
    )
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6">
        <h2 className="font-semibold text-red-700">
          Unable to load candidate
        </h2>
        <p className="mt-2 text-sm text-red-600">{error}</p>
        <button
          onClick={loadCandidate}
          className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white"
        >
          Try Again
        </button>
      </div>
    )
  }

  if (!candidate) return null

  const scores = candidate.scores

  const scoreItems = [
    ['Required Skills', scores?.required_skills_score],
    ['Experience', scores?.experience_score],
    ['Education', scores?.education_score],
    ['Responsibilities', scores?.responsibilities_score],
    ['Preferred Skills', scores?.preferred_skills_score],
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">
            Candidate Details
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Review candidate information and AI screening analysis.
          </p>
        </div>

        <button
          onClick={() => navigate(-1)}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Back to Results
        </button>
      </div>

      <Section title="Candidate Profile">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <p className="text-xs text-slate-500">Candidate Name</p>
            <p className="mt-1 font-semibold text-slate-800">
              {candidate.candidate_name || `Candidate #${candidate.candidate_id}`}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Candidate ID</p>
            <p className="mt-1 font-medium text-slate-800">
              {candidate.candidate_id}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Resume</p>
            <p className="mt-1 break-all font-medium text-slate-800">
              {candidate.original_filename}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Screening Status</p>
            <p className="mt-1 font-medium text-slate-800">
              {candidate.status}
            </p>
          </div>
        </div>
      </Section>

      <Section title="Overall Screening Score">
        <p className="text-4xl font-bold text-blue-700">
          {formatScore(scores?.overall_score)}
        </p>

        <div className="mt-6 space-y-4">
          {scoreItems.map(([label, value]) => (
            <div key={label}>
              <div className="mb-1 flex justify-between text-sm">
                <span className="text-slate-600">{label}</span>
                <span className="font-medium text-slate-800">
                  {formatScore(value)}
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-blue-600"
                  style={{
                    width: `${Math.min(100, Math.max(0, value || 0))}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>

        {scores?.flags?.length > 0 && (
          <div className="mt-5">
            <h3 className="mb-2 text-sm font-semibold text-slate-700">
              Score Flags
            </h3>
            <DetailList items={scores.flags} />
          </div>
        )}
      </Section>

      <Section title="Skills Analysis">
        <div className="grid gap-6 lg:grid-cols-2">
          <SkillList
            title="Matched Skills"
            skills={candidate.matched_skills}
            emptyMessage="No matched skills found."
          />
          <SkillList
            title="Missing Required Skills"
            skills={candidate.missing_required_skills}
            emptyMessage="No missing required skills."
          />
        </div>

        <div className="mt-6">
          <SkillList
            title="Missing Preferred Skills"
            skills={candidate.missing_preferred_skills}
            emptyMessage="No missing preferred skills."
          />
        </div>
      </Section>

      <Section title="Experience and Projects">
        <div className="grid gap-6 lg:grid-cols-2">
          <div>
            <h3 className="mb-3 text-sm font-semibold text-slate-700">
              Relevant Experience
            </h3>
            <DetailList items={candidate.relevant_experience} />
          </div>
          <div>
            <h3 className="mb-3 text-sm font-semibold text-slate-700">
              Relevant Projects
            </h3>
            <DetailList items={candidate.relevant_projects} />
          </div>
        </div>
      </Section>

      <Section title="Education Alignment">
        <p className="text-sm leading-6 text-slate-600">
          {candidate.education_alignment || 'No education alignment information available.'}
        </p>
      </Section>

      <Section title="AI Analysis">
        <div className="grid gap-6 lg:grid-cols-2">
          <div>
            <h3 className="mb-3 text-sm font-semibold text-green-700">
              Strengths
            </h3>
            <DetailList items={candidate.strengths} />
          </div>
          <div>
            <h3 className="mb-3 text-sm font-semibold text-amber-700">
              Potential Gaps
            </h3>
            <DetailList items={candidate.potential_gaps} />
          </div>
        </div>

        <div className="mt-6 border-t border-slate-100 pt-5">
          <h3 className="mb-2 text-sm font-semibold text-slate-700">
            AI Explanation
          </h3>
          <p className="whitespace-pre-wrap text-sm leading-6 text-slate-600">
            {candidate.explanation || 'No explanation available.'}
          </p>
        </div>
      </Section>

      <Section title="HR Review and Decision">
        <p className="mb-4 text-sm text-slate-600">
          Current HR decision:{' '}
          <span className="font-semibold text-slate-800">
            {candidate.hr_decision || 'Pending HR review'}
          </span>
        </p>

        <form onSubmit={handleDecisionSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="hr-decision"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              HR Decision
            </label>
            <select
              id="hr-decision"
              value={decision}
              onChange={(event) => setDecision(event.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
            >
              <option value="approved">Approve</option>
              <option value="rejected">Reject</option>
              <option value="needs_more_review">Needs More Review</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="hr-comment"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Reviewer Comment (Optional)
            </label>
            <textarea
              id="hr-comment"
              value={comment}
              onChange={(event) => setComment(event.target.value)}
              maxLength={2000}
              rows={4}
              placeholder="Enter your review comments..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
            />
            <p className="mt-1 text-right text-xs text-slate-400">
              {comment.length}/2000
            </p>
          </div>

          {decisionMessage && (
            <p className="text-sm text-slate-700" role="status">
              {decisionMessage}
            </p>
          )}

          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {saving ? 'Saving Decision...' : 'Save HR Decision'}
          </button>
        </form>
      </Section>

      <p className="text-xs leading-5 text-slate-500">
        AI scores and recommendations indicate alignment with job requirements.
        They do not predict future job performance or replace human judgment.
      </p>
    </div>
  )
}
