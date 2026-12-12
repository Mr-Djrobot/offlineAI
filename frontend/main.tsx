import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

type Dashboard = {
  name: string
  role: 'editor' | 'viewer'
  projects: { id: number, name: string, created: number }[]
}

function Portal() {
  const [user, setUser] = useState<Dashboard | null>(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')

  async function update(action?: string, form?: HTMLFormElement) {
    setBusy(true)
    setError('')
    try {
      if (action) {
        const res = await fetch('/api/v1/' + action, {
          method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Aegis': 'portal' },
          body: form && JSON.stringify(Object.fromEntries(new FormData(form)))
        })
        if (res.status === 401) setUser(null)
        if (!res.ok) throw Error((await res.json()).detail)
        form?.reset()
        setSearch('')
        if (action === 'logout') return setUser(null)
      }
      const res = await fetch('/api/v1/dashboard')
      if (res.status === 401) return setUser(null)
      if (!res.ok) throw Error('Unable to load projects.')
      setUser(await res.json())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Please try again.')
    } finally { setBusy(false) }
  }

  useEffect(() => { void update() }, [])
  const submit = (action: string) => (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    void update(action, event.currentTarget)
  }
  const alert = error && <p role="alert">{error}</p>
  const rows = user?.projects.filter(p => p.name.toLowerCase().includes(search.toLowerCase()))
  return <>
    <header><strong><i>◇</i> AegisQA</strong><span>● Local workspace</span>
      {user && <button disabled={busy} onClick={() => update('logout')}>Sign out</button>}
    </header>
    {!user ? <main className="login">
      <section><small>QUALITY ENGINEERING</small><h1>Sign in</h1>
        <form onSubmit={submit('login')}>
          <label>Username<input autoComplete="username" name="name" required /></label>
          <label>Password<input autoComplete="current-password" type="password" name="password" required /></label>
          {alert}<button disabled={busy}>Sign in →</button>
        </form>
      </section>
    </main> : <main>
      <small>DASHBOARD / {user.name} · {user.role}</small>
      <h1>My projects <b>{user.projects.length}</b></h1>
      {user.role === 'editor' && <form className="create" onSubmit={submit('projects')}>
        <input name="name" aria-label="Project name" placeholder="New project name" maxLength={100} required />
        <button disabled={busy}>+ Create project</button>
      </form>}
      {alert}
      <section>
        <input type="search" placeholder="Search projects" aria-label="Search projects" value={search}
          onChange={e => setSearch(e.target.value)} />
        {rows?.length ? rows.map(p => <article key={p.id}><strong>{p.name}</strong>
          <time>Created {new Date(p.created * 1000).toLocaleDateString()}</time></article>)
          : <p>{search ? 'No matching projects.' : 'No projects yet.'}</p>}
      </section>
    </main>}
  </>
}

createRoot(document.getElementById('root')!).render(<Portal />)
