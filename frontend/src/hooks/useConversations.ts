import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";

export interface Conversation {
  conversation_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  booking_active?: boolean;
}

export interface Message {
  _id?: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface ChatResponse {
  answer: string;
  conversation_id: string;
}

export function useConversations() {
  const queryClient = useQueryClient();

  const conversationsQuery = useQuery<Conversation[]>({
    queryKey: ["conversations"],
    queryFn: () => api.get<Conversation[]>("/conversations"),
    staleTime: 5000,
  });

  const useConversationMetadata = (conversationId: string | null) => {
    return useQuery<Conversation>({
      queryKey: ["conversation", conversationId],
      queryFn: () => api.get<Conversation>(`/conversations/${conversationId}`),
      enabled: !!conversationId,
    });
  };

  const useMessages = (conversationId: string | null) => {
    return useQuery<Message[]>({
      queryKey: ["messages", conversationId],
      queryFn: () => api.get<Message[]>(`/conversations/${conversationId}/messages`),
      enabled: !!conversationId,
    });
  };

  const sendMessageMutation = useMutation<
    ChatResponse,
    Error,
    { message: string; conversationId: string | null }
  >({
    mutationFn: ({ message, conversationId }) =>
      api.post<ChatResponse>("/chat", {
        message,
        conversation_id: conversationId || undefined,
      }),
    onSuccess: (data, variables) => {
      // Always invalidate conversation list — catches both new auto-created
      // conversations AND updates to existing ones (updated_at sort order).
      queryClient.invalidateQueries({ queryKey: ["conversations"] });

      // Invalidate messages for the conversation that was actually used.
      // When variables.conversationId is null, the backend auto-created one
      // and returned its ID in data.conversation_id.
      const targetId = variables.conversationId || data.conversation_id;
      if (targetId) {
        queryClient.invalidateQueries({ queryKey: ["messages", targetId] });
      }
    },
  });

  const deleteConversationMutation = useMutation<any, Error, string>({
    mutationFn: (conversationId) => api.delete(`/conversations/${conversationId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    },
  });

  return {
    conversations: conversationsQuery.data || [],
    isLoadingConversations: conversationsQuery.isLoading,
    refetchConversations: conversationsQuery.refetch,
    useConversationMetadata,
    useMessages,
    sendMessage: sendMessageMutation.mutateAsync,
    isSending: sendMessageMutation.isPending,
    deleteConversation: deleteConversationMutation.mutateAsync,
  };
}
