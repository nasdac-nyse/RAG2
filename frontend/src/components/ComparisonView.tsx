import { useState } from 'react'
import { Search, Check, X, ChevronDown, ChevronRight } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import type { ComparisonResult, FeatureEvidence, FeaturePresence } from '@/types'

interface ComparisonViewProps {
  comparison: ComparisonResult
}

export function ComparisonView({ comparison }: ComparisonViewProps) {
  const [search, setSearch] = useState('')
  const [vendorFilter, setVendorFilter] = useState<string>('all')
  const [selectedEvidence, setSelectedEvidence] = useState<FeatureEvidence | null>(null)

  const vendorNames =
    comparison.vendor_summaries?.map((v) => v.vendor_name) ||
    Object.keys(comparison.comparison_table[0]?.vendor_presence || {})

  const filteredRows = comparison.comparison_table.filter((row) => {
    const matchesSearch =
      !search ||
      row.feature.toLowerCase().includes(search.toLowerCase()) ||
      (row.category || '').toLowerCase().includes(search.toLowerCase())

    const matchesVendor =
      vendorFilter === 'all' ||
      row.vendor_presence[vendorFilter] === 'supported'

    return matchesSearch && matchesVendor
  })

  const PresenceIcon = ({ presence }: { presence: FeaturePresence }) =>
    presence === 'supported' ? (
      <Check className="h-5 w-5 text-green-600" />
    ) : (
      <X className="h-5 w-5 text-red-400" />
    )

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Executive Summary</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm leading-relaxed">{comparison.executive_summary}</p>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardContent className="pt-6">
            <p className="text-2xl font-bold">{comparison.statistics.total_features}</p>
            <p className="text-sm text-muted-foreground">Total Features</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <p className="text-2xl font-bold">{comparison.common_features.length}</p>
            <p className="text-sm text-muted-foreground">Common Features</p>
          </CardContent>
        </Card>
        {vendorNames.map((vendor) => (
          <Card key={vendor}>
            <CardContent className="pt-6">
              <p className="text-2xl font-bold">
                {comparison.statistics.unique_features[vendor] || 0}
              </p>
              <p className="text-sm text-muted-foreground">Unique to {vendor}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="flex gap-4">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Search features..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-10"
          />
        </div>
        <select
          className="rounded-md border border-input bg-background px-3 py-2 text-sm"
          value={vendorFilter}
          onChange={(e) => setVendorFilter(e.target.value)}
        >
          <option value="all">All Vendors</option>
          {vendorNames.map((v) => (
            <option key={v} value={v}>
              {v}
            </option>
          ))}
        </select>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Feature Comparison Table</CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b">
                <th className="p-3 text-left font-medium">Feature</th>
                <th className="p-3 text-left font-medium">Category</th>
                {vendorNames.map((v) => (
                  <th key={v} className="p-3 text-center font-medium">
                    {v}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filteredRows.map((row) => (
                <tr key={row.feature} className="border-b hover:bg-muted/50">
                  <td className="p-3 font-medium">{row.feature}</td>
                  <td className="p-3 text-muted-foreground">{row.category || '—'}</td>
                  {vendorNames.map((vendor) => {
                    const presence = row.vendor_presence[vendor] || 'not_found'
                    const evidence = row.vendor_evidence[vendor]
                    return (
                      <td key={vendor} className="p-3 text-center">
                        <button
                          className="inline-flex items-center justify-center"
                          onClick={() => evidence && setSelectedEvidence(evidence)}
                          disabled={!evidence}
                          title={
                            presence === 'supported'
                              ? 'Click to view evidence'
                              : 'Not found in documentation'
                          }
                        >
                          <PresenceIcon presence={presence} />
                        </button>
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      <EvidenceTable
        evidence={comparison.evidence_table}
        onSelect={setSelectedEvidence}
      />

      <Dialog open={!!selectedEvidence} onOpenChange={() => setSelectedEvidence(null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>{selectedEvidence?.feature_name}</DialogTitle>
          </DialogHeader>
          {selectedEvidence && (
            <div className="space-y-4">
              <div>
                <p className="text-sm font-medium text-muted-foreground">Vendor</p>
                <p>{selectedEvidence.vendor}</p>
              </div>
              <div>
                <p className="text-sm font-medium text-muted-foreground">Supporting Quote</p>
                <blockquote className="mt-1 rounded-md border-l-4 border-primary bg-muted p-3 text-sm italic">
                  "{selectedEvidence.supporting_quote}"
                </blockquote>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-sm font-medium text-muted-foreground">Source Document</p>
                  <p className="text-sm">{selectedEvidence.source_document}</p>
                </div>
                <div>
                  <p className="text-sm font-medium text-muted-foreground">Page</p>
                  <p className="text-sm">{selectedEvidence.page_number ?? 'N/A'}</p>
                </div>
                <div>
                  <p className="text-sm font-medium text-muted-foreground">Section</p>
                  <p className="text-sm">{selectedEvidence.section || 'N/A'}</p>
                </div>
                <div>
                  <p className="text-sm font-medium text-muted-foreground">Confidence</p>
                  <p className="text-sm">{(selectedEvidence.confidence * 100).toFixed(0)}%</p>
                </div>
              </div>
              {selectedEvidence.url && (
                <div>
                  <p className="text-sm font-medium text-muted-foreground">URL</p>
                  <a
                    href={selectedEvidence.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-sm text-primary hover:underline"
                  >
                    {selectedEvidence.url}
                  </a>
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function EvidenceTable({
  evidence,
  onSelect,
}: {
  evidence: FeatureEvidence[]
  onSelect: (ev: FeatureEvidence) => void
}) {
  const [expanded, setExpanded] = useState(false)

  return (
    <Card>
      <CardHeader
        className="cursor-pointer"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            {expanded ? <ChevronDown className="h-5 w-5" /> : <ChevronRight className="h-5 w-5" />}
            Evidence Table ({evidence.length} entries)
          </CardTitle>
        </div>
      </CardHeader>
      {expanded && (
        <CardContent className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b">
                <th className="p-2 text-left">Feature</th>
                <th className="p-2 text-left">Vendor</th>
                <th className="p-2 text-left">Quote</th>
                <th className="p-2 text-left">Source</th>
                <th className="p-2 text-left">Page</th>
              </tr>
            </thead>
            <tbody>
              {evidence.map((ev, i) => (
                <tr
                  key={i}
                  className="border-b hover:bg-muted/50 cursor-pointer"
                  onClick={() => onSelect(ev)}
                >
                  <td className="p-2 font-medium">{ev.feature_name}</td>
                  <td className="p-2">{ev.vendor}</td>
                  <td className="p-2 max-w-xs truncate">{ev.supporting_quote}</td>
                  <td className="p-2">{ev.source_document}</td>
                  <td className="p-2">{ev.page_number ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      )}
    </Card>
  )
}
