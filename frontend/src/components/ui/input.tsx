import React from "react";
import { cn } from "./button";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  error?: string;
  label?: string;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, error, label, type = "text", ...props }, ref) => {
    return (
      <div className="w-full space-y-1.5">
        {label ? (
          <label className="text-xs font-semibold text-muted-foreground tracking-wide uppercase">
            {label}
          </label>
        ) : null}
        <input
          type={type}
          ref={ref}
          className={cn(
            "flex w-full rounded-lg border border-input bg-card/40 px-3 py-2 text-sm ring-offset-background file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 transition-all duration-200",
            error ? "border-red-500 focus-visible:ring-red-500" : "border-border",
            className
          )}
          {...props}
        />
        {error ? (
          <p className="text-xs font-medium text-red-500 animate-fade-in">{error}</p>
        ) : null}
      </div>
    );
  }
);

Input.displayName = "Input";
