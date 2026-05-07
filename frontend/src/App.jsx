import { LogOut } from "lucide-react";
import { useState } from "react";
import Analyzer from "@/pages/Analyzer";
import History from "@/pages/History";
import Login from "@/pages/Login";
import { AuthProvider, useAuth } from "@/lib/auth.jsx";

function NavButton({ active, onClick, mobile, children }) {
  const base = mobile
    ? "flex-1 py-3 text-sm font-mono uppercase tracking-[0.15em] border-b-2 transition-colors"
    : "px-4 py-2 text-xs font-mono uppercase tracking-[0.15em] border-b-2 transition-colors";
  const state = active
    ? "border-accent text-foreground"
    : "border-transparent text-muted-foreground hover:text-foreground";
  return (
    <button type="button" onClick={onClick} className={`${base} ${state}`}>
      {children}
    </button>
  );
}

function TopNav({ tab, setTab }) {
  const { user, signOut } = useAuth();
  return (
    <header className="border-b border-border bg-background sticky top-0 z-40">
      <div className="max-w-5xl mx-auto px-6 md:px-8 py-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-8">
          <div className="font-display italic text-2xl leading-none">Answer Analyzer</div>
          <nav className="hidden sm:flex gap-1">
            <NavButton active={tab === "analyzer"} onClick={() => setTab("analyzer")}>Analyze</NavButton>
            <NavButton active={tab === "history"} onClick={() => setTab("history")}>History</NavButton>
          </nav>
        </div>
        <div className="flex items-center gap-4">
          <div className="hidden md:block text-right">
            <div className="text-sm font-medium">{user?.display_name}</div>
            <div className="text-xs text-muted-foreground">{user?.email}</div>
          </div>
          <button type="button" onClick={signOut} aria-label="Sign out"
            className="p-2 rounded-md text-muted-foreground hover:text-foreground hover:bg-muted transition-colors">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
      <nav className="sm:hidden border-t border-border flex">
        <NavButton active={tab === "analyzer"} onClick={() => setTab("analyzer")} mobile>Analyze</NavButton>
        <NavButton active={tab === "history"} onClick={() => setTab("history")} mobile>History</NavButton>
      </nav>
    </header>
  );
}

function Shell() {
  const { user, loading } = useAuth();
  const [tab, setTab] = useState("analyzer");

  if (loading) return (
    <div className="min-h-screen flex items-center justify-center text-muted-foreground">
      <span className="inline-block w-4 h-4 border-2 border-border border-t-accent rounded-full animate-spin mr-3" />
      <span className="font-mono text-xs uppercase tracking-[0.2em]">Starting up</span>
    </div>
  );

  if (!user) return <Login />;

  return (
    <div className="min-h-screen">
      <TopNav tab={tab} setTab={setTab} />
      <main className="max-w-5xl mx-auto px-6 md:px-8 py-10 md:py-14">
        {tab === "analyzer" ? <Analyzer /> : <History />}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}
