import React, { useState } from "react";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "./ui/toast";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { ShieldCheck, Sparkles, Mail, Lock, User as UserIcon } from "lucide-react";

export const AuthPages: React.FC = () => {
  const [view, setView] = useState<"login" | "register" | "forgot">("login");
  const { login, register } = useAuth();
  const { success, error: toastError } = useToast();

  const [isLoading, setIsLoading] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email) {
      toastError("Please enter email");
      return;
    }
    
    setIsLoading(true);
    try {
      if (view === "login") {
        if (!password) {
          toastError("Please enter password");
          setIsLoading(false);
          return;
        }
        await login(email, password);
        success("Logged in successfully!");
      } else if (view === "register") {
        if (!name) {
          toastError("Please enter name");
          setIsLoading(false);
          return;
        }
        if (password.length < 6) {
          toastError("Password must be at least 6 characters");
          setIsLoading(false);
          return;
        }
        await register(name, email, password);
        success("Account created successfully!");
      } else {
        // Forgot password simulation
        success("Password reset link sent to your email!");
        setView("login");
      }
    } catch (err: any) {
      toastError(err.message || "Authentication failed");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-screen w-screen items-center justify-center bg-background p-4 relative overflow-hidden select-text">
      {/* Decorative gradient glowing spots */}
      <div className="absolute top-1/4 left-1/4 -translate-x-1/2 -translate-y-1/2 w-96 h-96 rounded-full bg-primary/15 blur-[100px] pointer-events-none" />
      <div className="absolute bottom-1/4 right-1/4 translate-x-1/2 translate-y-1/2 w-96 h-96 rounded-full bg-primary/10 blur-[100px] pointer-events-none" />

      {/* Main glass card container */}
      <div className="w-full max-w-md rounded-2xl glass glass-dark p-8 shadow-2xl z-10 transition-all duration-300 relative border border-border">
        {/* Upper Brand Icon */}
        <div className="flex flex-col items-center mb-8">
          <div className="h-12 w-12 rounded-xl bg-primary/10 flex items-center justify-center border border-primary/20 mb-3 text-primary animate-pulse-slow">
            <Sparkles size={24} />
          </div>
          <h2 className="text-2xl font-bold font-display text-foreground tracking-tight">
            {view === "login" && "Welcome Back"}
            {view === "register" && "Create Account"}
            {view === "forgot" && "Reset Password"}
          </h2>
          <p className="text-sm text-muted-foreground mt-1 text-center">
            {view === "login" && "Enter details to access SyncOps Agent Hub"}
            {view === "register" && "Get started with your custom AI agent and files"}
            {view === "forgot" && "Receive a magic login link to access your account"}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {view === "register" && (
            <div className="relative">
              <Input
                label="Full Name"
                placeholder="Jane Doe"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="pl-10"
              />
              <UserIcon size={16} className="absolute left-3 bottom-3 text-muted-foreground" />
            </div>
          )}

          <div className="relative">
            <Input
              label="Email Address"
              type="email"
              placeholder="name@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="pl-10"
            />
            <Mail size={16} className="absolute left-3 bottom-3 text-muted-foreground" />
          </div>

          {view !== "forgot" && (
            <div className="relative">
              <Input
                label="Password"
                type="password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="pl-10"
              />
              <Lock size={16} className="absolute left-3 bottom-3 text-muted-foreground" />
            </div>
          )}

          {view === "login" && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setView("forgot")}
                className="text-xs font-semibold text-primary hover:underline"
              >
                Forgot Password?
              </button>
            </div>
          )}

          <Button type="submit" className="w-full" isLoading={isLoading}>
            {view === "login" && "Sign In"}
            {view === "register" && "Sign Up"}
            {view === "forgot" && "Send Reset Link"}
          </Button>
        </form>

        {/* Footer switches */}
        <div className="mt-6 pt-6 border-t border-border/60 text-center text-sm text-muted-foreground">
          {view === "login" ? (
            <p>
              Don't have an account?{" "}
              <button
                onClick={() => setView("register")}
                className="font-semibold text-primary hover:underline focus:outline-none"
              >
                Create one
              </button>
            </p>
          ) : (
            <p>
              Already have an account?{" "}
              <button
                onClick={() => setView("login")}
                className="font-semibold text-primary hover:underline focus:outline-none"
              >
                Sign in
              </button>
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
