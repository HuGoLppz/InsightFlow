/**
 * Cliente de la API de InsightFlow: una función por endpoint que usa el frontend.
 *
 * Es una capa fina sobre `fetch`, sin bibliotecas: arma la ruta y el cuerpo,
 * y convierte cualquier respuesta de error en un `ApiError` con un mensaje para
 * el usuario. Recibe `fetch` como parámetro para que los tests lo sustituyan.
 */

import { language, t, type Language } from '../i18n'
import type {
  Batch, BatchPage, Overlaps, Company, ImportOverview, Inspection, Preview, CompanyCreate, CompanyUpdate, Coverage, CurrentUser, Evolution, IndicatorSummary, IssueLevel, IssuePage,
  Profile, ProfileDefinition, ProfileState, ProfileSummary, ProfileTemplate, RfmSummary, SegmentedCustomerPage, Segments, CustomerDistribution,
  AbcGroup, ProductGroups, StoppingOrder, StoppingProducts, ProductsTogether, Comparison, CustomerOrder, Order, SearchResults, Direction, DocumentOrder, LapsingOrder, LapsingCustomers, DecliningCustomers, DecliningOrder, DroppedOrder, DroppedProducts, CustomerDetail, CustomerDocumentPage, CustomerSegment, CustomerRhythm,
  Countries, CountryEvolution, Dimension, Origins, OriginValues, NewReturning, NewReturningEvolution, ProductEvolution, ProductOrder, Retention,
  Returns, SecondPurchase, WhyChanged, ReturnsEvolution, ReturnOrder, ProductReturnsPage, CategoryReturnsList,
  ProductPage, ProductSummary, SalesTimes, Taxes, Contacts, CustomerSpend, ProductComparison, Categories, CategoryComparison, Regions,
  LoginAnswer, RecoveryCodes, TwoFactorSetup,
  CodeKind, DismissalIn, Merge, MergeGroup, MergeIn, MergePage, MergeSuggestions,
  ActivityPage, AlertList, AlertSubscription, CustomerErased, Reorder, ShopConnection, ShopConnectionIn, ShopConnections, CompanyOverview, ChartNote, ChartNoteIn, SavedView, SavedViewIn, ApiKey, CreatedApiKey, AssistantKey, CreatedAssistantKey, Reconciliation, ReconciliationQuery, RegionEvolution, Member, Role, Invitation, CreatedInvitation, InvitationInfo, PendingDeletion,
  MonthProgress, YearTargets, TargetScope, Models, ModelDetail, Promotions, ReportFrequency, ReportSubscription, UnsubscribeInfo, Forecast, Benchmark,
  Movers, Pace, Attention,
  ProductStock, Stock, StockInspection, StockPreview, StockSnapshot, CustomReport, ReportCatalog, ReportDownloads,
} from './types'

export class ApiError extends Error {
  /** 0 si no hubo respuesta (la API no está arrancada o no se llega a ella). */
  readonly status: number
  /** El cuerpo JSON del error, con datos como `previous_batch_id` (D4). */
  readonly body: Record<string, unknown> | null

