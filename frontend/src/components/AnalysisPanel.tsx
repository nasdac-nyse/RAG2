import { Play, RefreshCw, Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import type { AnalysisLog, AnalysisRun } from '@/types'

interface AnalysisPanelProps {
  runs: AnalysisRun[]
  logs: AnalysisLog[]
  isRunning: boolean
  onRun: (options?: { rerun_normalization_only?: boolean }) => Promise<void>
  onExport: (format: string) => Promise<void>
  vendorCount: number
  documentCount: number
}

export function AnalysisPanel({
  runs,
  logs,
  isRunning,
  onRun,
  onExport,
  vendorCount,
  documentCount,
}: AnalysisPanelProps) {
  const latestRun = runs[0]
  const canRun = vendorCount >= 2 && documentCount > 0

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Analysis Pipeline</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {!canRun && (
            <p className="text-sm text-muted-foreground">
              Add at least 2 vendors with documents before running analysis.
            </p>
          )}

          <div className="flex flex-wrap gap-2">
            <Button onClick={() => onRun()} disabled={!canRun || isRunning}>
              <Play className="mr-2 h-4 w-4" />
              {isRunning ? 'Running...' : 'Run Full Analysis'}
            </Button>
            <Button
              variant="outline"
              onClick={() => onRun({ rerun_normalization_only: true })}
              disabled={isRunning || !latestRun || latestRun.status !== 'completed'}
            >
              <RefreshCw className="mr-2 h-4 w-4" />
              Re-run Normalization
            </Button>
          </div>

          {latestRun && (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span>
                  Status: <strong>{latestRun.status}</strong>
                  {latestRun.message && ` — ${latestRun.message}`}
                </span>
                <span>{latestRun.progress}%</span>
              </div>
              <Progress value={latestRun.progress} />
              {latestRun.error && (
                <p className="text-sm text-destructive">{latestRun.error}</p>
              )}
            </div>
          )}

          {latestRun?.status === 'completed' && (
            <div className="flex flex-wrap gap-2 pt-2">
              <span className="text-sm text-muted-foreground mr-2 self-center">Export:</span>
              {['csv', 'excel', 'markdown', 'pdf'].map((fmt) => (
                <Button key={fmt} variant="outline" size="sm" onClick={() => onExport(fmt)}>
                  <Download className="mr-1 h-3 w-3" />
                  {fmt.toUpperCase()}
                </Button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {logs.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Analysis Logs</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="max-h-64 overflow-y-auto space-y-1 font-mono text-xs">
              {logs.map((log) => (
                <div
                  key={log.id}
                  className={`p-1.5 rounded ${
                    log.level === 'error'
                      ? 'bg-red-50 text-red-800 dark:bg-red-950 dark:text-red-200'
                      : log.level === 'warning'
                        ? 'bg-yellow-50 text-yellow-800 dark:bg-yellow-950 dark:text-yellow-200'
                        : ''
                  }`}
                >
                  <span className="text-muted-foreground">
                    {new Date(log.created_at).toLocaleTimeString()}
                  </span>{' '}
                  [{log.level}] {log.message}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Pipeline Stages</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-2 text-sm">
            {[
              { stage: 'Agent 1', name: 'Feature Extraction', desc: 'Extract capabilities from docs' },
              { stage: 'Agent 2', name: 'Feature Normalization', desc: 'Merge equivalent feature names' },
              { stage: 'Agent 3', name: 'Comparison', desc: 'Generate battle card matrix' },
            ].map((s) => (
              <div key={s.stage} className="flex items-center gap-3 rounded-md border p-3">
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 text-primary text-xs font-bold">
                  {s.stage.split(' ')[1]}
                </div>
                <div>
                  <p className="font-medium">{s.name}</p>
                  <p className="text-xs text-muted-foreground">{s.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
