import React, { createContext, useContext, useState, useCallback } from "react";
import { AlertCircle, CheckCircle, Info, XCircle, X } from "lucide-react";
import { cn } from "./button";

type ToastType = "success" | "error" | "info" | "warning";

interface Toast {
  id: string;
  message: string;
  type: ToastType;
  duration?: number;
}

interface ToastContextType {
  toast: (message: string, type?: ToastType, duration?: number) => void;
  success: (message: string, duration?: number) => void;
  error: (message: string, duration?: number) => void;
  info: (message: string, duration?: number) => void;
}

const ToastContext = createContext<ToastContextType | undefined>(undefined);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<Toast[]>([]);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const toast = useCallback((message: string, type: ToastType = "info", duration = 3000) => {
    const id = Math.random().toString(36).substring(2, 9);
    setToasts((prev) => [...prev, { id, message, type, duration }]);
    setTimeout(() => removeToast(id), duration);
  }, [removeToast]);

  const success = useCallback((msg: string, dur?: number) => toast(msg, "success", dur), [toast]);
  const error = useCallback((msg: string, dur?: number) => toast(msg, "error", dur), [toast]);
  const info = useCallback((msg: string, dur?: number) => toast(msg, "info", dur), [toast]);

  return (
    <ToastContext.Provider value={{ toast, success, error, info }}>
      {children}
      
      {/* Toast container overlay */}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={cn(
              "flex items-start gap-3 p-4 rounded-xl shadow-lg border pointer-events-auto animate-slide-in relative overflow-hidden backdrop-blur-md",
              {
                "bg-emerald-500/10 border-emerald-500/30 text-emerald-600 dark:text-emerald-400": t.type === "success",
                "bg-red-500/10 border-red-500/30 text-red-600 dark:text-red-400": t.type === "error",
                "bg-blue-500/10 border-blue-500/30 text-blue-600 dark:text-blue-400": t.type === "info",
                "bg-amber-500/10 border-amber-500/30 text-amber-600 dark:text-amber-400": t.type === "warning",
              }
            )}
          >
            {/* Progress countdown indicator */}
            <div 
              className={cn("absolute bottom-0 left-0 h-[2px] transition-all", {
                "bg-emerald-500": t.type === "success",
                "bg-red-500": t.type === "error",
                "bg-blue-500": t.type === "info",
                "bg-amber-500": t.type === "warning",
              })}
              style={{
                width: "100%",
                animation: `countdown ${t.duration || 3000}ms linear forwards`,
                transformOrigin: "left"
              }}
            />

            <div className="flex-shrink-0 mt-0.5">
              {t.type === "success" && <CheckCircle size={18} />}
              {t.type === "error" && <XCircle size={18} />}
              {t.type === "info" && <Info size={18} />}
              {t.type === "warning" && <AlertCircle size={18} />}
            </div>
            
            <div className="flex-1 text-sm font-medium pr-4 break-words leading-tight">{t.message}</div>
            
            <button
              onClick={() => removeToast(t.id)}
              className="flex-shrink-0 p-0.5 rounded-full hover:bg-neutral-800/10 dark:hover:bg-white/10 transition-colors"
            >
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
      
      {/* Dynamic inline style for progress animation */}
      <style>{`
        @keyframes countdown {
          from { transform: scaleX(1); }
          to { transform: scaleX(0); }
        }
      `}</style>
    </ToastContext.Provider>
  );
};

export const useToast = () => {
  const context = useContext(ToastContext);
  if (context === undefined) {
    throw new Error("useToast must be used within a ToastProvider");
  }
  return context;
};
