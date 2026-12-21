/**
 * Tipos de la API con nombres cortos.
 *
 * Salen de schema.d.ts, que se genera desde el esquema OpenAPI del backend
 * (`npm run api:types`): si la API cambia, el compilador señala lo que se rompe.
 */

import type { components } from './schema'

type Schemas = components['schemas']

export type Company = Schemas['CompanyOut']
export type CurrentUser = Schemas['UserOut']
export type CompanyCreate = Schemas['CompanyCreate']
export type CompanyUpdate = Schemas['CompanyUpdate']
export type Role = Schemas['Role']
export type Member = Schemas['MemberOut']
export type Invitation = Schemas['InvitationOut']
export type CreatedInvitation = Schemas['InvitationCreatedOut']
export type InvitationInfo = Schemas['InvitationInfoOut']
export type ProfileSummary = Schemas['ProfileSummaryOut']
export type Profile = Schemas['ProfileOut']
export type ProfileTemplate = Schemas['ProfileTemplateOut']
export type ProfileDefinition = Schemas['ImportProfile-Input']
export type Batch = Schemas['BatchOut']
// Lo que el asistente sabe del archivo antes de importarlo (T36) y si encaja cada perfil.
export type Inspection = Schemas['InspectionOut']
export type ProfileFit = Schemas['ProfileFitOut']
// Cómo quedarían las primeras filas con un perfil aún sin guardar.
export type Preview = Schemas['PreviewOut']
export type PreviewLine = Schemas['PreviewLineOut']
export type BatchStatus = Schemas['BatchStatus']
export type BatchPage = Schemas['BatchPage']
export type Issue = Schemas['IssueOut']
export type IssueLevel = Schemas['Level']
export type IssuePage = Schemas['IssuePage']
export type Coverage = Schemas['CoverageOut']
export type IndicatorSummary = Schemas['SummaryOut']
export type CurrencyIndicators = Schemas['CurrencyIndicatorsOut']
export type Indicator = Schemas['IndicatorOut']
export type Evolution = Schemas['EvolutionOut']
export type EvolutionSeries = Schemas['EvolutionSeriesOut']
export type RfmSummary = Schemas['RfmSummaryOut']
export type CurrencyRfm = Schemas['CurrencyRfmOut']
export type ScoreGroup = Schemas['ScoreGroupOut']
export type CustomerDistribution = Schemas['CustomerDistributionOut']
export type DistributionBand = Schemas['BandOut']
export type CustomerOrder = Schemas['CustomerOrder']
export type Segments = Schemas['SegmentsOut']
export type SegmentGroup = Schemas['GroupOut']
export type SegmentOverall = Schemas['OverallOut']
export type Spread = Schemas['SpreadOut']
export type SegmentedCustomer = Schemas['SegmentedCustomerOut']
export type SegmentedCustomerPage = Schemas['SegmentedCustomerPage']
export type Countries = Schemas['CountriesOut']
export type CurrencyCountries = Schemas['CurrencyCountriesOut']
export type CountrySales = Schemas['CountrySalesOut']
export type CountryEvolution = Schemas['CountryEvolutionOut']
export type ProductSummary = Schemas['ProductSummaryOut']
export type CurrencyProducts = Schemas['CurrencyProductsOut']
export type ProductSales = Schemas['ProductSalesOut']
export type ProductPage = Schemas['ProductPage']
export type ProductEvolution = Schemas['ProductEvolutionOut']
export type ProductOrder = Schemas['ProductOrder']
export type ProductComparison = Schemas['ProductComparisonOut']
export type Categories = Schemas['CategoriesOut']
export type CurrencyCategories = Schemas['CurrencyCategoriesOut']
export type CategorySales = Schemas['CategorySalesOut']
export type CategoryComparison = Schemas['CategoryComparisonOut']
export type Regions = Schemas['RegionsOut']
export type CurrencyRegions = Schemas['CurrencyRegionsOut']
export type RegionSales = Schemas['RegionSalesOut']
export type RegionEvolution = Schemas['RegionEvolutionOut']
export type NewReturning = Schemas['NewReturningOut']
export type CurrencyNewReturning = Schemas['CurrencyNewReturningOut']
export type CustomerGroup = Schemas['CustomerGroupOut']
export type NewReturningEvolution = Schemas['NewReturningEvolutionOut']

/**
 * El resumen de una carga (`Batch.summary`).
 *
 * La API lo publica como un objeto sin forma fija, así que este tipo se escribe
 * a mano a partir de `ImportSummary` (backend/app/services/imports/pipeline.py).
 * Los importes llegan como texto para no perder precisión.
 */
export type ImportSummary = {
  file_name: string
  file_sha256: string
  rows_read: number
  rows_imported: number
  rows_with_errors: number
  rows_with_warnings: number
  rows_discarded: number
  rows_empty: number
  rows_duplicate_line_id: number
  line_type_counts: Record<string, number>
  /** Moneda → tipo de línea → importe: nunca se suman monedas distintas (D24). */
  amount_by_currency: Record<string, Record<string, string>>
  lines_without_customer: number
  lines_with_forced_sign: number
  product_refs_uppercased: number
  cancellations_without_prior_sale: number
  possible_duplicates: number
  currencies: string[]
  first_transaction: string | null
  last_transaction: string | null
}
