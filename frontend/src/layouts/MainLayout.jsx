
import { NavLink, Outlet } from 'react-router-dom'

const navigation = [
  { name: 'Dashboard', path: '/' },
  { name: 'Jobs', path: '/jobs' },
  { name: 'Screening', path: '/screening' },
]

export default function MainLayout() {
  return (
    <div className="min-h-screen bg-slate-50 md:flex">

      {/* Sidebar */}
      <aside className="w-full bg-slate-900 text-white md:min-h-screen md:w-64">
        <div className="border-b border-slate-700 px-6 py-6">
          <h1 className="text-xl font-bold">
            Resume<span className="text-blue-400">AI</span>
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Intelligent HR Screening
          </p>
        </div>

        <nav className="flex gap-2 overflow-x-auto p-4 md:flex-col">
          {navigation.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `rounded-lg px-4 py-3 text-sm font-medium transition ${
                  isActive
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`
              }
            >
              {item.name}
            </NavLink>
          ))}
        </nav>

        <div className="hidden border-t border-slate-700 p-5 md:block">
          <p className="text-xs leading-5 text-slate-400">
            AI recommendations support HR review. Final hiring decisions
            always remain with humans.
          </p>
        </div>
      </aside>

      {/* Main Content */}
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-5">
          <div>
            <h2 className="text-lg font-semibold text-slate-800">
              HR Management Portal
            </h2>
            <p className="text-sm text-slate-500">
              AI-powered Resume Screening System
            </p>
          </div>

          <div className="hidden rounded-full bg-blue-50 px-4 py-2 text-sm font-medium text-blue-700 sm:block">
            HR Workspace
          </div>
        </header>

        <main className="p-4 md:p-8">
          <Outlet />
        </main>

        <footer className="border-t border-slate-200 bg-white px-6 py-4">
          <p className="mx-auto max-w-7xl text-xs leading-5 text-slate-500">
            Score estimates alignment with job requirements. It is not a prediction
            of job performance. Final decisions are made by HR.
          </p>
        </footer>
      </div>

    </div>
  )
}

