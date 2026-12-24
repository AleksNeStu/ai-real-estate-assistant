/**
 * API barrel export.
 *
 * Re-exports all domain-specific modules so that existing imports
 * like `import { ... } from '@/lib/api'` continue to work unchanged.
 */

// Deployment capabilities: what this deployment can actually do
export { getCapabilities } from './capabilities';
export type { DeploymentCapabilities } from './capabilities';

// Base client utilities and error types
export {
  ApiError,
  getApiUrl,
  buildAuthHeaders,
  buildHeaders,
  buildMultipartHeaders,
  safeFetch,
  handleResponse,
} from './client';
export type { ApiErrorCategory } from './client';
export { userErrorMessage, readableDetail, isPlainSentence } from './error-message';
export type { ErrorTranslator } from './error-message';

// Settings: notifications, model catalog, model preferences, per-task model preferences
export {
  getNotificationSettings,
  updateNotificationSettings,
  sendTestLetter,
  unsubscribeByToken,
  getModelsCatalog,
  testModelRuntime,
  getLiveModels,
  getModelPreferences,
  updateModelPreferences,
  getTaskModelPreferences,
  getTaskModelPreference,
  createTaskModelPreference,
  updateTaskModelPreference,
  deleteTaskModelPreference,
  getSystemModelDefaults,
  getModelCostEstimate,
} from './settings';

// Tools: calculators, analysis, commute, listing generation
export {
  calculateMortgage,
  calculateTCO,
  compareTCO,
  getTCOLocationDefaults,
  getTCOAvailableLocations,
  calculateInvestment,
  neighborhoodQualityApi,
  getNeighborhoodBadge,
  comparePropertiesApi,
  priceAnalysisApi,
  locationAnalysisApi,
  valuationApi,
  calculateAdvancedInvestment,
  analyzePortfolio,
  calculateRentVsBuy,
  generateListing,
  calculateCommuteTime,
  rankPropertiesByCommute,
  // v5.1: AI price forecast and neighborhood one-liner
  priceForecastApi,
  neighborhoodSummaryApi,
} from './tools';

// Chat: message and streaming
export { chatMessage, streamChatMessage } from './chat';

// Search: property search, export, feedback
export {
  searchProperties,
  exportPropertiesBySearch,
  exportPropertiesByIds,
  submitFeedback,
  getCatalogueStats,
  getCitySaleListings,
} from './search';

// Properties: one property, its price history and its comparables
export { getProperty, getPropertyPriceHistory, getRelatedProperties } from './properties';
export type { RelatedPropertiesResponse, PropertyPriceHistoryResponse } from './properties';

// Admin: data ingestion, Excel, portals
export {
  ingestData,
  getExcelSheets,
  ingestFileUpload,
  getExcelSheetsUpload,
  listPortals,
  fetchFromPortal,
} from './admin';

// Favorites, Collections, Saved Searches, Filter Presets
export {
  getSavedSearches,
  createSavedSearch,
  getSavedSearch,
  updateSavedSearch,
  deleteSavedSearch,
  toggleSavedSearchAlert,
  markSavedSearchUsed,
  getFavorites,
  addFavorite,
  removeFavorite,
  removeFavoriteByProperty,
  checkFavorite,
  getFavoriteIds,
  updateFavorite,
  moveFavoriteToCollection,
  getCollections,
  createCollection,
  getDefaultCollection,
  getCollection,
  updateCollection,
  deleteCollection,
  getFilterPresets,
  getFilterPreset,
  getDefaultFilterPreset,
  createFilterPreset,
  updateFilterPreset,
  deleteFilterPreset,
  markFilterPresetUsed,
  setFilterPresetDefault,
} from './favorites';

// Market: price history, trends, indicators, area comparison, anomalies
export type { MarketListingType } from './market';
export {
  getPriceHistory,
  getMarketTrends,
  getMarketIndicators,
  compareAreas,
  getAreaInsights,
  getAnomalies,
  getAnomaly,
  dismissAnomaly,
  getAnomalyStats,
  subscribeToAnomalies,
} from './market';

// Lead Scoring
export {
  getLeads,
  getHighValueLeads,
  getLead,
  getLeadScoreBreakdown,
  updateLead,
  updateLeadStatus,
  assignAgentToLead,
  bulkAssignLeads,
  bulkUpdateLeadStatus,
  recalculateScores,
  getScoringStatistics,
  exportLeads,
  deleteLead,
} from './leads';

