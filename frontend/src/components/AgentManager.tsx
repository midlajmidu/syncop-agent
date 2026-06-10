import React, { useState } from "react";
import { useAgents, Agent } from "../hooks/useAgents";
import { useToast } from "./ui/toast";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Dialog } from "./ui/dialog";
import { 
  Sparkles, 
  Settings2, 
  Check, 
  Trash2, 
  Plus, 
  Cpu, 
  CheckCircle,
  HelpCircle,
  Calendar,
  CloudSun,
  Clock
} from "lucide-react";
import { cn } from "./ui/button";

export const AgentManager: React.FC = () => {
  const { 
    agent, 
    isLoadingAgent, 
    createAgent, 
    isCreating, 
    updateAgent, 
    isUpdating, 
    deleteAgent, 
    isDeleting 
  } = useAgents();

  const { success, error: toastError } = useToast();

  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [isConfirmDeleteOpen, setIsConfirmDeleteOpen] = useState(false);
  const [dialogMode, setDialogMode] = useState<"create" | "update">("create");

  // Form states
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [instructions, setInstructions] = useState("");
  const [weatherEnabled, setWeatherEnabled] = useState(true);

  const openCreateDialog = () => {
    setName("");
    setDescription("");
    setInstructions("");
    setWeatherEnabled(true);
    setDialogMode("create");
    setIsDialogOpen(true);
  };

  const openUpdateDialog = () => {
    if (!agent) return;
    setName(agent.name);
    setDescription(agent.description);
    setInstructions(agent.instructions);
    setWeatherEnabled(agent.weather_enabled);
    setDialogMode("update");
    setIsDialogOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (name.length < 3) {
      toastError("Agent Name must be at least 3 characters");
      return;
    }
    if (description.length < 10) {
      toastError("Agent Description must be at least 10 characters");
      return;
    }
    if (instructions.length < 10) {
      toastError("System Instructions must be at least 10 characters");
      return;
    }

    const payload: Agent = {
      name,
      description,
      instructions,
      weather_enabled: weatherEnabled,
    };

    try {
      if (dialogMode === "create") {
        await createAgent(payload);
        success("Agent created successfully!");
      } else {
        await updateAgent(payload);
        success("Agent updated successfully!");
      }
      setIsDialogOpen(false);
    } catch (err: any) {
      toastError(err.message || "Failed to save agent settings");
    }
  };

  const handleDelete = async () => {
    try {
      await deleteAgent();
      success("Agent deleted successfully!");
      setIsConfirmDeleteOpen(false);
    } catch (err: any) {
      toastError(err.message || "Failed to delete agent");
    }
  };

  if (isLoadingAgent) {
    return (
      <div className="p-6 max-w-4xl mx-auto space-y-6 animate-pulse">
        <div className="h-10 bg-muted/60 w-1/4 rounded-lg" />
        <div className="h-48 bg-muted/60 rounded-xl" />
      </div>
    );
  }

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6 select-text">
      {/* Upper header action section */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold font-display text-foreground tracking-tight">Agent Studio</h2>
          <p className="text-xs text-muted-foreground">Define system personality, core knowledge rules, and active plugins</p>
        </div>
        {!agent && (
          <Button onClick={openCreateDialog} size="sm" className="flex items-center gap-1.5 shadow-sm shadow-primary/20">
            <Plus size={15} />
            <span>Configure Agent</span>
          </Button>
        )}
      </div>

      {agent ? (
        /* Agent Overview Card */
        <div className="rounded-xl border border-border glass glass-dark p-6 shadow-xl space-y-6">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border/60 pb-6 select-none">
            <div className="flex items-start gap-4">
              <div className="h-12 w-12 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary text-xl font-display font-bold">
                {agent.name.substring(0, 2).toUpperCase()}
              </div>
              <div>
                <h3 className="text-lg font-bold text-foreground font-display tracking-tight">{agent.name}</h3>
                <p className="text-xs text-muted-foreground max-w-md mt-0.5">{agent.description}</p>
              </div>
            </div>
            
            {/* Status indicator pill */}
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-emerald-500/10 border border-emerald-500/20 text-emerald-500">
                <CheckCircle size={10} />
                <span>Active</span>
              </div>
              <div className="flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-secondary border border-border text-muted-foreground">
                <Cpu size={10} />
                <span>Qwen3:1.7b</span>
              </div>
            </div>
          </div>

          {/* Configuration sections */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-1">
              <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider block">System Instructions</span>
              <p className="text-sm text-foreground bg-secondary/30 border border-border/40 p-4 rounded-xl max-h-48 overflow-y-auto leading-relaxed select-text font-mono text-xs">
                {agent.instructions}
              </p>
            </div>

            <div className="space-y-6">
              <div className="space-y-2">
                <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider block">Active Plugins</span>
                <div className="space-y-2 select-none">
                  {/* Weather plugin status */}
                  <div className="flex items-center justify-between p-3 rounded-xl border border-border/40 bg-secondary/20">
                    <div className="flex items-center gap-3">
                      <div className={cn(
                        "h-8 w-8 rounded-lg flex items-center justify-center",
                        agent.weather_enabled ? "bg-amber-500/10 text-amber-500" : "bg-muted text-muted-foreground"
                      )}>
                        <CloudSun size={16} />
                      </div>
                      <div>
                        <span className="text-xs font-semibold block">Weather Service</span>
                        <span className="text-[10px] text-muted-foreground">Fetches real-time localized forecasts</span>
                      </div>
                    </div>
                    <span className={cn(
                      "text-[10px] font-bold uppercase",
                      agent.weather_enabled ? "text-amber-500" : "text-muted-foreground"
                    )}>
                      {agent.weather_enabled ? "Enabled" : "Disabled"}
                    </span>
                  </div>

                  {/* Calendly Booking plugin status (Always on) */}
                  <div className="flex items-center justify-between p-3 rounded-xl border border-border/40 bg-secondary/20">
                    <div className="flex items-center gap-3">
                      <div className="h-8 w-8 rounded-lg bg-primary/10 text-primary flex items-center justify-center">
                        <Calendar size={16} />
                      </div>
                      <div>
                        <span className="text-xs font-semibold block">Calendly Booking</span>
                        <span className="text-[10px] text-muted-foreground">Auto schedules and coordinates meeting slots</span>
                      </div>
                    </div>
                    <span className="text-[10px] font-bold uppercase text-primary">Active</span>
                  </div>
                </div>
              </div>

              {/* Created Timestamp */}
              <div className="flex items-center justify-between text-xs text-muted-foreground select-none pt-2 border-t border-border/40">
                <div className="flex items-center gap-1.5">
                  <Clock size={14} />
                  <span>Configured:</span>
                </div>
                <span className="font-semibold text-foreground">
                  {agent.created_at ? new Date(agent.created_at).toLocaleDateString() : "Just Now"}
                </span>
              </div>
            </div>
          </div>

          {/* Action Row */}
          <div className="flex items-center justify-end gap-3 pt-4 border-t border-border/60 select-none">
            <Button variant="danger" size="sm" onClick={() => setIsConfirmDeleteOpen(true)} className="flex items-center gap-1.5">
              <Trash2 size={14} />
              <span>Decommission Agent</span>
            </Button>
            <Button variant="outline" size="sm" onClick={openUpdateDialog} className="flex items-center gap-1.5">
              <Settings2 size={14} />
              <span>Edit Instructions</span>
            </Button>
          </div>
        </div>
      ) : (
        /* Empty State */
        <div className="rounded-xl border border-border/80 p-12 text-center flex flex-col items-center justify-center bg-card/40 backdrop-blur-sm select-none animate-fade-in">
          <div className="h-14 w-14 rounded-2xl bg-muted/60 border border-border flex items-center justify-center text-muted-foreground mb-4">
            <Settings2 size={24} className="animate-spin-slow" />
          </div>
          <h3 className="text-lg font-bold text-foreground font-display tracking-tight">No Active Agent Settings</h3>
          <p className="text-xs text-muted-foreground max-w-sm mt-1.5 leading-relaxed">
            Configure system parameters, system context rules, and define language constraints for your workspace assistant.
          </p>
          <Button onClick={openCreateDialog} size="sm" className="mt-6">
            Create Custom Agent
          </Button>
        </div>
      )}

      {/* Create / Update modal */}
      <Dialog
        isOpen={isDialogOpen}
        onClose={() => setIsDialogOpen(false)}
        title={dialogMode === "create" ? "Configure Custom Agent" : "Modify Agent Parameters"}
      >
        <form onSubmit={handleSave} className="space-y-4 pt-2">
          <Input
            label="Agent Name"
            placeholder="E.g. SyncOps Assistant"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Input
            label="Short Description"
            placeholder="E.g. Handling bookings, calendar checks, and answering questions."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-muted-foreground tracking-wide uppercase">System Instructions</label>
            <textarea
              placeholder="Define rules, constraints, tone, and specific behavioral parameters..."
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              rows={4}
              className="flex w-full rounded-lg border border-input bg-card/40 px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 border-border transition-all duration-200"
            />
          </div>

          <div className="flex items-center justify-between p-3 rounded-xl border border-border bg-secondary/20 select-none">
            <div className="flex items-center gap-3">
              <CloudSun size={18} className="text-amber-500" />
              <div>
                <span className="text-xs font-semibold block">Enable Weather Plugin</span>
                <span className="text-[10px] text-muted-foreground">Classifies and routes weather questions</span>
              </div>
            </div>
            <input
              type="checkbox"
              checked={weatherEnabled}
              onChange={(e) => setWeatherEnabled(e.target.checked)}
              className="h-4 w-4 rounded border-gray-300 text-primary focus:ring-primary"
            />
          </div>

          <Button type="submit" className="w-full mt-4" isLoading={isCreating || isUpdating}>
            {dialogMode === "create" ? "Save & Create" : "Save Changes"}
          </Button>
        </form>
      </Dialog>

      {/* Delete Confirmation Modal */}
      <Dialog
        isOpen={isConfirmDeleteOpen}
        onClose={() => setIsConfirmDeleteOpen(false)}
        title="Confirm Decommissioning"
      >
        <div className="space-y-4 pt-2 select-none">
          <div className="flex items-start gap-3 p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-600 dark:text-red-400">
            <HelpCircle size={18} className="flex-shrink-0 mt-0.5" />
            <div className="text-xs font-medium leading-relaxed">
              Warning: Decommissioning this agent deletes the agent configuration permanently. The assistant will fall back to general model instructions.
            </div>
          </div>
          <div className="flex items-center justify-end gap-3 pt-2">
            <Button variant="outline" size="sm" onClick={() => setIsConfirmDeleteOpen(false)}>
              Cancel
            </Button>
            <Button variant="danger" size="sm" onClick={handleDelete} isLoading={isDeleting}>
              Confirm Delete
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  );
};
