import { useEffect, useRef, useCallback, useState } from 'react'

/**
 * useWebSocket — подключается к /api/ws и раздаёт события компонентам.
 *
 * Использование:
 *   const { connected, lastEvent } = useWebSocket({
 *     onEvent: (event, data) => { ... }
 *   })
 */
export function useWebSocket({ onEvent } = {}) {
  const ws = useRef(null)
  const [connected, setConnected] = useState(false)
  const [lastEvent, setLastEvent] = useState(null)
  const pingRef = useRef(null)
  const retryRef = useRef(null)

  const connect = useCallback(() => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const url = `${proto}//${window.location.host}/api/ws`

    try {
      ws.current = new WebSocket(url)

      ws.current.onopen = () => {
        setConnected(true)
        // Keepalive ping каждые 25 сек
        pingRef.current = setInterval(() => {
          if (ws.current?.readyState === WebSocket.OPEN) {
            ws.current.send('ping')
          }
        }, 25000)
      }

      ws.current.onmessage = (e) => {
        try {
          const msg = JSON.parse(e.data)
          if (msg.event === 'pong') return
          setLastEvent(msg)
          onEvent?.(msg.event, msg.data, msg.ts)
        } catch { /* ignore */ }
      }

      ws.current.onclose = () => {
        setConnected(false)
        clearInterval(pingRef.current)
        // Авто-реконнект через 3 сек
        retryRef.current = setTimeout(connect, 3000)
      }

      ws.current.onerror = () => {
        ws.current?.close()
      }
    } catch { /* WebSocket not available in some envs */ }
  }, [onEvent])

  useEffect(() => {
    connect()
    return () => {
      clearInterval(pingRef.current)
      clearTimeout(retryRef.current)
      ws.current?.close()
    }
  }, [connect])

  return { connected, lastEvent }
}

/**
 * useRealtimeStore — централизованный стейт для WS событий.
 * Возвращает live-данные которые обновляются из WebSocket.
 */
export function useRealtimeStore() {
  const [alerts, setAlerts] = useState([])
  const [campaignProgress, setCampaignProgress] = useState({})  // {id: {sent, total, pct}}
  const [warmupUpdates, setWarmupUpdates] = useState([])
  const [recentConversions, setRecentConversions] = useState([])

  const handleEvent = useCallback((event, data) => {
    switch (event) {
      case 'system_alert':
        setAlerts(prev => [{...data, id: Date.now()}, ...prev].slice(0, 10))
        break

      case 'campaign_progress':
        setCampaignProgress(prev => ({
          ...prev,
          [data.campaign_id]: data,
        }))
        break

      case 'warmup_progress':
        setWarmupUpdates(prev => [{...data, ts: Date.now()}, ...prev].slice(0, 20))
        break

      case 'conversion':
        setRecentConversions(prev => [{...data, ts: Date.now()}, ...prev].slice(0, 50))
        break

      case 'account_status':
        // Можно добавить toast здесь
        break
    }
  }, [])

  const { connected } = useWebSocket({ onEvent: handleEvent })

  const dismissAlert = (id) => setAlerts(prev => prev.filter(a => a.id !== id))

  return { connected, alerts, campaignProgress, warmupUpdates, recentConversions, dismissAlert }
}
