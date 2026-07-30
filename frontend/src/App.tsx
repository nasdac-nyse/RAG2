import { useCallback, useEffect, useState } from 'react'
import { Layout } from '@/components/Layout'
import { ProjectList } from '@/components/ProjectList'
import { ProjectDetail } from '@/pages/ProjectDetail'
import { api } from '@/services/api'
import type { Project } from '@/types'

export default function App() {
  const [darkMode, setDarkMode] = useState(() => {
    return localStorage.getItem('theme') === 'dark'
  })
  const [projects, setProjects] = useState<Project[]>([])
  const [selectedProject, setSelectedProject] = useState<Project | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode)
    localStorage.setItem('theme', darkMode ? 'dark' : 'light')
  }, [darkMode])

  const loadProjects = useCallback(async () => {
    try {
      const data = await api.listProjects()
      setProjects(data)
    } catch (err) {
      console.error('Failed to load projects:', err)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadProjects()
  }, [loadProjects])

  const handleCreate = async (name: string, description: string) => {
    await api.createProject({ name, description: description || undefined })
    await loadProjects()
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Delete this project and all its data?')) return
    await api.deleteProject(id)
    if (selectedProject?.id === id) setSelectedProject(null)
    await loadProjects()
  }

  const handleSelect = async (project: Project) => {
    const fresh = await api.getProject(project.id)
    setSelectedProject(fresh)
  }

  return (
    <Layout darkMode={darkMode} onToggleDarkMode={() => setDarkMode(!darkMode)}>
      {loading ? (
        <div className="flex items-center justify-center py-20">
          <p className="text-muted-foreground">Loading...</p>
        </div>
      ) : selectedProject ? (
        <ProjectDetail
          project={selectedProject}
          onBack={() => setSelectedProject(null)}
          onRefresh={loadProjects}
        />
      ) : (
        <ProjectList
          projects={projects}
          onSelect={handleSelect}
          onCreate={handleCreate}
          onDelete={handleDelete}
        />
      )}
    </Layout>
  )
}
