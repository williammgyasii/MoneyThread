import { useEffect, useState } from 'react'
import './App.css'

type DatabaseStatus = 'checking…' | 'up' | 'down' | 'unreachable'

function App() {
  const [database, setDatabase] = useState<DatabaseStatus>('checking…')

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/health', { signal: controller.signal })
      .then((response) => response.json())
      .then((body: { database: 'up' | 'down' }) => setDatabase(body.database))
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          console.error('Health check failed', error)
          setDatabase('unreachable')
        }
      })
    return () => controller.abort()
  }, [])

  return (
    <main className="app">
      <h1>MoneyThread</h1>
      <p className={`status status-${database === 'up' ? 'up' : 'other'}`}>Database: {database}</p>
    </main>
  )
}

export default App
