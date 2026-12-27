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
// Lo que responde el login: quién ha entrado o, con la verificación en dos pasos, el resguardo
// para dar el código (D95).
export type SecondStep = Schemas['SecondStepOut']
export type LoginAnswer = CurrentUser | SecondStep
export type TwoFactorSetup = Schemas['TwoFactorSetupOut']
export type RecoveryCodes = Schemas['RecoveryCodesOut']
export type CompanyCreate = Schemas['CompanyCreate']
export type CompanyUpdate = Schemas['CompanyUpdate']
export type PendingDeletion = Schemas['PendingDeletionOut']
export type Role = Schemas['Role']
export type Member = Schemas['MemberOut']
export type Invitation = Schemas['InvitationOut']
export type CreatedInvitation = Schemas['InvitationCreatedOut']
export type InvitationInfo = Schemas['InvitationInfoOut']
export type ApiKey = Schemas['ApiKeyOut']
// Registro de actividad (D116).
export type ActivityEntry = Schemas['ActivityOut']
export type CompanyOverview = Schemas['CompanyOverviewOut']
export type ActivityPage = Schemas['ActivityPage']
export type Alert = Schemas['AlertOut']
export type AlertList = Schemas['AlertList']
// Notas de los gráficos (D104).
export type ChartNote = Schemas['NoteOut']
export type ChartNoteIn = Schemas['NoteIn']
// Vistas guardadas (D103).
export type SavedView = Schemas['SavedViewOut']
export type SavedViewIn = Schemas['SavedViewIn']
export type ViewScreen = Schemas['ViewScreen']
export type CreatedApiKey = Schemas['ApiKeyCreated']
export type Reconciliation = Schemas['ReconciliationOut']
export type ReconciliationQuery = {
  date_from: string, date_to: string, currency: string, total: string,
  includes_tax: boolean, includes_shipping: boolean, after_returns: boolean,
  after_discounts: boolean, includes_other: boolean,
}
export type ProfileSummary = Schemas['ProfileListItemOut']
export type Profile = Schemas['ProfileOut']
// Lo que responde archivar o recuperar un perfil: sin la definición, que puede no ser válida ya.
export type ProfileState = Schemas['ProfileSummaryOut']
export type ProfileTemplate = Schemas['ProfileTemplateOut']
export type Overlaps = Schemas['OverlapsOut']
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
export type SearchResults = Schemas['SearchOut']
export type Order = Schemas['OrderOut']
export type OrderLoad = Schemas['OrderLoadOut']
export type Direction = Schemas['Direction']
export type DocumentOrder = Schemas['DocumentOrder']
export type LapsingOrder = Schemas['LapsingOrder']
export type Segments = Schemas['SegmentsOut']
export type SegmentGroup = Schemas['GroupOut']
export type SegmentOverall = Schemas['OverallOut']
export type Spread = Schemas['SpreadOut']
export type SegmentedCustomer = Schemas['SegmentedCustomerOut']
export type LapsingCustomers = Schemas['LapsingPageOut']
export type Comparison = Schemas['Comparison']
export type CustomerDetail = Schemas['CustomerDetailOut']
export type CustomerDocumentPage = Schemas['CustomerDocumentPage']
export type CustomerSegment = Schemas['CustomerSegmentOut']
export type SegmentedCustomerPage = Schemas['SegmentedCustomerPage']
export type Countries = Schemas['CountriesOut']
export type CurrencyCountries = Schemas['CurrencyCountriesOut']
export type CountrySales = Schemas['CountrySalesOut']
export type MarginFigures = Schemas['MarginOut']
export type Origins = Schemas['OriginsOut']
export type CurrencyOrigins = Schemas['CurrencyOriginsOut']
export type OriginSales = Schemas['OriginSalesOut']
export type OriginValues = Schemas['OriginValuesOut']
export type DimensionValues = Schemas['DimensionValuesOut']
export type Dimension = Schemas['Dimension']
export type Contacts = Schemas['ContactsOut']
export type Taxes = Schemas['TaxesOut']
export type CurrencyTaxes = Schemas['CurrencyTaxesOut']
export type PeriodTaxes = Schemas['PeriodTaxesOut']
export type CountryEvolution = Schemas['CountryEvolutionOut']
export type Stock = Schemas['StockOut']
export type StockItem = Schemas['StockItemOut']
export type StockSnapshot = Schemas['StockSnapshotOut']
export type StockInspection = Schemas['StockInspectionOut']
export type StockPreview = Schemas['StockPreviewOut']
export type ProductStock = Schemas['StockProductOut']
export type ProductSummary = Schemas['ProductSummaryOut']
export type CurrencyProducts = Schemas['CurrencyProductsOut']
export type ProductSales = Schemas['ProductSalesOut']
export type ProductPage = Schemas['ProductPage']
export type ProductGroups = Schemas['ProductGroupsOut']
export type ProductGroup = Schemas['GroupShareOut']
export type AbcGroup = Schemas['AbcGroup']
export type StoppingProducts = Schemas['StoppingPageOut']
export type StoppingOrder = Schemas['StoppingOrder']
export type ProductsTogether = Schemas['TogetherOut']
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
export type Retention = Schemas['RetentionOut']
// Objetivos de ventas (D89).
export type YearTargets = Schemas['YearTargetsOut']
export type MonthProgress = Schemas['MonthProgressOut']
export type TargetProgressItem = Schemas['TargetProgressOut']
// El informe por correo (D90).
export type ReportSubscription = Schemas['SubscriptionOut']
export type ReportFrequency = NonNullable<ReportSubscription['frequency']>
export type UnsubscribeInfo = Schemas['UnsubscribeInfoOut']
export type CustomerSpend = Schemas['CustomerSpendOut']
// De la primera a la segunda compra (D100).
export type SecondPurchase = Schemas['SecondPurchaseOut']
// Por qué han cambiado las ventas (D108).
export type WhyChanged = Schemas['WhyChangedOut']
export type CurrencyWhy = Schemas['CurrencyWhyOut']
export type WhyBreakdown = Schemas['WhyBreakdownOut']
export type WhyItem = Schemas['WhyItemOut']
export type SalesTimes = Schemas['SalesTimesOut']
export type CurrencyTimes = Schemas['CurrencyTimesOut']
export type TimesSlot = Schemas['TimesSlotOut']
export type Returns = Schemas['ReturnsOut']
export type CurrencyReturns = Schemas['CurrencyReturnsOut']
/** Lo común a una moneda, un periodo, un producto y una categoría. */
export type ReturnFigures = Omit<Schemas['ProductReturnsOut'], 'product_ref' | 'product_name'>
export type ReturnsPoint = Schemas['ReturnsPointOut']
export type ReturnsEvolution = Schemas['ReturnsEvolutionOut']
export type ReturnOrder = Schemas['ReturnOrder']
export type ProductReturnsPage = Schemas['ProductReturnsPage']
export type CategoryReturnsList = Schemas['CategoryReturnsList']

// El resumen de una carga (T38). Los importes llegan como texto para no perder precisión.
export type ImportSummary = Schemas['BatchSummaryOut']

// Informes a medida (D99).
export type ReportCatalog = Schemas['ReportCatalogOut']
export type ReportTemplate = Schemas['ReportTemplateOut']
export type CustomReport = Schemas['ReportOut']
export type CurrencyReport = Schemas['CurrencyReportOut']
// Descargas programadas (D113).
export type ReportDownloads = Schemas['DownloadsOut']