  constructor(status: number, message: string, body: Record<string, unknown> | null = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

type Period = { from: string, to: string }
/** Lo que abarca un análisis: un periodo y, si se filtra, un lugar (D67), con las `key` de la API. */
/** A qué se limita un análisis: país y región (D67), y tienda, vendedor, marca… (D80, D105 y D106). */
export type PlaceQuery = { country?: string, region?: string } & { [dimension in Dimension]?: string }
export type Scope = Period & PlaceQuery

const inPeriod = (period: Period) => ({ date_from: period.from, date_to: period.to })
const inPlace = ({ country, region, store, channel, seller, supplier, brand, payment_method }: PlaceQuery) =>
  ({ country, region, store, channel, seller, supplier, brand, payment_method })
const inScope = (scope: Scope) => ({ ...inPeriod(scope), ...inPlace(scope) })

/** Con qué otro periodo se compara cada fila (D120). Sin nada, no se compara. */
export type CompareQuery = { compare?: Comparison, compare_from?: string, compare_to?: string }

/** Lo que pide un informe a medida (D99). */
export type ReportQuery = { group: string[], figure: string[], sort?: string, direction?: Direction, rows?: number } & CompareQuery

/** Los filtros de «Existencias» (D102): tienda, categoría y cuántos días es «se acaba». */
/** Lo que se elige en «Qué pedir» (D143). */
export type ReorderQuery = { safety_days: number, cover_days: number, store?: string }

export type StockFilters = { store?: string, category?: string, coverage_days?: number }
/** Qué columna del archivo de existencias es cada cosa y cómo se leen sus números. */
export type StockOptions = {
  columns: Record<string, string>
  encoding?: string | null
  csv_delimiter?: string | null
  skip_rows?: number
  sheet_name?: string | null
  decimal_separator?: ',' | '.'
  currency?: string
}

/** Las tablas que se exportan y sus parámetros propios (D72). */
/** De quién es un objetivo, si no es de la empresa. */
export type TargetOwner = { scope: TargetScope, key: string }

export type ExportTable = 'products' | 'categories' | 'models' | 'countries' | 'regions' | 'origins' | 'segments/customers' | 'taxes'
export type ExportFormat = 'csv' | 'xlsx'
export type ContactFormat = 'mailchimp' | 'klaviyo'
/** De qué clientes se quieren los correos (D107): un segmento, o los que se están perdiendo. */
export type ContactList =
  | { kind: 'segment', scope: Scope, currency: string, segment?: number }
  | { kind: 'lapsing', place: PlaceQuery, currency: string }
export type ExportQuery = { order?: Exclude<ProductOrder, 'name'> | 'net_sales' | 'orders' | 'last_purchase' | 'customer', segment?: number, dimension?: Dimension, granularity?: 'month' | 'quarter' } & CompareQuery

type Options = {
  baseUrl: string
  fetch?: typeof fetch
}

type Body = { json: unknown } | { form: FormData }

export function createApi({ baseUrl, fetch: fetchFn = (...args) => fetch(...args) }: Options) {
  async function send(method: string, path: string, body?: Body,
                      query?: Record<string, string | number | string[] | undefined>): Promise<Response> {
    const url = new URL(baseUrl.replace(/\/$/, '') + path, window.location.origin)
    for (const [key, value] of Object.entries(query ?? {})) {
      // Una lista repite el parámetro, uno por valor.
      if (Array.isArray(value)) for (const item of value) url.searchParams.append(key, item)
      else if (value !== undefined) url.searchParams.set(key, String(value))
    }
    // Los mensajes y las definiciones de la API, en el idioma que se está viendo (D119).
    const headers: Record<string, string> = { 'Accept-Language': language() }
    const init: RequestInit = { method, headers }
    if (body && 'json' in body) {
      init.body = JSON.stringify(body.json)
      headers['Content-Type'] = 'application/json'
    } else if (body) {
      init.body = body.form    // fetch pone la cabecera multipart con su separador.
    }

    let response: Response
    try {
      response = await fetchFn(url.toString(), init)
    } catch {
      throw new ApiError(0, t('No hemos podido conectar. Comprueba tu conexión a internet y vuelve a intentarlo: tus datos siguen guardados.'))
    }
    if (!response.ok) throw await toApiError(response)
    return response
  }

  async function request<T>(...args: Parameters<typeof send>): Promise<T> {
    const response = await send(...args)
    // Sin cuerpo: cerrar sesión, cambiar la contraseña, pedir un enlace…
    const text = await response.text()
    return (text ? JSON.parse(text) : undefined) as T
  }

  const company = (companyId: string) => `/companies/${encodeURIComponent(companyId)}`
  const batch = (companyId: string, batchId: string) =>
    `${company(companyId)}/imports/${encodeURIComponent(batchId)}`

  return {
    // D33: la sesión va en una cookie HttpOnly que el navegador envía solo (mismo origen).
    me: () => request<CurrentUser>('GET', '/auth/me'),
    login: (email: string, password: string) =>
      request<LoginAnswer>('POST', '/auth/login', { json: { email, password } }),
    // Verificación en dos pasos (D95): el código al entrar, activarla y desactivarla.
    loginCode: (challenge: string, code: string) =>
      request<CurrentUser>('POST', '/auth/login/code', { json: { challenge, code } }),
    setupTwoFactor: (password: string) =>
      request<TwoFactorSetup>('POST', '/auth/two-factor/setup', { json: { password } }),
    enableTwoFactor: (code: string) => request<RecoveryCodes>('POST', '/auth/two-factor/enable', { json: { code } }),
    disableTwoFactor: (password: string) =>
      request<void>('POST', '/auth/two-factor/disable', { json: { password } }),
    logout: () => request<void>('POST', '/auth/logout'),
    setLanguage: (language: Language) => request<void>('PUT', '/auth/language', { json: { language } }),
    changePassword: (currentPassword: string, newPassword: string) =>
      request<void>('POST', '/auth/password',
                    { json: { current_password: currentPassword, new_password: newPassword } }),

    // Restablecerla con un enlace por correo (D60). El token va en el cuerpo, nunca en la ruta.
    forgotPassword: (email: string) => request<void>('POST', '/auth/password/forgot', { json: { email } }),
    resetPassword: (token: string, password: string) =>
      request<void>('POST', '/auth/password/reset', { json: { token, password } }),
    // Registro abierto (D94): si lo está, pedir una cuenta y confirmarla con el enlace del correo.
    signupStatus: () => request<{ open: boolean }>('GET', '/auth/signup'),
    signUp: (displayName: string, email: string, password: string) =>
      request<void>('POST', '/auth/signup', { json: { display_name: displayName, email, password } }),
    confirmSignup: (token: string, password: string) =>
      request<CurrentUser>('POST', '/auth/signup/confirm', { json: { token, password } }),
    deleteAccount: (password: string) => request<void>('POST', '/auth/account/delete', { json: { password } }),

    // Borrar una empresa y recuperarla durante el margen (D61): solo el propietario.
    deleteCompany: (companyId: string, password: string, name: string) =>
      request<PendingDeletion>('POST', `${company(companyId)}/deletion`, { json: { password, name } }),
    listCompanyDeletions: () => request<PendingDeletion[]>('GET', '/company-deletions'),
    cancelCompanyDeletion: (companyId: string) =>
      request<void>('DELETE', `/company-deletions/${encodeURIComponent(companyId)}`),

    listCompanies: () => request<Company[]>('GET', '/companies'),
    getCompany: (companyId: string) => request<Company>('GET', company(companyId)),
    createCompany: (data: CompanyCreate) => request<Company>('POST', '/companies', { json: data }),
    createExampleCompany: () => request<Company>('POST', '/companies/example'),
    deleteExampleCompany: (companyId: string) => request<void>('DELETE', `${company(companyId)}/example`),
    // Nombre y zona horaria (propietario y administrador); analysts_can_import, solo el propietario (D49).
    updateCompany: (companyId: string, data: CompanyUpdate) =>
      request<Company>('PATCH', company(companyId), { json: data }),

    // Comparación con otras tiendas (D115): solo el propietario la cambia.
    getBenchmark: (companyId: string) => request<Benchmark>('GET', `${company(companyId)}/benchmark`),
    setBenchmarkSector: (companyId: string, sector: string | null) =>
      request<Benchmark>('PUT', `${company(companyId)}/benchmark`, { json: { sector } }),

    // Miembros (D45 y D46): solo el propietario los ve y gestiona; salir, cualquiera.
    listMembers: (companyId: string) => request<Member[]>('GET', `${company(companyId)}/members`),
    changeMemberRole: (companyId: string, userId: string, role: Role) =>
      request<Member>('PATCH', `${company(companyId)}/members/${encodeURIComponent(userId)}`,
                      { json: { role } }),
    removeMember: (companyId: string, userId: string) =>
      request<void>('DELETE', `${company(companyId)}/members/${encodeURIComponent(userId)}`),
    leaveCompany: (companyId: string) => request<void>('DELETE', `${company(companyId)}/membership`),

    // Invitaciones (D44). El enlace va siempre en el cuerpo, nunca en la ruta.
    createInvitation: (companyId: string, email: string, role: Role) =>
      request<CreatedInvitation>('POST', `${company(companyId)}/invitations`, { json: { email, role } }),
    listInvitations: (companyId: string) => request<Invitation[]>('GET', `${company(companyId)}/invitations`),
    revokeInvitation: (companyId: string, invitationId: string) =>
      request<void>('DELETE', `${company(companyId)}/invitations/${encodeURIComponent(invitationId)}`),
    invitationInfo: (token: string) =>
      request<InvitationInfo>('POST', '/invitations/info', { json: { token } }),
    registerFromInvitation: (token: string, displayName: string, password: string) =>
      request<CurrentUser>('POST', '/invitations/register',
                           { json: { token, display_name: displayName, password } }),
    acceptInvitation: (token: string, password: string) =>
      request<LoginAnswer>('POST', '/invitations/accept', { json: { token, password } }),

    listProfileTemplates: () => request<ProfileTemplate[]>('GET', '/profile-templates'),
    // Con los archivados (D63), para la pantalla «Ajustes».
    reconcile: (companyId: string, query: ReconciliationQuery) =>
      request<Reconciliation>('GET', `${company(companyId)}/reconciliation`, undefined,
                              Object.fromEntries(Object.entries(query).map(([k, v]) => [k, String(v)]))),
    listApiKeys: (companyId: string) => request<ApiKey[]>('GET', `${company(companyId)}/api-keys`),
    createApiKey: (companyId: string, key: { name: string, kind: ApiKey['kind'], profile_id: string | null }) =>
      request<CreatedApiKey>('POST', `${company(companyId)}/api-keys`, { json: key }),
    revokeApiKey: (companyId: string, keyId: string) =>
      request<void>('DELETE', `${company(companyId)}/api-keys/${encodeURIComponent(keyId)}`),
    // Tiendas de internet (D141).
    listConnections: (companyId: string) => request<ShopConnections>('GET', `${company(companyId)}/connections`),
    connectShop: (companyId: string, data: ShopConnectionIn) =>
      request<ShopConnection>('POST', `${company(companyId)}/connections`, { json: data }),
    fetchConnection: (companyId: string, connectionId: string, everything: boolean) =>
      request<ShopConnection>('POST', `${company(companyId)}/connections/${encodeURIComponent(connectionId)}/fetch`,
                              undefined, everything ? { everything: 'true' } : undefined),
    disconnectShop: (companyId: string, connectionId: string) =>
      request<void>('DELETE', `${company(companyId)}/connections/${encodeURIComponent(connectionId)}`),
    /** Los nombres de unos clientes, por su código (D142). En el cuerpo: son datos personales. */
    getCustomerNames: (companyId: string, customers: string[]) =>
      request<{ names: Record<string, string> }>('POST', `${company(companyId)}/customer-names`, { json: { customers } }),
    eraseCustomer: (companyId: string, customer: string) =>
      request<CustomerErased>('POST', `${company(companyId)}/customer-erasure`, { json: { customer } }),
    listAssistantKeys: (companyId: string) =>
      request<AssistantKey[]>('GET', `${company(companyId)}/assistant-keys`),
    createAssistantKey: (companyId: string, key: { name: string, include_customers: boolean }) =>
      request<CreatedAssistantKey>('POST', `${company(companyId)}/assistant-keys`, { json: key }),
    revokeAssistantKey: (companyId: string, keyId: string) =>
      request<void>('DELETE', `${company(companyId)}/assistant-keys/${encodeURIComponent(keyId)}`),
    /** La dirección a la que pregunta un asistente de IA con su clave (D109). */
    assistantUrl: () => new URL(`${baseUrl.replace(/\/$/, '')}/mcp`, window.location.origin).toString(),
    /** La dirección a la que sube un programa con su clave (D93). */
    uploadUrl: (companyId: string, kind: ApiKey['kind'] = 'sales') =>
      new URL(`${baseUrl.replace(/\/$/, '')}${company(companyId)}/${kind === 'stock' ? 'stock/upload' : 'imports'}`, window.location.origin).toString(),
    dataDownloadUrl: (companyId: string) =>
      new URL(`${baseUrl.replace(/\/$/, '')}${company(companyId)}/data-download`, window.location.origin).toString(),
    listProfiles: (companyId: string) =>
      request<ProfileSummary[]>('GET', `${company(companyId)}/profiles`, undefined, { include_archived: 'true' }),
    deleteProfile: (companyId: string, profileId: string) =>
      request<void>('DELETE', `${company(companyId)}/profiles/${encodeURIComponent(profileId)}`),
    archiveProfile: (companyId: string, profileId: string) =>
      request<ProfileState>('POST', `${company(companyId)}/profiles/${encodeURIComponent(profileId)}/archive`),
    restoreProfile: (companyId: string, profileId: string) =>
      request<ProfileState>('POST', `${company(companyId)}/profiles/${encodeURIComponent(profileId)}/restore`),
    /** Si las cargas limpias de un perfil se confirman solas (D138). */
    setAutoConfirm: (companyId: string, profileId: string, enabled: boolean) =>
      request<ProfileState>('PUT', `${company(companyId)}/profiles/${encodeURIComponent(profileId)}/auto-confirm`, { json: { enabled } }),
    createProfile: (companyId: string, definition: ProfileDefinition) =>
      request<Profile>('POST', `${company(companyId)}/profiles`, { json: definition }),
    getProfile: (companyId: string, profileId: string) =>
      request<Profile>('GET', `${company(companyId)}/profiles/${encodeURIComponent(profileId)}`),
    // Sustituye la definición entera (D40). Las cargas hechas conservan su copia.
    updateProfile: (companyId: string, profileId: string, definition: ProfileDefinition) =>
      request<Profile>('PUT', `${company(companyId)}/profiles/${encodeURIComponent(profileId)}`,
                       { json: definition }),

    // Lee el archivo sin guardarlo (T36). Las opciones que no se envían, se detectan.
    inspectImport: (companyId: string, file: File, choices: InspectChoices = {}) => {
      const form = new FormData()
      form.append('file', file)
      for (const [name, value] of Object.entries(choices)) {
        if (value !== undefined && value !== null) form.append(name, String(value))
      }
      return request<Inspection>('POST', `${company(companyId)}/imports/inspect`, { form })
    },
    // Qué trae un archivo leído con un perfil de la empresa (D133); no guarda nada.
    overviewImport: (companyId: string, file: File, profileId: string) => {
      const form = new FormData()
      form.append('file', file)
      form.append('profile_id', profileId)
      return request<ImportOverview>('POST', `${company(companyId)}/imports/overview`, { form })
    },
    // Prueba un perfil aún sin guardar con las primeras filas del archivo; no guarda nada.
    previewImport: (companyId: string, file: File, definition: unknown) => {
      const form = new FormData()
      form.append('file', file)
      form.append('profile', JSON.stringify(definition))
      return request<Preview>('POST', `${company(companyId)}/imports/preview`, { form })
    },
    uploadImport: (companyId: string, upload: {
      file: File, profileId: string, allowDuplicateFile?: boolean,
    }) => {
      const form = new FormData()
      form.append('file', upload.file)
      form.append('profile_id', upload.profileId)
      if (upload.allowDuplicateFile) form.append('allow_duplicate_file', 'true')
      return request<Batch>('POST', `${company(companyId)}/imports`, { form })
    },
    listBatches: (companyId: string, page: { cursor?: string, limit?: number } = {}) =>
      request<BatchPage>('GET', `${company(companyId)}/imports`, undefined, page),
    getBatch: (companyId: string, batchId: string) =>
      request<Batch>('GET', batch(companyId, batchId)),
    listIssues: (companyId: string, batchId: string,
                 page: { level?: IssueLevel, cursor?: string, limit?: number } = {}) =>
      request<IssuePage>('GET', `${batch(companyId, batchId)}/issues`, undefined, page),
    // Líneas que ya están en otra carga confirmada (D69).
    getOverlaps: (companyId: string, batchId: string) =>
      request<Overlaps>('GET', `${batch(companyId, batchId)}/overlaps`),
    /** Con `onlyNew`, sin las líneas que ya están en otra carga (D137). */
    confirmBatch: (companyId: string, batchId: string, onlyNew = false) =>
      request<Batch>('POST', `${batch(companyId, batchId)}/confirm`, undefined, onlyNew ? { only_new: 'true' } : undefined),
    discardBatch: (companyId: string, batchId: string) =>
      request<Batch>('POST', `${batch(companyId, batchId)}/discard`),
    revertBatch: (companyId: string, batchId: string) =>
      request<Batch>('POST', `${batch(companyId, batchId)}/revert`),

    // Objetivos de ventas (D89). Sin `month`, el del último día con ventas.
    // Los de la empresa o, con `of`, los de una tienda o un vendedor (D122).
    getTargets: (companyId: string, year?: number, of?: TargetOwner) =>
      request<YearTargets>('GET', `${company(companyId)}/targets`, undefined, { year, ...of }),
    saveTargets: (companyId: string, year: number, currency: string, amounts: (string | null)[], of?: TargetOwner) =>
      request<YearTargets>('PUT', `${company(companyId)}/targets`, { json: { year, currency, amounts, ...of } }),
    getTargetProgress: (companyId: string, month?: string) =>
      request<MonthProgress>('GET', `${company(companyId)}/targets/progress`, undefined, { month }),

    // El informe por correo (D90). El token de la baja va en el cuerpo, nunca en la ruta.
    getReportSubscription: (companyId: string) =>
      request<ReportSubscription>('GET', `${company(companyId)}/report-subscription`),
    saveReportSubscription: (companyId: string, frequency: ReportFrequency | null) =>
      request<ReportSubscription>('PUT', `${company(companyId)}/report-subscription`, { json: { frequency } }),
    getUnsubscribeInfo: (token: string) =>
      request<UnsubscribeInfo>('POST', '/report-unsubscribe/info', { json: { token } }),
    unsubscribeReport: (token: string) => request<void>('POST', '/report-unsubscribe', { json: { token } }),

    // Registro de actividad (D116).
    listActivity: (companyId: string, kind?: string, cursor?: string) =>
      request<ActivityPage>('GET', `${company(companyId)}/activity`, undefined, { kind, cursor }),

    // Resumen de varias empresas (D110).
    getCompaniesOverview: () => request<CompanyOverview[]>('GET', '/companies/overview'),

    // Avisos (D111).
    listAlerts: (companyId: string) => request<AlertList>('GET', `${company(companyId)}/alerts`),
    markAlertsRead: (companyId: string, ids: string[]) =>
      request<void>('POST', `${company(companyId)}/alerts/read`, { json: { ids } }),
    getAlertSubscription: (companyId: string) =>
      request<AlertSubscription>('GET', `${company(companyId)}/alert-subscription`),
    saveAlertSubscription: (companyId: string, subscribed: boolean) =>
      request<AlertSubscription>('PUT', `${company(companyId)}/alert-subscription`, { json: { subscribed } }),
    // Clientes y productos repetidos (D118).
    listMerges: (companyId: string, kind: CodeKind, cursor?: string) =>
      request<MergePage>('GET', `${company(companyId)}/merges`, undefined, { kind, cursor }),
    mergeCodes: (companyId: string, data: MergeIn) =>
      request<Merge>('POST', `${company(companyId)}/merges`, { json: data }),
    undoMerge: (companyId: string, mergeId: string) =>
      request<void>('DELETE', `${company(companyId)}/merges/${encodeURIComponent(mergeId)}`),
    getMergeGroup: (companyId: string, kind: CodeKind, code: string) =>
      request<MergeGroup>('GET', `${company(companyId)}/merges/group`, undefined, { kind, code }),
    getMergeSuggestions: (companyId: string, kind: CodeKind) =>
      request<MergeSuggestions>('GET', `${company(companyId)}/merges/suggestions`, undefined, { kind }),
    dismissMatch: (companyId: string, data: DismissalIn) =>
      request<void>('POST', `${company(companyId)}/merges/dismissals`, { json: data }),

    // Notas de los gráficos (D104).
    listNotes: (companyId: string, from: string, to: string) =>
      request<ChartNote[]>('GET', `${company(companyId)}/notes`, undefined, { date_from: from, date_to: to }),
    createNote: (companyId: string, data: ChartNoteIn) =>
      request<ChartNote>('POST', `${company(companyId)}/notes`, { json: data }),
    updateNote: (companyId: string, noteId: string, data: ChartNoteIn) =>
      request<ChartNote>('PUT', `${company(companyId)}/notes/${encodeURIComponent(noteId)}`, { json: data }),
    deleteNote: (companyId: string, noteId: string) =>
      request<void>('DELETE', `${company(companyId)}/notes/${encodeURIComponent(noteId)}`),

    // Vistas guardadas (D103).
    listSavedViews: (companyId: string) => request<SavedView[]>('GET', `${company(companyId)}/saved-views`),
    createSavedView: (companyId: string, data: SavedViewIn) =>
      request<SavedView>('POST', `${company(companyId)}/saved-views`, { json: data }),
    updateSavedView: (companyId: string, viewId: string, data: { name?: string, shared?: boolean, params?: Record<string, string> }) =>
      request<SavedView>('PATCH', `${company(companyId)}/saved-views/${encodeURIComponent(viewId)}`, { json: data }),
    deleteSavedView: (companyId: string, viewId: string) =>
      request<void>('DELETE', `${company(companyId)}/saved-views/${encodeURIComponent(viewId)}`),

    getCoverage: (companyId: string) =>
      request<Coverage>('GET', `${company(companyId)}/indicators/coverage`),
    // Sin `compare`, la API compara con el periodo anterior; con 'year', con el mismo del año anterior (D74),
    // y con 'custom', con las fechas de `other` (D86).
    getIndicators: (companyId: string, scope: Scope, compare?: Comparison, other?: { from: string, to: string }) =>
      request<IndicatorSummary>('GET', `${company(companyId)}/indicators`, undefined,
                                { ...inScope(scope), compare, compare_from: other?.from, compare_to: other?.to }),
    getWhyChanged: (companyId: string, scope: Scope, compare?: Comparison, other?: { from: string, to: string }) =>
      request<WhyChanged>('GET', `${company(companyId)}/indicators/why`, undefined,
                          { ...inScope(scope), compare, compare_from: other?.from, compare_to: other?.to }),
    // Lo que solo usa «Hoy» (D125 a D127 y D131).
    getMovers: (companyId: string, scope: Scope, compare: CompareQuery) =>
      request<Movers>('GET', `${company(companyId)}/today/movers`, undefined, { ...inScope(scope), ...compare }),
    getPace: (companyId: string, scope: Scope, compare: CompareQuery) =>
      request<Pace>('GET', `${company(companyId)}/today/pace`, undefined, { ...inScope(scope), ...compare }),
    getAttention: (companyId: string, place: PlaceQuery) =>
      request<Attention>('GET', `${company(companyId)}/today/attention`, undefined, inPlace(place)),
    getForecast: (companyId: string, place: PlaceQuery) =>
      request<Forecast>('GET', `${company(companyId)}/indicators/forecast`, undefined, inPlace(place)),
    getEvolution: (companyId: string, scope: Scope, granularity: string) =>
      request<Evolution>('GET', `${company(companyId)}/indicators/evolution`, undefined,
                         { ...inScope(scope), granularity }),

    // El buscador y un pedido (D87). El número va como parámetro: puede llevar «/».
    search: (companyId: string, q: string) =>
      request<SearchResults>('GET', `${company(companyId)}/search`, undefined, { q }),
    getOrder: (companyId: string, number: string) =>
      request<Order>('GET', `${company(companyId)}/orders`, undefined, { number }),
    getRfm: (companyId: string, scope: Scope) =>
      request<RfmSummary>('GET', `${company(companyId)}/rfm`, undefined,
                          inScope(scope)),
    // Distribución de valor y actividad de los clientes del RFM (D50 y D51).
    getCustomerDistribution: (companyId: string, scope: Scope, currency: string) =>
      request<CustomerDistribution>('GET', `${company(companyId)}/rfm/distribution`, undefined,
                                    { ...inScope(scope), currency }),
    getSegments: (companyId: string, scope: Scope, currency: string) =>
      request<Segments>('GET', `${company(companyId)}/segments`, undefined,
                        { ...inScope(scope), currency }),
    listSegmentCustomers: (companyId: string, scope: Scope, currency: string,
                           page: { segment?: number, order?: CustomerOrder, direction?: Direction, cursor?: string, limit?: number } & CompareQuery = {}) =>
      request<SegmentedCustomerPage>('GET', `${company(companyId)}/segments/customers`, undefined,
                                     { ...inScope(scope), currency, ...page }),
    // La ficha de un cliente (D73). El identificador va como parámetro: puede llevar «/».
    getCustomer: (companyId: string, scope: Scope, currency: string, customer: string, granularity: string) =>
      request<CustomerDetail>('GET', `${company(companyId)}/customers/detail`, undefined,
                              { ...inScope(scope), currency, customer, granularity }),
    getCustomerSegment: (companyId: string, scope: Scope, currency: string, customer: string) =>
      request<CustomerSegment>('GET', `${company(companyId)}/customers/segment`, undefined,
                               { ...inScope(scope), currency, customer }),
    getCustomerRhythm: (companyId: string, place: PlaceQuery, currency: string, customer: string) =>
      request<CustomerRhythm>('GET', `${company(companyId)}/customers/rhythm`, undefined,
                              { ...inPlace(place), currency, customer }),
    listCustomerProducts: (companyId: string, scope: Scope, currency: string, customer: string,
                           page: { order?: ProductOrder, direction?: Direction, cursor?: string, limit?: number } = {}) =>
      request<ProductPage>('GET', `${company(companyId)}/customers/products`, undefined,
                           { ...inScope(scope), currency, customer, ...page }),
    listCustomerDocuments: (companyId: string, scope: Scope, currency: string, customer: string,
                            page: { order?: DocumentOrder, direction?: Direction, cursor?: string, limit?: number } = {}) =>
      request<CustomerDocumentPage>('GET', `${company(companyId)}/customers/documents`, undefined,
                                    { ...inScope(scope), currency, customer, ...page }),
    // Los que se están perdiendo (D76): miran toda la historia, no un periodo.
    listLapsingCustomers: (companyId: string, place: PlaceQuery, currency: string,
                           page: { order?: LapsingOrder, direction?: Direction, cursor?: string, limit?: number } = {}) =>
      request<LapsingCustomers>('GET', `${company(companyId)}/customers/lapsing`, undefined,
                                { ...inPlace(place), currency, ...page }),
    // Los que compran menos que hace un año y los productos que cada uno ha dejado de pedir (D121).
    listDecliningCustomers: (companyId: string, place: PlaceQuery, currency: string,
                             page: { order?: DecliningOrder, direction?: Direction, cursor?: string, limit?: number } = {}) =>
      request<DecliningCustomers>('GET', `${company(companyId)}/customers/declining`, undefined,
                                  { ...inPlace(place), currency, ...page }),
    listDroppedProducts: (companyId: string, place: PlaceQuery, currency: string,
                          page: { customer?: string, order?: DroppedOrder, direction?: Direction, cursor?: string, limit?: number } = {}) =>
      request<DroppedProducts>('GET', `${company(companyId)}/customers/dropped-products`, undefined,
                               { ...inPlace(place), currency, ...page }),
    // Clientes nuevos y recurrentes (D37).
    getNewReturning: (companyId: string, scope: Scope) =>
      request<NewReturning>('GET', `${company(companyId)}/new-customers`, undefined,
                            inScope(scope)),
    getNewReturningEvolution: (companyId: string, scope: Scope, currency: string,
                               granularity: string) =>
      request<NewReturningEvolution>('GET', `${company(companyId)}/new-customers/evolution`, undefined,
                                     { ...inScope(scope), currency, granularity }),
    // Qué parte vuelve a comprar (D77). Mira toda la historia: no lleva periodo.
    getRetention: (companyId: string, place: PlaceQuery, currency: string) =>
      request<Retention>('GET', `${company(companyId)}/cohorts`, undefined,
                         { ...inPlace(place), currency }),

    // Análisis geográfico y de productos (D34, D35 y D36). `country` es la `key` de un país.
    listCountries: (companyId: string, period: Period, compare: CompareQuery = {}) =>
      request<Countries>('GET', `${company(companyId)}/countries`, undefined,
                         { ...inPeriod(period), ...compare }),
    getCountryEvolution: (companyId: string, period: Period, currency: string,
                          country: string, granularity: string) =>
      request<CountryEvolution>('GET', `${company(companyId)}/countries/evolution`, undefined,
                                { ...inPeriod(period), currency, country, granularity }),
    // Ventas por tienda, canal, vendedor (D80), proveedor, marca (D105) y pago (D106).
    listOrigins: (companyId: string, period: Period, dimension: Dimension, compare: CompareQuery = {}) =>
      request<Origins>('GET', `${company(companyId)}/origins`, undefined,
                       { ...inPeriod(period), dimension, ...compare }),
    getOriginValues: (companyId: string) =>
      request<OriginValues>('GET', `${company(companyId)}/origins/values`),
    // Base, impuesto y total por periodo, país y tipo (D101).
    getTaxes: (companyId: string, scope: Scope, granularity: 'month' | 'quarter') =>
      request<Taxes>('GET', `${company(companyId)}/taxes`, undefined, { ...inScope(scope), granularity }),
    // Devoluciones, anulaciones y descuentos (D78).
    getSalesTimes: (companyId: string, scope: Scope) =>
      request<SalesTimes>('GET', `${company(companyId)}/sales-times`, undefined, inScope(scope)),
    getCustomerSpend: (companyId: string, place: PlaceQuery, currency: string) =>
      request<CustomerSpend>('GET', `${company(companyId)}/cohorts/spend`, undefined,
                             { ...inPlace(place), currency }),
    getSecondPurchase: (companyId: string, scope: Scope, currency: string) =>
      request<SecondPurchase>('GET', `${company(companyId)}/cohorts/second-purchase`, undefined,
                              { ...inScope(scope), currency }),
    getReturns: (companyId: string, scope: Scope) =>
      request<Returns>('GET', `${company(companyId)}/returns`, undefined, inScope(scope)),
    getReturnsEvolution: (companyId: string, scope: Scope, currency: string, granularity: string) =>
      request<ReturnsEvolution>('GET', `${company(companyId)}/returns/evolution`, undefined,
                                { ...inScope(scope), currency, granularity }),
    listReturnedProducts: (companyId: string, scope: Scope, currency: string,
                           page: { order?: ReturnOrder, direction?: Direction, cursor?: string, limit?: number } = {}) =>
      request<ProductReturnsPage>('GET', `${company(companyId)}/returns/products`, undefined,
                                  { ...inScope(scope), currency, ...page }),
    listReturnedCategories: (companyId: string, scope: Scope, currency: string) =>
      request<CategoryReturnsList>('GET', `${company(companyId)}/returns/categories`, undefined,
                                   { ...inScope(scope), currency }),
    getProductSummary: (companyId: string, scope: Scope, compare: CompareQuery = {}) =>
      request<ProductSummary>('GET', `${company(companyId)}/products/summary`, undefined,
                              { ...inScope(scope), ...compare }),
    listProducts: (companyId: string, scope: Scope, currency: string,
                   page: { order?: ProductOrder, direction?: Direction, cursor?: string, limit?: number,
                           group?: AbcGroup } & CompareQuery = {}) =>
      request<ProductPage>('GET', `${company(companyId)}/products`, undefined,
                           { ...inScope(scope), currency, ...page }),
    // Los grupos A, B y C (D82).
    getProductGroups: (companyId: string, scope: Scope, currency: string) =>
      request<ProductGroups>('GET', `${company(companyId)}/products/groups`, undefined,
                             { ...inScope(scope), currency }),
    // Los que se están parando (D83): miran toda la historia, no un periodo.
    listStoppingProducts: (companyId: string, place: PlaceQuery, currency: string,
                           page: { order?: StoppingOrder, direction?: Direction, cursor?: string, limit?: number } = {}) =>
      request<StoppingProducts>('GET', `${company(companyId)}/products/stopping`, undefined,
                                { ...inPlace(place), currency, ...page }),
    // Con qué se compra uno (D84).
    getProductsTogether: (companyId: string, scope: Scope, currency: string, productRef: string) =>
      request<ProductsTogether>('GET', `${company(companyId)}/products/together`, undefined,
                                { ...inScope(scope), currency, product: productRef }),
    getModelsTogether: (companyId: string, scope: Scope, currency: string, model: string) =>
      request<ProductsTogether>('GET', `${company(companyId)}/models/together`, undefined,
                                { ...inScope(scope), currency, model }),
    getProductEvolution: (companyId: string, scope: Scope, currency: string,
                          productRef: string, granularity: string, compare: CompareQuery = {}) =>
      request<ProductEvolution>('GET', `${company(companyId)}/products/evolution`, undefined,
                                { ...inScope(scope), currency,
                                  product_ref: productRef, granularity, ...compare }),
    // Hasta 5 a la vez (D54). De una categoría, su `key` en la lista (D55).
    compareProducts: (companyId: string, scope: Scope, currency: string,
                      productRefs: string[], granularity: string) =>
      request<ProductComparison>('GET', `${company(companyId)}/products/comparison`, undefined,
                                 { ...inScope(scope), currency,
                                   product_ref: productRefs, granularity }),
    listCategories: (companyId: string, scope: Scope, compare: CompareQuery = {}) =>
      request<Categories>('GET', `${company(companyId)}/categories`, undefined,
                          { ...inScope(scope), ...compare }),
    compareCategories: (companyId: string, scope: Scope, currency: string,
                        categories: string[], granularity: string) =>
      request<CategoryComparison>('GET', `${company(companyId)}/categories/comparison`, undefined,
                                  { ...inScope(scope), currency,
                                    category: categories, granularity }),
    listModels: (companyId: string, scope: Scope, compare: CompareQuery = {}) =>
      request<Models>('GET', `${company(companyId)}/models`, undefined, { ...inScope(scope), ...compare }),
    getModel: (companyId: string, scope: Scope, currency: string, model: string, granularity: string,
               compare: CompareQuery = {}) =>
      request<ModelDetail>('GET', `${company(companyId)}/models/detail`, undefined,
                           { ...inScope(scope), currency, model, granularity, ...compare }),
    listPromotions: (companyId: string, scope: Scope) =>
      request<Promotions>('GET', `${company(companyId)}/returns/promotions`, undefined, inScope(scope)),
    // Una región son dos claves: la de su país y la suya (D56).
    listRegions: (companyId: string, period: Period, compare: CompareQuery = {}) =>
      request<Regions>('GET', `${company(companyId)}/regions`, undefined,
                       { ...inPeriod(period), ...compare }),
    getRegionEvolution: (companyId: string, period: Period, currency: string,
                         region: { country: string, region: string }, granularity: string) =>
      request<RegionEvolution>('GET', `${company(companyId)}/regions/evolution`, undefined,
                               { ...inPeriod(period), currency, ...region,
                                 granularity }),

    // Existencias (D102): la foto actual junto a las ventas, y los archivos que las suben.
    getStock: (companyId: string, filters: StockFilters) =>
      request<Stock>('GET', `${company(companyId)}/stock`, undefined, filters),
    getProductStock: (companyId: string, productRef: string) =>
      request<ProductStock>('GET', `${company(companyId)}/stock/product`, undefined, { product_ref: productRef }),
    listStockSnapshots: (companyId: string) =>
      request<StockSnapshot[]>('GET', `${company(companyId)}/stock/snapshots`),
    inspectStock: (companyId: string, file: File) => {
      const form = new FormData()
      form.append('file', file)
      return request<StockInspection>('POST', `${company(companyId)}/stock/inspect`, { form })
    },
    previewStock: (companyId: string, file: File, options: StockOptions) => {
      const form = new FormData()
      form.append('file', file)
      form.append('options', JSON.stringify(options))
      return request<StockPreview>('POST', `${company(companyId)}/stock/preview`, { form })
    },
    saveStock: (companyId: string, file: File, options: StockOptions, snapshotDate: string) => {
      const form = new FormData()
      form.append('file', file)
      form.append('options', JSON.stringify(options))
      form.append('snapshot_date', snapshotDate)
      return request<StockSnapshot>('POST', `${company(companyId)}/stock/snapshots`, { form })
    },
    deleteStockSnapshot: (companyId: string, snapshotId: string) =>
      request<void>('DELETE', `${company(companyId)}/stock/snapshots/${encodeURIComponent(snapshotId)}`),
    exportStock: async (companyId: string, filters: StockFilters, format: ExportFormat) => {
      const response = await send('GET', `${company(companyId)}/stock/export`, undefined, { ...filters, format })
      const filename = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1]
      return { blob: await response.blob(), filename: filename ?? `existencias.${format}` }
    },

    // Qué pedir (D143).
    getReorder: (companyId: string, query: ReorderQuery) =>
      request<Reorder>('GET', `${company(companyId)}/stock/orders`, undefined, query),
    saveLeadTime: (companyId: string, supplier: string, days: number | null) =>
      request<void>('PUT', `${company(companyId)}/stock/orders/lead-time`, { json: { supplier, days } }),
    exportReorder: async (companyId: string, query: ReorderQuery & { supplier?: string }) => {
      const response = await send('GET', `${company(companyId)}/stock/orders/export`, undefined, { ...query })
      const filename = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1]
      return { blob: await response.blob(), filename: filename ?? 'pedido.xlsx' }
    },

    // Informes a medida (D99): la lista cerrada, el informe y su archivo.
    getReportCatalog: (companyId: string) =>
      request<ReportCatalog>('GET', `${company(companyId)}/reports/catalog`),
    runReport: (companyId: string, scope: Scope, query: ReportQuery, offset = 0, pageSize?: number) =>
      request<CustomReport>('GET', `${company(companyId)}/reports/run`, undefined,
                            { ...inScope(scope), ...query, offset, page_size: pageSize }),
    exportReport: async (companyId: string, scope: Scope, query: ReportQuery, format: ExportFormat, name: string) => {
      const response = await send('GET', `${company(companyId)}/reports/export`, undefined,
                                  { ...inScope(scope), ...query, format, name })
      return asFile(response, `informe.${format}`)
    },

    // Descargas programadas (D113): sin frecuencia, se deja de recibir.
    getReportDownloads: (companyId: string) =>
      request<ReportDownloads>('GET', `${company(companyId)}/report-downloads`),
    saveReportDownload: (companyId: string, viewId: string, frequency: ReportFrequency | null) => {
      const path = `${company(companyId)}/report-downloads/${encodeURIComponent(viewId)}`
      return frequency ? request<ReportDownloads>('PUT', path, { json: { frequency } })
        : request<ReportDownloads>('DELETE', path)
    },

    // Una tabla entera en un archivo (D72), con el nombre que le da la API.
    exportTable: async (companyId: string, table: ExportTable, scope: Scope, currency: string,
                        format: ExportFormat, query: ExportQuery = {}) => {
      const response = await send('GET', `${company(companyId)}/${table}/export`, undefined,
                                  { ...inScope(scope), currency, format, ...query })
      return asFile(response, `datos.${format}`)
    },

    // Los correos de una lista de clientes (D107): cuántos hay, y el archivo para Mailchimp o Klaviyo.
    countContacts: (companyId: string, list: ContactList) =>
      request<Contacts>('GET', `${company(companyId)}/${contactPath(list)}`, undefined, contactQuery(list)),
    downloadContacts: async (companyId: string, list: ContactList, format: ContactFormat) => {
      const response = await send('GET', `${company(companyId)}/${contactPath(list)}/export`, undefined,
                                  { ...contactQuery(list), format })
      return asFile(response, 'correos.csv')
    },
  }
}

