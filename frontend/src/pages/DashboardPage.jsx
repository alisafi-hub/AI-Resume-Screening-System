
import { useEffect, useState } from 'react'
import {
  getDashboardStats,
  getRecentScreeningActivity,
} from '../services/api'

const statCards = [
  {
    label: 'Total Jobs',
    key: 'total_jobs',
    color: 'bg-blue-50 text-blue-700',
  },
  {
    label: 'Total Candidates',
    key: 'total_candidates',
    color: 'bg-purple-50 text-purple-700',
  },
  {
    label: 'Total Resumes',
    key: 'total_resumes',
    color: 'bg-indigo-50 text-indigo-700',
  },
  {
    label: 'Screening Sessions',
    key: 'total_screening_sessions',
    color: 'bg-cyan-50 text-cyan-700',
  },
  {
    label: 'Approved',
    key: 'approved_count',
    color: 'bg-green-50 text-green-700',
  },
  {
    label: 'Rejected',
    key: 'rejected_count',
    color: 'bg-red-50 text-red-700',
  },
  {
    label: 'Needs More Review',
    key: 'needs_more_review_count',
    color: 'bg-amber-50 text-amber-700',
  },
  {
    label: 'Pending Review',
    key: 'pending_review_count',
    color: 'bg-slate-100 text-slate-700',
  },
]

export default function DashboardPage() {
 const [stats, setStats] = useState(null)
const [activity, setActivity] = useState([])
const [activityError, setActivityError] = useState('')
const [loading, setLoading] = useState(true)
const [error, setError] = useState('')

  async function loadDashboard() {
    try {
      setLoading(true)
      setError('')

      const [statsResult, activityResult] = await Promise.allSettled([
        getDashboardStats(),
        getRecentScreeningActivity(),
      ])

      if (statsResult.status === 'rejected') {
        throw statsResult.reason
      }

      setStats(statsResult.value)

      if (activityResult.status === 'fulfilled') {
        setActivity(activityResult.value || [])
        setActivityError('')
      } else {
        setActivity([])
        setActivityError(activityResult.reason.message)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadDashboard()
  }, [])

  if (loading) {
    return (
      <div className="py-16 text-center text-slate-500">
        Loading dashboard statistics...
      </div>
    )
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6">
        <h2 className="font-semibold text-red-700">
          Unable to load dashboard
        </h2>
        <p className="mt-2 text-sm text-red-600">{error}</p>
        <button
          onClick={loadDashboard}
          className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
        >
          Try Again
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Overview of your recruitment and screening activity.
          </p>
        </div>

        <button
          onClick={loadDashboard}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Refresh
        </button>
      </div>

      <section>
        <h2 className="mb-4 text-lg font-semibold text-slate-800">
          Recruitment Overview
        </h2>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {statCards.map((card) => (
            <div
              key={card.key}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <p className="text-sm text-slate-500">
                {card.label}
              </p>
              <p className="mt-3 text-3xl font-bold text-slate-800">
                {stats[card.key] ?? 0}
              </p>
              <span
                className={`mt-3 inline-block rounded-full px-3 py-1 text-xs font-medium ${card.color}`}
              >
                Live database data
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-slate-800">
            Average Screening Score
          </h2>
          <p className="mt-3 text-4xl font-bold text-blue-600">
            {Number(stats.average_screening_score ?? 0).toFixed(1)}%
          </p>
          <p className="mt-2 text-sm text-slate-500">
            Average score across completed screening results.
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-slate-800">
            Getting Started
          </h2>
          <p className="mt-2 text-sm text-slate-500">
            Start by creating a job, uploading candidate resumes,
            and running AI screening.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <a
              href="/jobs"
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              Manage Jobs
            </a>
            <a
              href="/screening"
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Start Screening
            </a>
          </div>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="font-semibold text-slate-800">
              Recent Screening Activity
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Your five most recent screening sessions.
            </p>
          </div>
          <span className="text-xs text-slate-400">
            Latest 5 sessions
          </span>
        </div>

        {activityError ? (
          <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
            Unable to load recent activity: {activityError}
          </p>
        ) : activity.length === 0 ? (
          <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
            No screening activity yet. Run a screening to see recent sessions here.
          </p>
        ) : (
          <div className="space-y-3">
            {activity.map((item) => (
              <div
                key={item.session_id}
                className="rounded-lg border border-slate-100 p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="font-medium text-slate-800">
                      {item.job_title}
                    </h3>
                    <p className="mt-1 text-xs text-slate-400">
                      Session #{item.session_id} ·{" "}
                      {new Date(item.created_at).toLocaleString()}
                    </p>
                  </div>
                  <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-medium capitalize text-blue-700">
                    {item.status.replaceAll("_", " ")}
                  </span>
                </div>

                <div className="mt-3 flex flex-wrap gap-4 text-sm text-slate-600">
                  <span>
                    Total: <strong>{item.total_resumes}</strong>
                  </span>
                  <span>
                    Processed: <strong>{item.processed_count}</strong>
                  </span>
                  <span>
                    Failed: <strong>{item.failed_count}</strong>
                  </span>
                </div>
                                <div className="mt-4">
                  <a
                    href={`/screening/${item.session_id}`}
                    className="text-sm font-medium text-blue-600 hover:text-blue-800 hover:underline"
                  >
                    View Results →
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <p className="text-xs leading-5 text-slate-400">
        AI-generated recommendations support HR review. Final hiring
        decisions must always remain with human reviewers.
      </p>
    </div>
  )
}


