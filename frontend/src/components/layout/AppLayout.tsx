import { Outlet, NavLink } from "react-router-dom";
import { 
  LayoutDashboard, 
  FileText, 
  AlertOctagon, 
  Settings,
  Briefcase
} from "lucide-react";
import { Toaster } from "@/components/ui/toaster";

export function AppLayout() {
  return (
    <div className="flex h-screen w-full bg-background overflow-hidden font-sans">
      {/* Sidebar */}
      <aside className="w-64 border-r bg-card/50 flex flex-col justify-between hidden md:flex">
        <div className="py-6 px-4">
          <div className="flex items-center gap-2 mb-10 px-2">
            <div className="bg-primary text-primary-foreground p-1.5 rounded-md">
              <Briefcase className="h-5 w-5" />
            </div>
            <h1 className="font-semibold text-lg tracking-tight">Finance Agent</h1>
          </div>
          
          <nav className="space-y-1">
            <NavLink 
              to="/" 
              className={({isActive}) => 
                `flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                  isActive 
                    ? "bg-primary/10 text-primary" 
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`
              }
            >
              <LayoutDashboard className="h-4 w-4" />
              Overview
            </NavLink>
            <NavLink 
              to="/logs" 
              className={({isActive}) => 
                `flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                  isActive 
                    ? "bg-primary/10 text-primary" 
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`
              }
            >
              <FileText className="h-4 w-4" />
              Audit Logs
            </NavLink>
            <NavLink 
              to="/escalations" 
              className={({isActive}) => 
                `flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                  isActive 
                    ? "bg-primary/10 text-primary" 
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`
              }
            >
              <AlertOctagon className="h-4 w-4" />
              Escalations
            </NavLink>
          </nav>
        </div>
        
        <div className="p-4 border-t">
          <button className="flex items-center gap-3 px-3 py-2.5 w-full rounded-md text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground transition-colors">
            <Settings className="h-4 w-4" />
            Settings
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto">
        <div className="container mx-auto py-8 px-6 max-w-6xl">
          <Outlet />
        </div>
      </main>
      <Toaster />
    </div>
  );
}
