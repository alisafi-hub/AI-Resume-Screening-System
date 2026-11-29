
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { getScreeningResults } from '../services/api'

function formatScore(value) {
  return typeof value === 'number' ? `${value.toFixed(1)}%` : '—'
}

function recommendationStyle(value) {
  const recommendation = (value || '').toLowerCase()

  if (recommendation.includes('strong') || recommendation.includes('recommended')) {
    return 'bg-green-50 text-green-700'
  }

  if (recommendation.includes('reject') || recommendation.includes('not suitable')) {
    return 'bg-red-50 text-red-700'
  }

  return 'bg-amber-50 text-amber-700'
}

export default function ScreeningResultsPage() {
  const { sessionId } = useParams()
  const navigate = useNavigate()

  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function loadResults() {
    try {
      setLoading(true)
      setError('')

      const result = await getScreeningResults(sessionId)
      setData(result)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadResults()
  }, [sessionId])

  if (loading) {
    return (
      <div className="py-16 text-center text-slate-500">
        Loading screening results...
      </div>
    )
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6">
        <h2 className="font-semibold text-red-700">
          Unable to load screening results
        </h2>
        <p className="mt-2 text-sm text-red-600">{error}</p>

        <button
          onClick={loadResults}
          className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
        >
          Try Again
        </button>
      </div>
    )
  }

  if (!data) return null

  const results = data.results || []

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">
            Screening Results
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Ranked candidate results for screening session #{data.session_id}
          </p>
        </div>

        <button
          onClick={() => navigate('/screening')}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Back to Screening
        </button>
      </div>

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          ['Total Resumes', data.total_resumes],
          ['Processed', data.processed_count],
          ['Failed', data.failed_count],
          ['Ranked Candidates', results.length],
        ].map(([label, value]) => (
          <div
            key={label}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <p className="text-sm text-slate-500">{label}</p>
            <p className="mt-2 text-3xl font-bold text-slate-800">
              {value ?? 0}
            </p>
          </div>
        ))}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 p-5">
          <h2 className="font-semibold text-slate-800">
            Candidate Rankings
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Candidates are ranked using job requirement alignment scores.
          </p>
        </div>

        {results.length === 0 ? (
          <div className="p-10 text-center">
            <p className="font-medium text-slate-700">
              No screening results available.
            </p>
            <p className="mt-2 text-sm text-slate-500">
              Check the session status or return to the Screening page.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-4">Rank</th>
                  <th className="px-5 py-4">Candidate</th>
                  <th className="px-5 py-4">Resume</th>
                  <th className="px-5 py-4">Overall Score</th>
                  <th className="px-5 py-4">AI Recommendation</th>
                  <th className="px-5 py-4">HR Decision</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">
                {results.map((item) => (
                  <tr key={item.result_id} className="hover:bg-slate-50">
                    <td className="px-5 py-4 font-semibold text-slate-700">
                      {item.rank ?? '—'}
                    </td>

                    <td className="px-5 py-4">
                      <button
  onClick={() => navigate(`/screening/result/${item.result_id}`)}
  className="text-left font-medium text-blue-700 hover:text-blue-900 hover:underline"
>
  {item.candidate_name || `Candidate #${item.candidate_id}`}
</button>
                      <p className="mt-1 text-xs text-slate-400">
                        ID: {item.candidate_id}
                      </p>
                    </td>

                    <td className="px-5 py-4 text-slate-600">
                      {item.original_filename}
                    </td>

                    <td className="px-5 py-4">
                      <span className="font-bold text-blue-700">
                        {formatScore(item.scores?.overall_score)}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <span className={`rounded-full px-3 py-1 text-xs font-medium ${recommendationStyle(item.ai_recommendation)}`}>
                        {item.ai_recommendation || 'Pending review'}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <span className="text-xs text-slate-600">
                        {item.hr_decision || 'Pending HR review'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="font-semibold text-slate-800">
          Understanding the Results
        </h2>

        <p className="mt-2 text-sm leading-6 text-slate-600">
          The overall score represents alignment between the candidate's
          resume and the selected job requirements. It is not a prediction
          of future job performance.
        </p>

        <p className="mt-2 text-sm leading-6 text-slate-600">
          AI recommendations are suggestions only. Human reviewers must
          make all final hiring decisions.
        </p>
      </section>
    </div>
  )
}


