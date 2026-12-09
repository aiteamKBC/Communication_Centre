import { StrictMode } from 'react'
import './i18n'
import { createRoot } from 'react-dom/client'
import './index.css'
import './primary-button.css'
import './dark-theme.css'
import './scrollbars.css'
import './text-ellipsis.css'
import './page-background.css'
import { initialiseTheme } from './components/feature/ThemeToggle'
import App from './App.tsx'
import { installApiSession } from './utils/apiSession'

initialiseTheme()
installApiSession()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

