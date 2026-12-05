import type { components } from '../api-types'

export type ActionResponse = components['schemas']['ActionResponse']
export type HealthResponse = components['schemas']['HealthResponse']
export type SystemStatus = components['schemas']['SystemStatusResponse']
export type ProviderStatus = components['schemas']['ProviderStatus']
export type AIStatus = components['schemas']['AIStatusResponse']
export type Job = components['schemas']['JobOut']
export type Candidate = components['schemas']['CandidateListItem']
export type CandidateDetail = components['schemas']['CandidateDetail']
export type CandidateSource = components['schemas']['CandidateSourceOut']
export type Classification = components['schemas']['ClassificationOut']
export type Evidence = components['schemas']['EvidenceOut']
export type ScrapedPage = components['schemas']['ScrapedPageOut']
export type Review = components['schemas']['ReviewOut']
export type ExportResponse = components['schemas']['ExportResponse']
export type ClassificationLabel = components['schemas']['ClassificationLabel']
export type ReviewStatus = components['schemas']['ReviewStatus']
export type DiscoveryPreviewResponse = components['schemas']['DiscoveryPreviewResponse']

export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export interface ExportHistoryItem {
  id: number
  kind: string
  path: string
  count: number
  created_at: string
}
