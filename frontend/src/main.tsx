import { StrictMode, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { LoginPage, SignupPage } from './AuthPages.tsx'
import Landing from './Landing.tsx'
import WorkspaceGate from './WorkspaceGate.tsx'
import { WORKSPACE_PATH, installAuthFetch } from './auth'

// Attach the session token to the workspace's API requests (App.tsx stays unchanged).
installAuthFetch()

// Routes: `/` landing · `/login` · `/signup` · `/workspace` (requires sign-in).
const path = window.location.pathname.replace(/\/+$/, '') || '/'

let page: ReactNode
if (path === '/login') page = <LoginPage />
else if (path === '/signup') page = <SignupPage />
else if (path.startsWith(WORKSPACE_PATH)) page = <WorkspaceGate />
else page = <Landing />

createRoot(document.getElementById('root')!).render(<StrictMode>{page}</StrictMode>)
