/** Page chrome shared by every route. */
import { Outlet } from 'react-router-dom'
import Footer from './Footer'
import Masthead from './Masthead'
import UtilityBar from './UtilityBar'

export default function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <UtilityBar />
      <Masthead />
      <main id="main" tabIndex={-1} className="flex-1 outline-none">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
