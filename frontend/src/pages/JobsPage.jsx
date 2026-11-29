
import { useEffect, useState } from 'react'
import { analyzeJob, createJob, getJobs } from '../services/api'

const initialForm = {
  title: '',
  raw_description: '',
  required_skills_input: '',
  preferred_skills_input: '',
  min_experience_years: '',
  education_requirement: '',
  responsibilities_input: '',
}

function splitLines(value) {
  return value
    .split(/\n|,/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function formatDate(value) {
  if (!value) return '\u2014'
  return new Date(value).toLocaleDateString()
}

export default function JobsPage() {
  const [jobs, setJobs] = useState([])
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [form, setForm] = useState(initialForm)
  const [showForm, setShowForm] = useState(false)
  const [analyzingJobId, setAnalyzingJobId] = useState(null)

  async function loadJobs() {
    try {
      setLoading(true)
      setError('')
      const data = await getJobs()
      setJobs(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadJobs()
  }, [])

  function handleChange(event) {
    const { name, value } = event.target
    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSuccess('')

    const payload = {
      title: form.title.trim(),
      raw_description: form.raw_description.trim(),
      required_skills_input: splitLines(form.required_skills_input),
      preferred_skills_input: splitLines(form.preferred_skills_input),
      min_experience_years:
        form.min_experience_years === ''
          ? null
          : Number(form.min_experience_years),
      education_requirement:
        form.education_requirement.trim() || null,
      responsibilities_input: splitLines(form.responsibilities_input),
    }

    try {
      setSubmitting(true)
      await createJob(payload)
      setForm(initialForm)
      setShowForm(false)
      setSuccess('Job created successfully.')
      await loadJobs()
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  async function handleAnalyzeJob(jobId) {
    try {
      setError('')
      setSuccess('')
      setAnalyzingJobId(jobId)

      await analyzeJob(jobId)

      setSuccess(`Job #${jobId} analyzed successfully.`)
      await loadJobs()
    } catch (err) {
      setError(err.message)
    } finally {
      setAnalyzingJobId(null)
    }
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">
            Jobs
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Create job descriptions and manage recruitment requirements.
          </p>
        </div>

        <button
          onClick={() => {
            setShowForm((value) => !value)
            setError('')
            setSuccess('')
          }}
          className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
        >
          {showForm ? 'Close Form' : '+ Create New Job'}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {success && (
        <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700">
          {success}
        </div>
      )}

      {showForm && (
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="mb-5 text-lg font-semibold text-slate-800">
            Create Job Description
          </h2>

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="mb-2 block text-sm font-medium text-slate-700">
                Job Title *
              </label>
              <input
                name="title"
                value={form.title}
                onChange={handleChange}
                required
                maxLength={255}
                placeholder="e.g. Python Backend Developer"
                className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-slate-700">
                Job Description *
              </label>
              <textarea
                name="raw_description"
                value={form.raw_description}
                onChange={handleChange}
                required
                minLength={20}
                maxLength={20000}
                rows={6}
                placeholder="Enter the complete job description..."
                className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
              <p className="mt-1 text-xs text-slate-400">
                Minimum 20 characters.
              </p>
            </div>

            <div className="grid gap-5 md:grid-cols-2">
              <div>
                <label className="mb-2 block text-sm font-medium text-slate-700">
                  Required Skills
                </label>
                <textarea
                  name="required_skills_input"
                  value={form.required_skills_input}
                  onChange={handleChange}
                  rows={4}
                  placeholder={'Python\nFastAPI\nSQL'}
                  className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-blue-500"
                />
                <p className="mt-1 text-xs text-slate-400">
                  Separate skills with commas or new lines.
                </p>
              </div>

              <div>
                <label className="mb-2 block text-sm font-medium text-slate-700">
                  Preferred Skills
                </label>
                <textarea
                  name="preferred_skills_input"
                  value={form.preferred_skills_input}
                  onChange={handleChange}
                  rows={4}
                  placeholder={'Docker\nAWS\nRedis'}
                  className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-blue-500"
                />
                <p className="mt-1 text-xs text-slate-400">
                  Separate skills with commas or new lines.
                </p>
              </div>
            </div>

            <div className="grid gap-5 md:grid-cols-2">
              <div>
                <label className="mb-2 block text-sm font-medium text-slate-700">
                  Minimum Experience (Years)
                </label>
                <input
                  type="number"
                  name="min_experience_years"
                  value={form.min_experience_years}
                  onChange={handleChange}
                  min="0"
                  max="50"
                  step="0.5"
                  placeholder="e.g. 2"
                  className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-blue-500"
                />
              </div>

              <div>
                <label className="mb-2 block text-sm font-medium text-slate-700">
                  Education Requirement
                </label>
                <input
                  name="education_requirement"
                  value={form.education_requirement}
                  onChange={handleChange}
                  maxLength={255}
                  placeholder="e.g. Bachelor's in Computer Science"
                  className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-blue-500"
                />
              </div>
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-slate-700">
                Responsibilities
              </label>
              <textarea
                name="responsibilities_input"
                value={form.responsibilities_input}
                onChange={handleChange}
                rows={4}
                placeholder={'Develop REST APIs\nMaintain databases\nWrite tests'}
                className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-blue-500"
              />
              <p className="mt-1 text-xs text-slate-400">
                Separate responsibilities with commas or new lines.
              </p>
            </div>

            <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-5">
              <button
                type="submit"
                disabled={submitting}
                className="rounded-lg bg-blue-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {submitting ? 'Creating...' : 'Create Job'}
              </button>

              <button
                type="button"
                onClick={() => {
                  setShowForm(false)
                  setForm(initialForm)
                }}
                className="rounded-lg border border-slate-300 px-6 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-200 p-5">
          <div>
            <h2 className="font-semibold text-slate-800">
              Existing Jobs
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              {jobs.length} job(s) found
            </p>
          </div>

          <button
            onClick={loadJobs}
            disabled={loading}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50"
          >
            Refresh
          </button>
        </div>

        {loading ? (
          <p className="p-8 text-center text-sm text-slate-500">
            Loading jobs...
          </p>
        ) : jobs.length === 0 ? (
          <div className="p-10 text-center">
            <p className="font-medium text-slate-700">
              No jobs created yet.
            </p>
            <p className="mt-2 text-sm text-slate-500">
              Create your first job to get started.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-4">Job Title</th>
                  <th className="px-5 py-4">Experience</th>
                  <th className="px-5 py-4">Education</th>
                  <th className="px-5 py-4">JD Status</th>
                  <th className="px-5 py-4">Created</th>
                  <th className="px-5 py-4">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-slate-50">
                    <td className="px-5 py-4 font-medium text-slate-800">
                      {job.title}
                      <span className="mt-1 block text-xs text-slate-400">
                        Job #{job.id}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-slate-600">
                      {job.min_experience_years == null
                        ? 'Not specified'
                        : `${job.min_experience_years} years`}
                    </td>
                    <td className="px-5 py-4 text-slate-600">
                      {job.education_requirement || 'Not specified'}
                    </td>
                    <td className="px-5 py-4">
                      <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-700">
                        {job.jd_analysis_status}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-slate-500">
                      {formatDate(job.created_at)}
                    </td>
                    <td className="px-5 py-4">
                      <button
                        onClick={() => handleAnalyzeJob(job.id)}
                        disabled={analyzingJobId !== null}
                        className="rounded-lg bg-blue-600 px-3 py-2 text-xs font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {analyzingJobId === job.id
                          ? 'Analyzing...'
                          : 'Analyze JD'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}




