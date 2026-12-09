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

// Keep keyboard focus indicators while avoiding focus outlines after a click.
document.addEventListener('pointerdown', () => {
  document.documentElement.classList.add('using-pointer')
}, true)
document.addEventListener('keydown', (event) => {
  if (event.key === 'Tab') document.documentElement.classList.remove('using-pointer')
}, true)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

