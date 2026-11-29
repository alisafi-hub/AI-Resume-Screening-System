
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  getJobs,
  uploadResumes,
  getResumesByJob,
  processResumes,
  runScreening,
} from '../services/api'


const MAX_FILE_SIZE = 5 * 1024 * 1024
const MAX_FILES = 50
const ALLOWED_TYPES = ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']

export default function ScreeningPage() {
  const navigate = useNavigate()
const [screening, setScreening] = useState(false)
  const [jobs, setJobs] = useState([])
  const [selectedJob, setSelectedJob] = useState('')
  const [files, setFiles] = useState([])
  const [resumes, setResumes] = useState([])
  const [uploadResults, setUploadResults] = useState(null)
  const [processSummary, setProcessSummary] = useState(null)

  const [loadingJobs, setLoadingJobs] = useState(true)
  const [loadingResumes, setLoadingResumes] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [processing, setProcessing] = useState(false)

  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    async function loadJobs() {
      try {
        const data = await getJobs()
        setJobs(data)

        if (data.length > 0) {
          setSelectedJob(String(data[0].id))
        }
      } catch (err) {
        setError(err.message)
      } finally {
        setLoadingJobs(false)
      }
    }

    loadJobs()
  }, [])

  async function loadResumes(jobId) {
    if (!jobId) {
      setResumes([])
      return
    }

    try {
      setLoadingResumes(true)
      const data = await getResumesByJob(jobId)
      setResumes(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoadingResumes(false)
    }
  }

  useEffect(() => {
    if (selectedJob) {
      setFiles([])
      setUploadResults(null)
      setProcessSummary(null)
      setMessage('')
      loadResumes(selectedJob)
    } else {
      setResumes([])
    }
  }, [selectedJob])

  function handleFileChange(event) {
    setError('')
    setMessage('')
    setUploadResults(null)
    setProcessSummary(null)

    const selectedFiles = Array.from(event.target.files || [])
    const validFiles = []
    const rejected = []

    if (selectedFiles.length > MAX_FILES) {
      setError(`You can select a maximum of ${MAX_FILES} files at once.`)
      event.target.value = ''
      setFiles([])
      return
    }

    selectedFiles.forEach((file) => {
      const extension = file.name.split('.').pop().toLowerCase()
      const validExtension = ['pdf', 'docx'].includes(extension)

      if (!validExtension) {
        rejected.push(`${file.name}: Only PDF and DOCX files are supported.`)
      } else if (file.size > MAX_FILE_SIZE) {
        rejected.push(`${file.name}: File exceeds the 5 MB limit.`)
      } else if (file.size === 0) {
        rejected.push(`${file.name}: Empty files are not allowed.`)
      } else {
        validFiles.push(file)
      }
    })

    setFiles(validFiles)

    if (rejected.length > 0) {
      setError(rejected.join('\n'))
    }

    event.target.value = ''
  }

  async function handleUpload() {
    if (!selectedJob || files.length === 0) {
      setError('Please select a job and at least one resume.')
      return
    }

    try {
      setUploading(true)
      setError('')
      setMessage('')
      setUploadResults(null)
      setProcessSummary(null)

      const result = await uploadResumes(Number(selectedJob), files)

      setUploadResults(result)
      setFiles([])
      setMessage('Upload operation completed.')

      await loadResumes(selectedJob)
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

  async function handleProcess() {
    if (!selectedJob) return

    try {
      setProcessing(true)
      setError('')
      setMessage('')
      setProcessSummary(null)

      const result = await processResumes(Number(selectedJob))

      setProcessSummary(result)
      setMessage('Resume processing completed.')

      await loadResumes(selectedJob)
    } catch (err) {
      setError(err.message)
    } finally {
      setProcessing(false)
    }
  }
async function handleRunScreening() {
  if (!selectedJob) {
    setError('Please select a job first.')
    return
  }

  const parsedResumes = resumes.filter(
    (resume) => resume.parse_status === 'parsed'
  )

  if (parsedResumes.length === 0) {
    setError('Please process at least one resume successfully before running AI screening.')
    return
  }

  try {
    setScreening(true)
    setError('')
    setMessage('')

    const result = await runScreening(Number(selectedJob))

    if (!result?.session_id) {
      throw new Error('Screening started, but no session ID was returned.')
    }

    navigate(`/screening/${result.session_id}`)
  } catch (err) {
    setError(err.message)
  } finally {
    setScreening(false)
  }
}
  function statusStyle(status) {
    const styles = {
      accepted: 'bg-green-50 text-green-700',
      parsed: 'bg-green-50 text-green-700',
      text_extracted: 'bg-blue-50 text-blue-700',
      needs_ocr: 'bg-amber-50 text-amber-700',
      failed: 'bg-red-50 text-red-700',
      duplicate: 'bg-amber-50 text-amber-700',
      rejected: 'bg-red-50 text-red-700',
    }

    return styles[status] || 'bg-slate-100 text-slate-600'
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">
          Resume Screening
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Upload candidate resumes and process them against job requirements.
        </p>
      </div>

      {error && (
        <div className="whitespace-pre-line rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {message && (
        <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700">
          {message}
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="font-semibold text-slate-800">1. Select Job</h2>
        <p className="mt-1 text-sm text-slate-500">
          Choose the job for which you want to screen candidates.
        </p>

        {loadingJobs ? (
          <p className="mt-4 text-sm text-slate-500">Loading jobs...</p>
        ) : jobs.length === 0 ? (
          <p className="mt-4 text-sm text-amber-700">
            No jobs found. Create a job first.
          </p>
        ) : (
          <select
            value={selectedJob}
            onChange={(event) => setSelectedJob(event.target.value)}
            className="mt-4 w-full max-w-xl rounded-lg border border-slate-300 bg-white px-4 py-3 text-sm outline-none focus:border-blue-500"
          >
            {jobs.map((job) => (
              <option key={job.id} value={job.id}>
                {job.title} (Job #{job.id})
              </option>
            ))}
          </select>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="font-semibold text-slate-800">2. Upload Resumes</h2>
        <p className="mt-1 text-sm text-slate-500">
          Select PDF or DOCX files for the selected job.
        </p>

        <div className="mt-5 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-8 text-center">
          <p className="font-medium text-slate-700">
            Choose candidate resume files
          </p>
          <p className="mt-2 text-xs text-slate-500">
            PDF or DOCX · Maximum 5 MB per file · Up to 50 files
          </p>

          <input
            type="file"
            multiple
            accept=".pdf,.docx"
            disabled={!selectedJob || uploading || processing}
            onChange={handleFileChange}
            className="mt-5 block w-full max-w-sm mx-auto text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-blue-50 file:px-4 file:py-2 file:font-medium file:text-blue-700 hover:file:bg-blue-100"
          />
        </div>

        {files.length > 0 && (
          <div className="mt-5">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-700">
                Selected files ({files.length})
              </h3>
              <button
                onClick={() => setFiles([])}
                className="text-sm text-red-600 hover:text-red-700"
              >
                Clear all
              </button>
            </div>

            <ul className="mt-3 divide-y divide-slate-100 rounded-lg border border-slate-200">
              {files.map((file, index) => (
                <li
                  key={`${file.name}-${index}`}
                  className="flex items-center justify-between gap-3 px-4 py-3 text-sm"
                >
                  <span className="truncate text-slate-700">{file.name}</span>
                  <span className="shrink-0 text-xs text-slate-400">
                    {(file.size / (1024 * 1024)).toFixed(2)} MB
                  </span>
                </li>
              ))}
            </ul>

            <button
              onClick={handleUpload}
              disabled={uploading || !selectedJob}
              className="mt-4 rounded-lg bg-blue-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {uploading ? 'Uploading...' : 'Upload Resumes'}
            </button>
          </div>
        )}

        {uploadResults && (
          <div className="mt-6 rounded-lg border border-slate-200 p-5">
            <h3 className="font-semibold text-slate-800">Upload Summary</h3>
            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
              {[
                ['Accepted', uploadResults.summary.accepted, 'text-green-700'],
                ['Duplicates', uploadResults.summary.duplicate, 'text-amber-700'],
                ['Rejected', uploadResults.summary.rejected, 'text-red-700'],
              ].map(([label, value, color]) => (
                <div key={label} className="rounded-lg bg-slate-50 p-4">
                  <p className="text-sm text-slate-500">{label}</p>
                  <p className={`mt-1 text-2xl font-bold ${color}`}>{value}</p>
                </div>
              ))}
            </div>

            <div className="mt-4 space-y-2">
              {uploadResults.files.map((file, index) => (
                <div
                  key={`${file.filename}-${index}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-100 p-3 text-sm"
                >
                  <span className="break-all text-slate-700">{file.filename}</span>
                  <span className={`rounded-full px-3 py-1 text-xs font-medium ${statusStyle(file.status)}`}>
                    {file.status}
                  </span>
                  {file.message && (
                    <p className="w-full text-xs text-slate-500">{file.message}</p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold text-slate-800">3. Process Resumes</h2>
            <p className="mt-1 text-sm text-slate-500">
              Extract candidate information from uploaded resumes.
            </p>
          </div>

          <button
            onClick={handleProcess}
            disabled={!selectedJob || processing || uploading || resumes.length === 0}
            className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {processing ? 'Processing...' : 'Process Resumes'}
          </button>
          <button
  onClick={handleRunScreening}
  disabled={
    !selectedJob ||
    screening ||
    processing ||
    uploading ||
    !resumes.some((resume) => resume.parse_status === 'parsed')
  }
  className="rounded-lg bg-green-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-green-700 disabled:cursor-not-allowed disabled:opacity-50"
>
  {screening ? 'Running AI Screening...' : 'Run AI Screening'}
</button>
        </div>

        {processSummary && (
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              ['Total', processSummary.total],
              ['Processed', processSummary.processed],
              ['Failed', processSummary.failed],
              ['Skipped', processSummary.skipped],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg bg-slate-50 p-4">
                <p className="text-sm text-slate-500">{label}</p>
                <p className="mt-1 text-2xl font-bold text-slate-800">{value}</p>
              </div>
            ))}
          </div>
        )}

        <div className="mt-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-700">
              Uploaded Resumes
            </h3>
            <button
              onClick={() => loadResumes(selectedJob)}
              disabled={!selectedJob || loadingResumes}
              className="text-sm font-medium text-blue-600 hover:text-blue-700 disabled:opacity-50"
            >
              {loadingResumes ? 'Refreshing...' : 'Refresh'}
            </button>
          </div>

          {loadingResumes ? (
            <p className="py-6 text-center text-sm text-slate-500">
              Loading resumes...
            </p>
          ) : resumes.length === 0 ? (
            <p className="rounded-lg bg-slate-50 p-6 text-center text-sm text-slate-500">
              No resumes uploaded for this job yet.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Candidate / File</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Parse Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {resumes.map((resume) => (
                    <tr key={resume.id}>
                      <td className="px-4 py-3">
                        <p className="font-medium text-slate-800">
                          {resume.candidate_name || 'Candidate pending extraction'}
                        </p>
                        <p className="mt-1 text-xs text-slate-500">
                          {resume.original_filename}
                        </p>
                      </td>
                      <td className="px-4 py-3 uppercase text-slate-500">
                        {resume.file_type}
                      </td>
                      <td className="px-4 py-3">
                        <span className={`rounded-full px-3 py-1 text-xs font-medium ${statusStyle(resume.parse_status)}`}>
                          {resume.parse_status}
                        </span>
                        {resume.parse_error && (
                          <p className="mt-1 text-xs text-red-600">
                            {resume.parse_error}
                          </p>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      <p className="text-xs leading-5 text-slate-400">
        AI-generated information and recommendations are decision-support tools.
        Human reviewers remain responsible for all hiring decisions.
      </p>
    </div>
  )
}
