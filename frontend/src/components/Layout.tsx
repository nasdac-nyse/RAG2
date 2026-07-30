import { Moon, Sun } from 'lucide-react'
import { Button } from '@/components/ui/button'

interface LayoutProps {
  children: React.ReactNode
  darkMode: boolean
  onToggleDarkMode: () => void
}

export function Layout({ children, darkMode, onToggleDarkMode }: LayoutProps) {
  return (
    <div className="min-h-screen bg-background">
      <header className="border-b">
        <div className="container mx-auto flex h-16 items-center justify-between px-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground font-bold text-sm">
              FI
            </div>
            <div>
              <h1 className="text-lg font-semibold">Feature Intelligence Agent</h1>
              <p className="text-xs text-muted-foreground">
                Evidence-Based Product Intelligence
              </p>
            </div>
          </div>
          <Button variant="ghost" size="icon" onClick={onToggleDarkMode}>
            {darkMode ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
          </Button>
        </div>
      </header>
      <main className="container mx-auto px-4 py-6">{children}</main>
    </div>
  )
}
