export interface ApiHealth {
  status: 'ok' | 'error'
  database: 'ok' | 'unavailable'
}
