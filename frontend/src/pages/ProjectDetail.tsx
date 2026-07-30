import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { VendorPanel } from '@/components/VendorPanel'
import { AnalysisPanel } from '@/components/AnalysisPanel'
import { ComparisonView } from '@/components/ComparisonView'
import { api } from '@/services/api'
import type {
  AnalysisLog,
  AnalysisRun,
  ComparisonResult,
  Document,
  ExtractionResult,
  NormalizationResult,
  Project,
  Vendor,
} from '@/types'

interface ProjectDetailProps {
  project: Project
  onBack: () => void
  onRefresh: () => void
}

export function ProjectDetail({ project, onBack, onRefresh }: ProjectDetailProps) {
  const [vendors, setVendors] = useState<Vendor[]>([])
  const [documents, setDocuments] = useState<Record<number, Document[]>>({})
  const [runs, setRuns] = useState<AnalysisRun[]>([])
  const [logs, setLogs] = useState<AnalysisLog[]>([])
  const [extraction, setExtraction] = useState<ExtractionResult | null>(null)
  const [normalization, setNormalization] = useState<NormalizationResult | null>(null)
  const [comparison, setComparison] = useState<ComparisonResult | null>(null)
  const [isRunning, setIsRunning] = useState(false)

  const loadVendors = useCallback(async () => {
    const v = await api.listVendors(project.id)
    setVendors(v)
    const docs: Record<number, Document[]> = {}
    for (const vendor of v) {
      docs[vendor.id] = await api.listDocuments(project.id, vendor.id)
    }
    setDocuments(docs)
  }, [project.id])

  const loadAnalysis = useCallback(async () => {
    try {
      const r = await api.listRuns(project.id)
      setRuns(r)
      if (r.length > 0) {
        const latestLogs = await api.getRunLogs(project.id, r[0].id)
        setLogs(latestLogs)
        if (r[0].status === 'running' || r[0].status === 'queued') {
          setIsRunning(true)
        } else {
          setIsRunning(false)
        }
      }
      const results = await api.getResults(project.id)
      setExtraction(results.extraction)
      setNormalization(results.normalization)
      setComparison(results.comparison)
    } catch {
      setExtraction(null)
      setNormalization(null)
      setComparison(null)
    }
  }, [project.id])

  useEffect(() => {
    loadVendors()
    loadAnalysis()
  }, [loadVendors, loadAnalysis])

  useEffect(() => {
    if (!isRunning) return
    const interval = setInterval(loadAnalysis, 3000)
    return () => clearInterval(interval)
  }, [isRunning, loadAnalysis])

  const docCount = Object.values(documents).reduce((sum, d) => sum + d.length, 0)

  const handleRun = async (options?: { rerun_normalization_only?: boolean }) => {
    setIsRunning(true)
    await api.startAnalysis(project.id, options)
    setTimeout(loadAnalysis, 1000)
    onRefresh()
  }

  const handleExport = async (format: string) => {
    const blob = await api.exportComparison(project.id, format)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `battle_card.${format === 'excel' ? 'xlsx' : format}`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div>
      <div className="mb-6 flex items-center gap-4">
        <Button variant="ghost" size="icon" onClick={onBack}>
          <ArrowLeft className="h-5 w-5" />
        </Button>
        <div>
          <h2 className="text-2xl font-bold">{project.name}</h2>
          <p className="text-sm text-muted-foreground">
            {vendors.length} vendors · {docCount} documents · {project.status}
          </p>
        </div>
      </div>

      <Tabs defaultValue="vendors">
        <TabsList>
          <TabsTrigger value="vendors">Vendors & Documents</TabsTrigger>
          <TabsTrigger value="analysis">Analysis</TabsTrigger>
          <TabsTrigger value="extraction">Extracted Features</TabsTrigger>
          <TabsTrigger value="normalization">Normalized Features</TabsTrigger>
          <TabsTrigger value="comparison">Comparison</TabsTrigger>
        </TabsList>

        <TabsContent value="vendors" className="mt-4">
          <VendorPanel
            vendors={vendors}
            documents={documents}
            onAddVendor={async (name) => {
              await api.createVendor(project.id, name)
              await loadVendors()
              onRefresh()
            }}
            onDeleteVendor={async (vendorId) => {
              await api.deleteVendor(project.id, vendorId)
              await loadVendors()
              onRefresh()
            }}
            onUpload={async (vendorId, file) => {
              await api.uploadDocument(project.id, vendorId, file)
              await loadVendors()
              onRefresh()
            }}
            onPaste={async (vendorId, name, content) => {
              await api.pasteText(project.id, vendorId, name, content)
              await loadVendors()
              onRefresh()
            }}
            onAddUrl={async (vendorId, name, url) => {
              await api.addUrl(project.id, vendorId, name, url)
              await loadVendors()
              onRefresh()
            }}
            onDeleteDocument={async (vendorId, docId) => {
              await api.deleteDocument(project.id, vendorId, docId)
              await loadVendors()
              onRefresh()
            }}
          />
        </TabsContent>

        <TabsContent value="analysis" className="mt-4">
          <AnalysisPanel
            runs={runs}
            logs={logs}
            isRunning={isRunning}
            onRun={handleRun}
            onExport={handleExport}
            vendorCount={vendors.length}
            documentCount={docCount}
          />
        </TabsContent>

        <TabsContent value="extraction" className="mt-4">
          {extraction ? (
            <div className="space-y-4">
              <p className="text-sm text-muted-foreground">
                {extraction.total_features} features extracted across{' '}
                {extraction.vendors.length} vendors
              </p>
              {extraction.vendors.map((vr) => (
                <div key={vr.vendor_id} className="rounded-lg border p-4">
                  <h3 className="font-semibold mb-2">
                    {vr.vendor_name} ({vr.features.length} features)
                  </h3>
                  <div className="space-y-2">
                    {vr.features.map((f, i) => (
                      <div key={i} className="text-sm border-l-2 border-primary/30 pl-3">
                        <p className="font-medium">{f.feature_name}</p>
                        <p className="text-muted-foreground">{f.description}</p>
                        <p className="text-xs italic mt-1">
                          "{f.evidence.supporting_quote.substring(0, 150)}..."
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-muted-foreground">No extraction results yet. Run analysis first.</p>
          )}
        </TabsContent>

        <TabsContent value="normalization" className="mt-4">
          {normalization ? (
            <div className="space-y-4">
              <p className="text-sm text-muted-foreground">
                {normalization.normalized_features.length} canonical features
              </p>
              {normalization.normalized_features.map((group, i) => (
                <div key={i} className="rounded-lg border p-4">
                  <h3 className="font-semibold">{group.canonical_name}</h3>
                  {group.category && (
                    <span className="text-xs bg-muted px-2 py-0.5 rounded">{group.category}</span>
                  )}
                  {group.aliases.length > 0 && (
                    <p className="text-sm text-muted-foreground mt-1">
                      Aliases: {group.aliases.join(', ')}
                    </p>
                  )}
                  <p className="text-xs mt-1">
                    Merge confidence: {(group.merge_confidence * 100).toFixed(0)}%
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-muted-foreground">
              No normalization results yet. Run analysis first.
            </p>
          )}
        </TabsContent>

        <TabsContent value="comparison" className="mt-4">
          {comparison ? (
            <ComparisonView comparison={comparison} />
          ) : (
            <p className="text-muted-foreground">
              No comparison results yet. Run analysis first.
            </p>
          )}
        </TabsContent>
      </Tabs>
    </div>
  )
}
