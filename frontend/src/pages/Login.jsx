// Login / Signup page. Single route with a mode toggle at the top.
// Dark canvas backdrop, glass panel for the form. Uses real /auth endpoints.

import { ArrowRight, Loader2 } from "lucide-react";
import { useState } from "react";
import CanvasDotGrid from "@/components/CanvasDotGrid";
import { Input } from "@/components/ui/Input";
import { Win98Button } from "@/components/ui/Win98Button";
import { useAuth } from "@/lib/auth";
import { ApiError } from "@/lib/api";
import {
  isValidEmail,
  sanitizeEmail,
  sanitizeSingleLine,
  validatePassword,
} from "@/lib/sanitize";

export default function Login() {
  const { signIn, signUp } = useAuth();
  const [mode, setMode] = useState("signin"); // "signin" | "signup"
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const isSignup = mode === "signup";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    const cleanEmail = sanitizeEmail(email);
    const cleanName = sanitizeSingleLine(displayName, 60);

    if (!isValidEmail(cleanEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    const pwError = validatePassword(password);
    if (pwError) {
      setError(pwError);
      return;
    }

    setLoading(true);
    try {
      if (isSignup) {
        await signUp({ email: cleanEmail, password, displayName: cleanName });
      } else {
        await signIn({ email: cleanEmail, password });
      }
      // On success the AuthProvider updates user, which causes App to swap
      // this page out for the analyzer. No manual navigation needed.
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  const switchMode = (next) => {
    setMode(next);
    setError(null);
  };

  return (
    <div className="min-h-screen relative overflow-hidden bg-[#0a0806] text-white flex flex-col">
      {/* Radial gradient + animated dot grid backdrop */}
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,_rgba(40,30,20,0.4)_0%,_transparent_70%)]" />
      <CanvasDotGrid />
      <div className="absolute inset-0 bg-gradient-to-b from-black/60 via-transparent to-black/80" />

      {/* Brand strip */}
      <header className="relative z-10 px-6 md:px-12 py-6 flex items-center justify-between">
        <div className="font-display italic text-xl">Answer Analyzer</div>
        <div className="font-mono text-[0.7rem] uppercase tracking-[0.2em] text-white/50">
          Semantic · NLI · Grammar
        </div>
      </header>

      {/* Centered card */}
      <main className="relative z-10 flex-1 flex items-center justify-center px-6 pb-16">
        <div className="w-full max-w-md glass rounded-xl p-8 md:p-10">
          {/* Mode toggle */}
          <div className="flex gap-1 mb-8 p-1 rounded-full bg-white/5 border border-white/10">
            <button
              type="button"
              onClick={() => switchMode("signin")}
              className={`flex-1 py-2 rounded-full text-xs font-mono uppercase tracking-[0.15em] transition-colors ${
                !isSignup
                  ? "bg-white text-black"
                  : "text-white/60 hover:text-white"
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => switchMode("signup")}
              className={`flex-1 py-2 rounded-full text-xs font-mono uppercase tracking-[0.15em] transition-colors ${
                isSignup
                  ? "bg-white text-black"
                  : "text-white/60 hover:text-white"
              }`}
            >
              Sign up
            </button>
          </div>

          <div className="mb-6">
            <h1 className="font-display text-3xl leading-tight mb-1">
              {isSignup ? "Create your account" : "Welcome back"}
            </h1>
            <p className="text-sm text-white/60 font-light">
              {isSignup
                ? "Set up an account to save your analyses."
                : "Sign in to continue analyzing answers."}
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {isSignup && (
              <div>
                <label className="block mb-1.5 text-xs font-mono uppercase tracking-wider text-white/60">
                  Display name <span className="text-white/30">(optional)</span>
                </label>
                <Input
                  type="text"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="How you'd like to be addressed"
                  className="bg-white/5 border-white/10 text-white placeholder:text-white/30 focus-visible:border-white/40"
                  autoComplete="name"
                  maxLength={60}
                />
              </div>
            )}

            <div>
              <label className="block mb-1.5 text-xs font-mono uppercase tracking-wider text-white/60">
                Email
              </label>
              <Input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="bg-white/5 border-white/10 text-white placeholder:text-white/30 focus-visible:border-white/40"
                autoComplete="email"
                required
                maxLength={254}
              />
            </div>

            <div>
              <label className="block mb-1.5 text-xs font-mono uppercase tracking-wider text-white/60">
                Password
              </label>
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={isSignup ? "At least 8 characters" : "Your password"}
                className="bg-white/5 border-white/10 text-white placeholder:text-white/30 focus-visible:border-white/40"
                autoComplete={isSignup ? "new-password" : "current-password"}
                required
                minLength={isSignup ? 8 : undefined}
                maxLength={128}
              />
            </div>

            {error && (
              <div
                role="alert"
                className="text-sm text-[#ffb3a8] bg-[#3a1a14] border border-[#6a2a20] rounded-md px-3 py-2"
              >
                {error}
              </div>
            )}

            <div className="pt-2 flex justify-end">
              <Win98Button type="submit" disabled={loading} className="min-w-[140px]">
                <span className="flex items-center gap-2">
                  {loading ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : null}
                  {isSignup ? "Create account" : "Sign in"}
                  {!loading && <ArrowRight className="h-3.5 w-3.5" />}
                </span>
              </Win98Button>
            </div>
          </form>

          <p className="mt-8 text-xs text-white/40 text-center font-light">
            {isSignup
              ? "Already have an account? "
              : "New to Answer Analyzer? "}
            <button
              type="button"
              onClick={() => switchMode(isSignup ? "signin" : "signup")}
              className="underline hover:text-white transition-colors"
            >
              {isSignup ? "Sign in" : "Create one"}
            </button>
          </p>
        </div>
      </main>
    </div>
  );
}
