import React from "react";
import { Routes, Route, Navigate, useLocation } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import { ToastProvider } from "./components/ui/toast";
import { AuthPages } from "./components/AuthPages";
import { Layout } from "./components/Layout";
import { Dashboard } from "./components/Dashboard";
import { ChatInterface } from "./components/ChatInterface";
import { AgentManager } from "./components/AgentManager";
import { KnowledgeBase } from "./components/KnowledgeBase";
import { Settings } from "./components/Settings";
import { Sparkles } from "lucide-react";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: false,
    },
  },
});

// ─── Protected Route ──────────────────────────────────────────────────────────
// Redirects unauthenticated users to /login.
// Redirects authenticated users away from /login and /register to /dashboard.
const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex h-screen w-screen flex-col items-center justify-center bg-background select-none">
        <div className="h-12 w-12 rounded-xl bg-primary/10 flex items-center justify-center border border-primary/20 text-primary mb-4 animate-bounce">
          <Sparkles size={24} className="animate-spin-slow" />
        </div>
        <p className="text-xs font-semibold text-muted-foreground animate-pulse">
          Loading platform assets...
        </p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
};

// ─── Auth Guard (redirects already-logged-in users away from /login) ─────────
const AuthGuard: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="flex h-screen w-screen flex-col items-center justify-center bg-background select-none">
        <div className="h-12 w-12 rounded-xl bg-primary/10 flex items-center justify-center border border-primary/20 text-primary mb-4 animate-bounce">
          <Sparkles size={24} className="animate-spin-slow" />
        </div>
        <p className="text-xs font-semibold text-muted-foreground animate-pulse">
          Loading platform assets...
        </p>
      </div>
    );
  }

  if (user) {
    return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
};

// ─── App Routes ───────────────────────────────────────────────────────────────
const AppRoutes: React.FC = () => {
  return (
    <Routes>
      {/* Auth pages — redirect to dashboard if already logged in */}
      <Route
        path="/login"
        element={
          <AuthGuard>
            <AuthPages />
          </AuthGuard>
        }
      />
      <Route
        path="/register"
        element={
          <AuthGuard>
            <AuthPages />
          </AuthGuard>
        }
      />

      {/* Protected application routes — all wrapped in shared Layout */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <Layout>
              <Dashboard />
            </Layout>
          </ProtectedRoute>
        }
      />

      {/* New chat — no conversation pre-selected */}
      <Route
        path="/chat"
        element={
          <ProtectedRoute>
            <Layout>
              <ChatInterface />
            </Layout>
          </ProtectedRoute>
        }
      />

      {/* Existing conversation — ID from URL */}
      <Route
        path="/chat/:conversationId"
        element={
          <ProtectedRoute>
            <Layout>
              <ChatInterface />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/agents"
        element={
          <ProtectedRoute>
            <Layout>
              <AgentManager />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/documents"
        element={
          <ProtectedRoute>
            <Layout>
              <KnowledgeBase />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/settings"
        element={
          <ProtectedRoute>
            <Layout>
              <Settings />
            </Layout>
          </ProtectedRoute>
        }
      />

      {/* Default redirect */}
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
};

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}
