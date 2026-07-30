import type {
  AnalysisLog,
  AnalysisRun,
  Document,
  FullAnalysisResult,
  Project,
  Revision,
  Vendor,
} from '@/types'

const API = '/api'

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${url}`, {
    headers: { 'Content-Type': 'application/json', ...options?.headers },
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `Request failed: ${res.status}`)
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

export const api = {
  health: () => request<{ status: string }>('/health'),

  listProjects: () => request<Project[]>('/projects'),
  getProject: (id: number) => request<Project>(`/projects/${id}`),
  createProject: (data: { name: string; description?: string }) =>
    request<Project>('/projects', { method: 'POST', body: JSON.stringify(data) }),
  updateProject: (id: number, data: { name?: string; description?: string }) =>
    request<Project>(`/projects/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteProject: (id: number) =>
    request<void>(`/projects/${id}`, { method: 'DELETE' }),

  listVendors: (projectId: number) =>
    request<Vendor[]>(`/projects/${projectId}/vendors`),
  createVendor: (projectId: number, name: string) =>
    request<Vendor>(`/projects/${projectId}/vendors`, {
      method: 'POST',
      body: JSON.stringify({ name }),
    }),
  deleteVendor: (projectId: number, vendorId: number) =>
    request<void>(`/projects/${projectId}/vendors/${vendorId}`, { method: 'DELETE' }),

  listDocuments: (projectId: number, vendorId: number) =>
    request<Document[]>(`/projects/${projectId}/vendors/${vendorId}/documents`),
  uploadDocument: (projectId: number, vendorId: number, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return fetch(`${API}/projects/${projectId}/vendors/${vendorId}/documents/upload`, {
      method: 'POST',
      body: form,
    }).then(async (res) => {
      if (!res.ok) throw new Error('Upload failed')
      return res.json() as Promise<Document>
    })
  },
  pasteText: (projectId: number, vendorId: number, name: string, content: string) =>
    request<Document>(`/projects/${projectId}/vendors/${vendorId}/documents/paste`, {
      method: 'POST',
      body: JSON.stringify({ name, content }),
    }),
  addUrl: (projectId: number, vendorId: number, name: string, url: string) =>
    request<Document>(`/projects/${projectId}/vendors/${vendorId}/documents/url`, {
      method: 'POST',
      body: JSON.stringify({ name, url }),
    }),
  deleteDocument: (projectId: number, vendorId: number, docId: number) =>
    request<void>(
      `/projects/${projectId}/vendors/${vendorId}/documents/${docId}`,
      { method: 'DELETE' }
    ),

  startAnalysis: (
    projectId: number,
    options?: {
      skip_ingestion?: boolean
      skip_extraction?: boolean
      rerun_normalization_only?: boolean
    }
  ) =>
    request<AnalysisRun>(`/projects/${projectId}/analysis/run`, {
      method: 'POST',
      body: JSON.stringify(options || {}),
    }),
  listRuns: (projectId: number) =>
    request<AnalysisRun[]>(`/projects/${projectId}/analysis/runs`),
  getRun: (projectId: number, runId: number) =>
    request<AnalysisRun>(`/projects/${projectId}/analysis/runs/${runId}`),
  getRunLogs: (projectId: number, runId: number) =>
    request<AnalysisLog[]>(`/projects/${projectId}/analysis/runs/${runId}/logs`),
  getResults: (projectId: number) =>
    request<FullAnalysisResult>(`/projects/${projectId}/analysis/results`),
  listRevisions: (projectId: number) =>
    request<Revision[]>(`/projects/${projectId}/analysis/revisions`),
  getRevision: (projectId: number, version: number) =>
    request<FullAnalysisResult>(`/projects/${projectId}/analysis/revisions/${version}`),

  exportComparison: (projectId: number, format: string) =>
    fetch(`${API}/projects/${projectId}/export/${format}`).then(async (res) => {
      if (!res.ok) throw new Error('Export failed')
      return res.blob()
    }),

  getLLMConfig: () =>
    request<{ provider: string; model: string; embedding_model: string }>('/config/llm'),
}
