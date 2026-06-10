import React, { useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { useConversations, Conversation } from "../hooks/useConversations";
import { useToast } from "./ui/toast";
import {
  Sparkles,
  Plus,
  MessageSquare,
  LayoutDashboard,
  UserSquare2,
  FolderLock,
  Settings as SettingsIcon,
  LogOut,
  Search,
  Trash2,
  ChevronLeft,
  Database
} from "lucide-react";
import { cn } from "./ui/button";

interface SidebarProps {
  isOpen: boolean;
  setIsOpen: (open: boolean) => void;
  isPinned?: boolean;
}

export const Sidebar: React.FC<SidebarProps> = ({ isOpen, setIsOpen, isPinned = true }) => {
  const { user, logout } = useAuth();
  const { conversations, deleteConversation } = useConversations();
  const navigate = useNavigate();
  const location = useLocation();
  const [search, setSearch] = useState("");
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const { success, error: toastError } = useToast();

  // Determine active tab from URL path
  const getActiveTab = () => {
    const path = location.pathname;
    if (path.startsWith("/chat")) return "chat";
    if (path.startsWith("/agents")) return "agents";
    if (path.startsWith("/documents")) return "kb";
    if (path.startsWith("/settings")) return "settings";
    return "dashboard";
  };

  const activeTab = getActiveTab();

  // Extract active conversation ID from URL
  const activeConversationId = location.pathname.startsWith("/chat/")
    ? location.pathname.split("/chat/")[1]
    : null;

  const filteredConversations = conversations.filter((c) =>
    (c.title || "New Chat").toLowerCase().includes(search.toLowerCase())
  );

  const handleNewChat = () => {
    navigate("/chat");
    setIsOpen(false);
  };

  const handleConversationClick = (id: string) => {
    navigate(`/chat/${id}`);
    setIsOpen(false);
  };

  const handleNavClick = (path: string) => {
    navigate(path);
    setIsOpen(false);
  };

  const handleDeleteConversation = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    try {
      await deleteConversation(id);
      success("Conversation deleted successfully");
      // If we deleted the active conversation, go to new chat
      if (activeConversationId === id) {
        navigate("/chat");
      }
    } catch (err: any) {
      toastError(err.message || "Failed to delete conversation");
    }
  };

  const navItems = [
    { path: "/dashboard", id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { path: "/agents", id: "agents", label: "Agent Settings", icon: UserSquare2 },
    { path: "/documents", id: "kb", label: "Knowledge Base", icon: Database },
    { path: "/settings", id: "settings", label: "Settings", icon: SettingsIcon },
  ];

  return (
    <>
      {/* Mobile Sidebar Overlay */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/40 backdrop-blur-sm lg:hidden transition-all"
          onClick={() => setIsOpen(false)}
        />
      )}

      {/* Main Sidebar */}
      <aside className={cn(
        "fixed inset-y-0 left-0 z-40 flex flex-col w-64 bg-card border-r border-border transition-all duration-300 lg:static",
        isOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0",
        isPinned
          ? "lg:w-64 lg:border-r"
          : "lg:w-0 lg:border-r-0 lg:overflow-hidden"
      )}>
        {/* Top brand header */}
        <div className="flex h-16 items-center justify-between px-4 border-b border-border">
          <div className="flex items-center gap-2 font-display font-bold text-lg text-primary select-none">
            <Sparkles size={20} className="animate-pulse-slow" />
            <span>SyncOps Agent</span>
          </div>
          <button
            onClick={() => setIsOpen(false)}
            className="p-1 rounded-lg hover:bg-secondary text-muted-foreground lg:hidden"
          >
            <ChevronLeft size={18} />
          </button>
        </div>

        {/* New Chat Button */}
        <div className="p-3">
          <button
            onClick={handleNewChat}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary/10 border border-primary/20 hover:bg-primary/20 px-4 py-2 text-sm font-semibold text-primary transition-all duration-200 shadow-sm shadow-primary/5 active:scale-[0.98]"
          >
            <Plus size={16} />
            <span>New Chat</span>
          </button>
        </div>

        {/* Navigation tabs */}
        <nav className="px-2 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => handleNavClick(item.path)}
                className={cn(
                  "flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-all duration-150",
                  active
                    ? "bg-primary/10 text-primary border-l-2 border-primary"
                    : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                )}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Divider */}
        <div className="h-[1px] bg-border my-4 mx-3" />

        {/* Conversation list with Search */}
        <div className="flex-1 flex flex-col min-h-0 px-3">
          <div className="relative mb-3">
            <Search size={14} className="absolute left-2.5 top-2.5 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search conversations..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full bg-secondary/60 rounded-md py-1.5 pl-8 pr-3 text-xs placeholder-muted-foreground text-foreground border border-transparent focus:border-border focus:outline-none transition-all duration-200"
            />
          </div>

          <div className="flex-1 overflow-y-auto space-y-0.5 pr-1">
            <div className="text-[10px] font-semibold text-muted-foreground tracking-wider uppercase px-2 mb-2">
              Recent Chats
            </div>

            {filteredConversations.length === 0 ? (
              <div className="text-xs text-muted-foreground text-center py-4 italic">
                No chats found
              </div>
            ) : (
              filteredConversations.map((c) => {
                const active = activeConversationId === c.conversation_id;
                return (
                  <div
                    key={c.conversation_id}
                    onClick={() => handleConversationClick(c.conversation_id)}
                    className={cn(
                      "group flex items-center justify-between rounded-lg px-3 py-2 text-sm cursor-pointer transition-all duration-150",
                      active
                        ? "bg-primary/5 text-primary"
                        : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                    )}
                  >
                    <div className="flex items-center gap-2 min-w-0 flex-1">
                      <MessageSquare size={15} className="flex-shrink-0" />
                      <span className="truncate text-xs font-medium">
                        {c.title || "New Chat"}
                      </span>
                    </div>

                    <button
                      onClick={(e) => handleDeleteConversation(e, c.conversation_id)}
                      className="opacity-0 group-hover:opacity-100 p-0.5 rounded text-muted-foreground hover:text-red-500 hover:bg-red-500/10 transition-all ml-1"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* User profile dropdown drawer */}
        <div className="p-3 border-t border-border mt-auto relative">
          {showProfileMenu && (
            <>
              <div className="fixed inset-0 z-10" onClick={() => setShowProfileMenu(false)} />
              <div className="absolute bottom-16 left-3 right-3 z-20 rounded-xl bg-card border border-border shadow-xl p-1 animate-fade-in">
                <button
                  onClick={() => {
                    navigate("/settings");
                    setShowProfileMenu(false);
                    setIsOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-muted-foreground hover:bg-secondary hover:text-foreground transition-all"
                >
                  <SettingsIcon size={14} />
                  <span>Account Settings</span>
                </button>
                <div className="h-[1px] bg-border my-1" />
                <button
                  onClick={logout}
                  className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-red-500 hover:bg-red-500/10 transition-all"
                >
                  <LogOut size={14} />
                  <span>Sign Out</span>
                </button>
              </div>
            </>
          )}

          <button
            onClick={() => setShowProfileMenu(!showProfileMenu)}
            className="flex w-full items-center gap-3 rounded-xl p-2 hover:bg-secondary transition-all duration-150 border border-transparent hover:border-border select-none"
          >
            <div className="h-8 w-8 rounded-lg bg-primary/10 flex items-center justify-center border border-primary/20 text-primary font-display font-bold text-sm">
              {user?.name ? user.name.charAt(0).toUpperCase() : "U"}
            </div>
            <div className="flex-1 min-w-0 text-left">
              <p className="text-xs font-semibold text-foreground truncate">{user?.name}</p>
              <p className="text-[10px] text-muted-foreground truncate">{user?.email}</p>
            </div>
          </button>
        </div>
      </aside>
    </>
  );
};
