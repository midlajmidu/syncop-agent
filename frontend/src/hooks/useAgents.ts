import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";

export interface Agent {
  _id?: string;
  name: string;
  description: string;
  instructions: string;
  weather_enabled: boolean;
  created_at?: string;
  updated_at?: string;
}

export function useAgents() {
  const queryClient = useQueryClient();

  const agentQuery = useQuery<Agent | null>({
    queryKey: ["agent"],
    queryFn: async () => {
      try {
        const res = await api.get<Agent>("/agent");
        return res;
      } catch (err: any) {
        // Return null on 404 when no agent is configured yet
        if (err.message && err.message.includes("No agent found")) {
          return null;
        }
        throw err;
      }
    },
    retry: false,
  });

  const createAgentMutation = useMutation<any, Error, Agent>({
    mutationFn: (newAgent) => api.post("/agent", newAgent),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agent"] });
    },
  });

  const updateAgentMutation = useMutation<any, Error, Agent>({
    mutationFn: (updatedAgent) => api.put("/agent", updatedAgent),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agent"] });
    },
  });

  const deleteAgentMutation = useMutation<any, Error, void>({
    mutationFn: () => api.delete("/agent"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agent"] });
    },
  });

  return {
    agent: agentQuery.data || null,
    isLoadingAgent: agentQuery.isLoading,
    agentError: agentQuery.error,
    createAgent: createAgentMutation.mutateAsync,
    isCreating: createAgentMutation.isPending,
    updateAgent: updateAgentMutation.mutateAsync,
    isUpdating: updateAgentMutation.isPending,
    deleteAgent: deleteAgentMutation.mutateAsync,
    isDeleting: deleteAgentMutation.isPending,
  };
}
