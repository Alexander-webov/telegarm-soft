import { create } from 'zustand'
import { analyticsApi, accountsApi, channelsApi, campaignsApi } from '../api/client'

export const useStore = create((set, get) => ({
  // Dashboard stats
  stats: null,
  statsLoading: false,
  fetchStats: async () => {
    set({ statsLoading: true })
    try {
      const stats = await analyticsApi.dashboard()
      set({ stats, statsLoading: false })
    } catch { set({ statsLoading: false }) }
  },

  // Accounts
  accounts: [],
  fetchAccounts: async () => {
    const accounts = await accountsApi.list()
    set({ accounts })
  },

  // Channels
  channels: [],
  fetchChannels: async () => {
    const channels = await channelsApi.list()
    set({ channels })
  },

  // Campaigns
  campaigns: [],
  fetchCampaigns: async () => {
    const campaigns = await campaignsApi.list()
    set({ campaigns })
  },

  // Live feed (mock + real polling)
  liveFeed: [],
  addFeedItem: (item) => set(s => ({
    liveFeed: [item, ...s.liveFeed].slice(0, 20)
  })),
}))
