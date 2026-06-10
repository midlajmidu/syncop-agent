import React from "react";
import { useAuth } from "../hooks/useAuth";
import { useConversations } from "../hooks/useConversations";
import { useDocuments } from "../hooks/useDocuments";
import { useAgents } from "../hooks/useAgents";
import { Button } from "./ui/button";
import { 
  Sparkles, 
  MessageSquare, 
  Database, 
  Cpu, 
  ArrowUpRight, 
  Plus, 
  UploadCloud, 
  Settings2,
  CheckCircle,
  Clock,
  ExternalLink,
  ChevronRight
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { cn } from "./ui/button";

export const Dashboard: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { conversations } = useConversations();
  const { files } = useDocuments();
  const { agent } = useAgents();

  const totalChats = conversations.length;
  const totalDocs = files.length;
  const processedDocs = files.filter((f) => f.processed).length;

  const handleStartNewChat = () => {
    navigate("/chat");
  };

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6 select-text">
      {/* Welcome Hero header */}
      <div className="rounded-2xl border border-primary/20 bg-primary/5 p-6 relative overflow-hidden select-none shadow-md">
        {/* Glowing visual backdrop */}
        <div className="absolute right-0 top-0 h-48 w-48 rounded-full bg-primary/10 blur-3xl pointer-events-none" />
        <div className="relative z-10 space-y-2 max-w-lg">
          <h2 className="text-xl font-bold font-display text-foreground tracking-tight">
            Welcome, {user?.name || "User"} ✨
          </h2>
          <p className="text-xs text-muted-foreground leading-relaxed">
            SyncOps is ready. Start chatting with your assistant, sync files to your Knowledge Base, or customize agent behavior.
          </p>
          <div className="pt-2">
            <Button onClick={handleStartNewChat} size="sm" className="flex items-center gap-1.5 shadow-sm shadow-primary/25">
              <Plus size={14} />
              <span>Start New Chat</span>
            </Button>
          </div>
        </div>
      </div>

      {/* Grid Summary Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 select-none">
        {[
          { label: "Active Chats", count: totalChats, icon: MessageSquare, color: "text-primary bg-primary/10 border-primary/10" },
          { label: "Indexed Files", count: processedDocs, icon: Database, color: "text-emerald-500 bg-emerald-500/10 border-emerald-500/10" },
          { label: "Pending Uploads", count: totalDocs - processedDocs, icon: UploadCloud, color: "text-amber-500 bg-amber-500/10 border-amber-500/10" },
          { label: "Active Agent config", count: agent ? 1 : 0, icon: Cpu, color: "text-blue-500 bg-blue-500/10 border-blue-500/10" },
        ].map((stat, idx) => {
          const Icon = stat.icon;
          return (
            <div key={idx} className="rounded-xl border border-border bg-card/60 backdrop-blur-md p-4 flex items-center justify-between shadow-sm">
              <div>
                <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">{stat.label}</span>
                <p className="text-xl font-bold font-display text-foreground mt-0.5">{stat.count}</p>
              </div>
              <div className={cn("h-10 w-10 rounded-lg flex items-center justify-center border", stat.color)}>
                <Icon size={18} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Main split sections */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Left Column: Quick actions & integrations */}
        <div className="md:col-span-2 space-y-6">
          {/* Quick Actions Card */}
          <div className="rounded-xl border border-border bg-card/40 backdrop-blur-sm p-5 shadow-md space-y-4">
            <h3 className="text-sm font-bold font-display tracking-tight text-foreground select-none">Quick Workflows</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 select-none">
              <button
                onClick={() => navigate("/documents")}
                className="flex items-start gap-3 rounded-xl border border-border/80 hover:border-primary/40 bg-secondary/15 hover:bg-primary/5 p-4 text-left transition-all active:scale-[0.98]"
              >
                <div className="h-9 w-9 rounded-lg bg-primary/10 text-primary flex items-center justify-center flex-shrink-0">
                  <UploadCloud size={16} />
                </div>
                <div>
                  <span className="text-xs font-semibold text-foreground block">Sync Documents</span>
                  <span className="text-[10px] text-muted-foreground mt-0.5">Upload text, documents, or URLs</span>
                </div>
              </button>

              <button
                onClick={() => navigate("/agents")}
                className="flex items-start gap-3 rounded-xl border border-border/80 hover:border-primary/40 bg-secondary/15 hover:bg-primary/5 p-4 text-left transition-all active:scale-[0.98]"
              >
                <div className="h-9 w-9 rounded-lg bg-primary/10 text-primary flex items-center justify-center flex-shrink-0">
                  <Settings2 size={16} />
                </div>
                <div>
                  <span className="text-xs font-semibold text-foreground block">Edit System rules</span>
                  <span className="text-[10px] text-muted-foreground mt-0.5">Define constraints and behaviour instructions</span>
                </div>
              </button>
            </div>
          </div>

          {/* Recent chats logs */}
          <div className="rounded-xl border border-border bg-card/40 backdrop-blur-sm p-5 shadow-md space-y-4">
            <div className="flex items-center justify-between select-none">
              <h3 className="text-sm font-bold font-display tracking-tight text-foreground">Recent Chats</h3>
              <button
                onClick={() => navigate("/chat")}
                className="text-xs font-semibold text-primary hover:underline flex items-center gap-0.5"
              >
                <span>View workspace</span>
                <ArrowUpRight size={14} />
              </button>
            </div>

            <div className="space-y-2 pr-1">
              {conversations.length === 0 ? (
                <div className="text-xs text-muted-foreground text-center py-6 italic select-none">
                  No conversation history found
                </div>
              ) : (
                conversations.slice(0, 3).map((c) => (
                  <div
                    key={c.conversation_id}
                    onClick={() => {
                      navigate(`/chat/${c.conversation_id}`);
                    }}
                    className="flex items-center justify-between p-3 rounded-xl border border-border/60 hover:border-border bg-secondary/15 hover:bg-secondary/40 transition-all cursor-pointer group"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="h-8 w-8 rounded-lg bg-primary/10 text-primary flex items-center justify-center flex-shrink-0">
                        <MessageSquare size={14} />
                      </div>
                      <span className="text-xs font-semibold text-foreground truncate max-w-[240px]">
                        {c.title || "New Chat"}
                      </span>
                    </div>
                    
                    <div className="flex items-center gap-2 select-none">
                      <span className="text-[10px] text-muted-foreground">
                        {c.updated_at ? new Date(c.updated_at).toLocaleDateString() : "Just Now"}
                      </span>
                      <ChevronRight size={14} className="text-muted-foreground group-hover:text-foreground transition-colors" />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right Column: Platform integrations status panel */}
        <div className="space-y-6 select-none">
          <div className="rounded-xl border border-border bg-card/40 backdrop-blur-sm p-5 shadow-md space-y-4">
            <h3 className="text-sm font-bold font-display tracking-tight text-foreground">Integration status</h3>
            <div className="space-y-3">
              {[
                { label: "Language Model", status: "online", desc: "Qwen3:1.7b running" },
                { label: "Vector Database", status: "online", desc: "Pinecone index synced" },
                { label: "Booking API", status: "online", desc: "Calendly tokens authorized" },
                { label: "User Database", status: "online", desc: "MongoDB connected" },
              ].map((item, idx) => (
                <div key={idx} className="flex items-start justify-between p-3 rounded-xl border border-border/40 bg-secondary/10">
                  <div>
                    <span className="text-xs font-semibold text-foreground block">{item.label}</span>
                    <span className="text-[10px] text-muted-foreground">{item.desc}</span>
                  </div>
                  <div className="flex items-center gap-1 text-[9px] font-bold text-emerald-500 uppercase tracking-wide bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded-full mt-0.5">
                    <CheckCircle size={8} />
                    <span>{item.status}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