async function asFile(response: Response, unnamed: string): Promise<{ blob: Blob, filename: string }> {
  const filename = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1]
  return { blob: await response.blob(), filename: filename ?? unnamed }
}

const contactPath = (list: ContactList) =>
  list.kind === 'segment' ? 'segments/contacts' : 'customers/lapsing/contacts'

const contactQuery = (list: ContactList) => list.kind === 'segment'
  ? { ...inScope(list.scope), currency: list.currency, segment: list.segment }
  : { ...inPlace(list.place), currency: list.currency }

export type Api = ReturnType<typeof createApi>

/** Cómo leer el archivo al inspeccionarlo; lo que se deja vacío, lo detecta la API. */
export type InspectChoices = {
  sheet_name?: string | null
  encoding?: string | null
  csv_delimiter?: string | null
  skip_rows?: number | null
}

async function toApiError(response: Response): Promise<ApiError> {
  let body: Record<string, unknown> | null = null
  try {
    body = await response.json()
  } catch {
    // Sin JSON: por ejemplo, el proxy de Vite cuando la API está apagada.
  }
  const detail = body?.detail
  if (typeof detail === 'string') return new ApiError(response.status, detail, body)
  if (Array.isArray(detail)) {
    // Errores de validación de FastAPI: la API ya los da en su idioma y como frases
    // terminadas en punto (app/api/validation.py, PROGRESS entrada 47).
    const messages = detail.map((d: { msg?: string }) => d.msg ?? '')
    return new ApiError(response.status, messages.join(' '), body)
  }
  if (response.status >= 500) {
    return new ApiError(response.status, t('InsightFlow no responde ahora mismo. Espera un momento y vuelve a intentarlo: tus datos siguen guardados. (Error {status})', { status: response.status }), body)
  }
  return new ApiError(response.status, t('No se ha podido hacer: ha habido un error {status}. Vuelve a intentarlo.', { status: response.status }), body)
}