// Agent/Broker and Agent Performance Analytics
export {
  getAgentMetrics,
  getTeamComparison,
  getPerformanceTrends,
  getCoachingInsights,
  getGoalProgress,
  getTopPerformers,
  getAgentsNeedingSupport,
  createDeal,
  getMyDeals,
  getDeal,
  updateDeal,
  getAgents,
  getAgent,
  getAgentListings,
  contactAgent,
  scheduleViewing,
  getOwnAgentProfile,
  createAgentProfile,
  updateOwnAgentProfile,
  getOwnInquiries,
  updateInquiry,
  getOwnAppointments,
  updateAppointment,
} from './agents';

// Document Management, E-Signature, Document Templates
export {
  uploadDocument,
  getDocuments,
  getExpiringDocuments,
  getDocumentDownloadUrl,
  updateDocument,
  deleteDocument,
  createSignatureRequest,
  getSignatureRequests,
  getSignatureRequest,
  cancelSignatureRequest,
  sendSignatureReminder,
  getSignedDocumentDownloadUrl,
  getDocumentTemplates,
  getDocumentTemplate,
  createDocumentTemplate,
  updateDocumentTemplate,
  deleteDocumentTemplate,
} from './documents';

// Data Sources, Bulk Jobs, MCP Connectors
export {
  listDataSources,
  createDataSource,
  getDataSource,
  updateDataSource,
  deleteDataSource,
  syncDataSource,
  testDataSource,
  getDataSourceSyncHistory,
  listMCPConnectors,
  getMCPConnector,
  healthCheckMCPConnector,
  healthCheckAllMCPConnectors,
  createBulkImportJob,
  createBulkExportJob,
  listBulkJobs,
  getBulkJob,
  cancelBulkJob,
  deleteBulkJob,
} from './data-sources';

// User Profile, Activity Analytics, RAG, Prompt Templates, CRM
export {
  uploadRagDocuments,
  resetRagKnowledge,
  ragQa,
  crmSyncContactApi,
  listPromptTemplates,
  applyPromptTemplate,
  getUserActivitySummary,
  getUserActivityTrends,
  exportUserActivityCSV,
  getProfile,
  updateProfile,
  uploadAvatar,
  deleteAvatar,
  downloadMyData,
  deleteAccount,
  getOpenSessions,
  endSession,
  endOtherSessions,
} from './user';
export type { OpenSessions } from './generated/openapi';

// Buyer Memory: what the platform remembers about the signed-in buyer, and the erasure of it
export { getBuyerMemory, deleteBuyerMemory } from './buyer-memory';
export type {
  BuyerMemoryFact,
  BuyerMemoryListResponse,
  BuyerMemoryDeleteResponse,
} from './buyer-memory';

// CMA (Comparative Market Analysis)
export {
  findComparables,
  generateCMAReport,
  getCMAReport,
  shareCMAReport,
  stopSharingCMAReport,
  downloadCMAPdf,
  listCMAReports,
  deleteCMAReport,
} from './cma';

// The agency: its people, its links, and the listings of colleagues
export {
  changeAgencyRole,
  closeAgency,
  getAgency,
  handListingsOver,
  inviteToAgency,
  joinAgency,
  listColleagueProperties,
  openAgency,
  removeAgencyMember,
  seeInvitation,
  takeInvitationBack,
} from './agency';

// The clients of an agent, and what waits for them today
export {
  addClientNote,
  answerClient,
  createClient,
  deleteClient,
  deleteClientNote,
  getClient,
  getClientMatches,
  getToday,
  listClients,
  planNextStep,
  setClientWants,
  updateClient,
} from './clients';

// Valuations from registered deeds, and the letterhead they go out under
export {
  createValuation,
  deleteValuation,
  getBrand,
  getRegisterCoverage,
  getValuation,
  leaveDeedOut,
  listValuations,
  removeBrandLogo,
  setBrandLogo,
  shareValuation,
  sharedValuationPaper,
  stopSharingValuation,
  takeDeedBackIn,
  updateBrand,
  valuationPaper,
} from './deed-valuations';

// The workspace of an agent: own properties, and the shortlists they send
export {
  addPhoto,
  arrangePhotos,
  becomeAgent,
  createOwnProperty,
  createShortlist,
  deleteOwnProperty,
  deletePhoto,
  exportAddress,
  getShortlist,
  importOwnProperties,
  listOwnProperties,
  listShortlists,
  photoAddress,
  previewSheet,
  reactToSharedProperty,
  shareShortlist,
  sharedPhotoAddress,
  stopSharingShortlist,
  updateOwnProperty,
} from './workspace';
