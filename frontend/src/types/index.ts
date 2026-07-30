export interface Project {
  id: number
  name: string
  description: string | null
  status: string
  created_at: string
  updated_at: string
  vendor_count: number
  document_count: number
}

export interface Vendor {
  id: number
  project_id: number
  name: string
  created_at: string
  document_count: number
}

export interface Document {
  id: number
  vendor_id: number
  name: string
  doc_type: string
  source_url: string | null
  page_count: number
  chunk_count: number
  processed: boolean
  created_at: string
}

export interface FeatureEvidence {
  vendor: string
  feature_name: string
  description: string
  supporting_quote: string
  source_document: string
  page_number: number | null
  section: string | null
  url: string | null
  confidence: number
  chunk_id: string | null
}

export interface ExtractedFeature {
  feature_name: string
  category: string | null
  description: string
  evidence: FeatureEvidence
}

export interface VendorExtractionResult {
  vendor_id: number
  vendor_name: string
  features: ExtractedFeature[]
  total_documents_processed: number
  extraction_notes: string | null
}

export interface ExtractionResult {
  vendors: VendorExtractionResult[]
  total_features: number
  duplicates_detected: string[]
}

export interface NormalizedFeatureGroup {
  canonical_name: string
  category: string | null
  description: string
  aliases: string[]
  vendor_mappings: Record<string, string[]>
  merge_confidence: number
  merge_rationale: string | null
}

export interface NormalizationResult {
  normalized_features: NormalizedFeatureGroup[]
  unmerged_features: string[]
  conflicts_detected: Record<string, unknown>[]
}

export type FeaturePresence = 'supported' | 'not_found'

export interface FeatureComparisonRow {
  feature: string
  category: string | null
  vendor_presence: Record<string, FeaturePresence>
  vendor_evidence: Record<string, FeatureEvidence | null>
}

export interface VendorSummary {
  vendor_name: string
  total_features_found: number
  unique_features: string[]
  categories: Record<string, number>
}

export interface ComparisonStatistics {
  total_features: number
  unique_features: Record<string, number>
  common_features: string[]
  missing_features: Record<string, string[]>
  vendor_coverage: Record<string, number>
}

export interface ComparisonResult {
  executive_summary: string
  comparison_table: FeatureComparisonRow[]
  vendor_summaries: VendorSummary[]
  evidence_table: FeatureEvidence[]
  unique_features: Record<string, string[]>
  common_features: string[]
  missing_features: Record<string, string[]>
  statistics: ComparisonStatistics
  quality_checks: Record<string, boolean>
}

export interface FullAnalysisResult {
  extraction: ExtractionResult | null
  normalization: NormalizationResult | null
  comparison: ComparisonResult | null
}

export interface AnalysisRun {
  id: number
  project_id: number
  stage: string
  status: string
  progress: number
  message: string | null
  error: string | null
  started_at: string | null
  completed_at: string | null
  created_at: string
}

export interface AnalysisLog {
  id: number
  level: string
  message: string
  details: Record<string, unknown> | null
  created_at: string
}

export interface Revision {
  id: number
  project_id: number
  version: number
  note: string | null
  created_at: string
}
