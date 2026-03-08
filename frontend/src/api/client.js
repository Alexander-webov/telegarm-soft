import axios from 'axios'

const api = axios.create({ baseURL: '/api', timeout: 30000 })

api.interceptors.response.use(
  r => r.data,
  e => { throw e?.response?.data || e }
)

// ── Accounts ──────────────────────────────────────────────
export const accountsApi = {
  list:          () => api.get('/accounts/'),
  create:        (d) => api.post('/accounts/', d),
  uploadSession: (id, file) => {
    const fd = new FormData(); fd.append('file', file)
    return api.post(`/accounts/${id}/upload-session`, fd)
  },
  connect:       (id) => api.post(`/accounts/${id}/connect`),
  delete:        (id) => api.delete(`/accounts/${id}`),
}

// ── Channels ──────────────────────────────────────────────
export const channelsApi = {
  list:           () => api.get('/channels/'),
  create:         (d) => api.post('/channels/', d),
  parse:          (id, accountId, limit=100) =>
    api.post(`/channels/${id}/parse?account_id=${accountId}&limit=${limit}`),
  parseMembers:   (id, accountId, limit=5000) =>
    api.post(`/channels/${id}/parse-members?account_id=${accountId}&limit=${limit}`),
  delete:         (id) => api.delete(`/channels/${id}`),
  keywords:       () => api.get('/channels/keywords'),
  addKeyword:     (kw, global=true) => api.post(`/channels/keywords?keyword=${kw}&is_global=${global}`),
  // Discovery
  search:         (query, accountId, limit=20) =>
    api.get(`/channels/discover/search?query=${encodeURIComponent(query)}&account_id=${accountId}&limit=${limit}`),
  byCategory:     (cat, accountId) =>
    api.get(`/channels/discover/by-category?category=${cat}&account_id=${accountId}`),
  similar:        (username, accountId) =>
    api.get(`/channels/discover/similar?username=${username}&account_id=${accountId}`),
  enrich:         (username, accountId) =>
    api.get(`/channels/discover/enrich?username=${username}&account_id=${accountId}`),
  bulkAdd:        (usernames, accountId) =>
    api.post(`/channels/discover/bulk-add?account_id=${accountId}`, usernames),
}

// ── Campaigns ─────────────────────────────────────────────
export const campaignsApi = {
  list:    () => api.get('/campaigns/'),
  create:  (d) => api.post('/campaigns/', d),
  start:   (id) => api.post(`/campaigns/${id}/start`),
  pause:   (id) => api.post(`/campaigns/${id}/pause`),
  delete:  (id) => api.delete(`/campaigns/${id}`),
  summary: () => api.get('/campaigns/stats/summary'),
}

// ── Offers & CPA ──────────────────────────────────────────
export const offersApi = {
  list:       (params) => api.get('/offers/', { params }),
  create:     (d) => api.post('/offers/', d),
  createLink: (id, campaignId, channel) =>
    api.post(`/offers/${id}/create-link?${new URLSearchParams({
      ...(campaignId && {campaign_id: campaignId}),
      ...(channel && {channel})
    })}`),
  delete:     (id) => api.delete(`/offers/${id}`),
}

export const cpaApi = {
  networks:   () => api.get('/cpa/networks'),
  sync:       () => api.post('/cpa/sync'),
  stats:      (params) => api.get('/cpa/stats', { params }),
  allOffers:  () => api.get('/cpa/offers/all'),
}

// ── Tracker ───────────────────────────────────────────────
export const trackerApi = {
  links:      () => api.get('/tracker/links'),
  createLink: (d) => api.post('/tracker/links', d),
  stats:      () => api.get('/tracker/stats'),
}

// ── Analytics ─────────────────────────────────────────────
export const analyticsApi = {
  dashboard:  () => api.get('/analytics/dashboard'),
  campaign:   (id) => api.get(`/analytics/campaigns/${id}`),
}

// ── Proxies ───────────────────────────────────────────────
export const proxiesApi = {
  list:     () => api.get('/proxies/'),
  create:   (d) => api.post('/proxies/', d),
  checkAll: () => api.post('/proxies/check-all'),
  delete:   (id) => api.delete(`/proxies/${id}`),
}

// ── Funnels ───────────────────────────────────────────────
export const funnelsApi = {
  list:   () => api.get('/funnels/'),
  create: (d) => api.post('/funnels/', d),
  delete: (id) => api.delete(`/funnels/${id}`),
}
