import React, { useState } from "react";
import { useLocation } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { Menu, ChevronLeft, ChevronRight } from "lucide-react";

interface LayoutProps {
  children: React.ReactNode;
}

const getBreadcrumb = (pathname: string): string => {
  if (pathname.startsWith("/chat")) return "Assistant Workspace";
  if (pathname.startsWith("/agents")) return "Agent Studio";
  if (pathname.startsWith("/documents")) return "Knowledge Center";
  if (pathname.startsWith("/settings")) return "Platform Settings";
  return "Dashboard Metrics";
};

export const Layout: React.FC<LayoutProps> = ({ children }) => {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [isDesktopSidebarPinned, setIsDesktopSidebarPinned] = useState(true);
  const location = useLocation();

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-background">
      {/* Collapsible Left Sidebar */}
      <Sidebar
        isOpen={isSidebarOpen}
        setIsOpen={setIsSidebarOpen}
        isPinned={isDesktopSidebarPinned}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden relative">
        {/* Top Header Panel */}
        <header className="flex h-16 items-center justify-between px-4 border-b border-border bg-card/60 backdrop-blur-md select-none shrink-0">
          <div className="flex items-center gap-3">
            {/* Mobile Sidebar Toggle Button */}
            <button
              onClick={() => setIsSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg hover:bg-secondary text-muted-foreground"
            >
              <Menu size={20} />
            </button>

            {/* Desktop Sidebar Toggle Button */}
            <button
              onClick={() => setIsDesktopSidebarPinned(!isDesktopSidebarPinned)}
              className="hidden lg:flex p-2 rounded-lg hover:bg-secondary text-muted-foreground items-center justify-center transition-all active:scale-95"
              title={isDesktopSidebarPinned ? "Collapse Sidebar" : "Expand Sidebar"}
            >
              {isDesktopSidebarPinned ? <ChevronLeft size={18} /> : <ChevronRight size={18} />}
            </button>

            {/* Breadcrumb section — derived from URL */}
            <span className="text-sm font-semibold font-display tracking-wide uppercase text-muted-foreground lg:ml-2">
              {getBreadcrumb(location.pathname)}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <div className="text-[10px] bg-primary/10 border border-primary/20 text-primary font-bold px-2 py-0.5 rounded-full select-none">
              v1.0.0 Stable
            </div>
          </div>
        </header>

        {/* Inner Tab viewport */}
        <main className="flex-1 overflow-y-auto relative bg-background">
          {children}
        </main>
      </div>
    </div>
  );
};
