import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  timeout: 60000,
  headers: {
    Accept: 'application/json',
  },
})

async function request(config) {
  try {
    const response = await api.request(config)
    return response.data.data
  } catch (error) {
   const backendError = error.response?.data?.error
const detail = error.response?.data?.detail

const message =
  backendError?.message ||
  detail?.message ||
  (typeof detail === 'string' ? detail : null) ||
  error.message ||
  'Something went wrong. Please try again.'

throw new Error(message)
  }
}

// Health
export const getHealth = () =>
  request({ method: 'GET', url: '/health' })

// Dashboard
export const getDashboardStats = () =>
  request({ method: 'GET', url: '/api/dashboard/stats' })

export const getRecentScreeningActivity = () =>
  request({
    method: 'GET',
    url: '/api/dashboard/recent-activity',
  })

// Jobs
export const getJobs = (page = 1, pageSize = 20) =>
  request({
    method: 'GET',
    url: '/api/jobs',
    params: { page, page_size: pageSize },
  })

export const getJob = (jobId) =>
  request({ method: 'GET', url: `/api/jobs/${jobId}` })

export const analyzeJob = (jobId) =>
  request({
    method: 'POST',
    url: `/api/jobs/${jobId}/analyze`,
  })

export const createJob = (jobData) =>
  request({
    method: 'POST',
    url: '/api/jobs',
    data: jobData,
  })

// Resumes
export const uploadResumes = (jobId, files) => {
  const formData = new FormData()
  formData.append('job_id', jobId)

  files.forEach((file) => {
    formData.append('files', file)
  })

  return request({
    method: 'POST',
    url: '/api/resumes/upload',
    data: formData,
  })
}

export const processResumes = (jobId) => {
  const formData = new FormData()
  formData.append('job_id', jobId)

  return request({
    method: 'POST',
    url: '/api/resumes/process',
    data: formData,
  })
}

export const getResumes = (params = {}) =>
  request({
    method: 'GET',
    url: '/api/resumes',
    params,
  })

export const getResumeFileUrl = (resumeId) =>
  `${api.defaults.baseURL}/api/resumes/${resumeId}/file`

// Screening
export const runScreening = (jobId) => {
  const formData = new FormData()
  formData.append('job_id', jobId)

  return request({
    method: 'POST',
    url: '/api/screening/run',
    data: formData,
  })
}

export const getScreeningResults = (sessionId) =>
  request({
    method: 'GET',
    url: `/api/screening/${sessionId}/results`,
  })

export const getScreeningResult = (resultId) =>
  request({
    method: 'GET',
    url: `/api/screening/results/${resultId}`,
  })

export const saveHRDecision = (resultId, decision, comment = null) =>
  request({
    method: 'POST',
    url: `/api/screening/results/${resultId}/decision`,
    data: { decision, comment },
  })

// Candidates
export const deleteCandidate = (candidateId) =>
  request({
    method: 'DELETE',
    url: `/api/candidates/${candidateId}`,
  })
  
// Resume processing
export const getResumesByJob = (jobId) =>
  getResumes({ job_id: jobId, page: 1, page_size: 100 })
export default api


