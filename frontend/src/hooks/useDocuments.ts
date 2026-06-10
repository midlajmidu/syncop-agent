import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useState, useEffect } from "react";

export interface DocumentFile {
  document_id: string;
  file_name: string;
  source_type: "file" | "text" | "url";
  status: string;
  processed: boolean;
  file_size?: number;
  created_at: string;
}

export interface UploadResult {
  message: string;
  document_id: string;
}

// Field names match backend response exactly:
// { job_id, status, total_documents, processed_documents, created_at }
export interface ProcessingJob {
  job_id: string;
  status: "queued" | "processing" | "completed" | "failed";
  processed_documents: number;  // was processed_count (WRONG)
  total_documents: number;      // was total_count (WRONG)
  error?: string;
  created_at?: string;
}

export function useDocuments() {
  const queryClient = useQueryClient();
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number>(0);

  const filesQuery = useQuery<DocumentFile[]>({
    queryKey: ["files"],
    queryFn: () => api.get<DocumentFile[]>("/files"),
    staleTime: 5000,
  });

  // Background job status query, active only when an activeJobId is tracked
  const jobStatusQuery = useQuery<ProcessingJob>({
    queryKey: ["jobStatus", activeJobId],
    queryFn: () => api.get<ProcessingJob>(`/documents/status/${activeJobId}`),
    enabled: !!activeJobId,
    refetchInterval: (query) => {
      const state = query.state.data;
      if (state && (state.status === "completed" || state.status === "failed")) {
        return false;
      }
      return 2000; // Poll every 2 seconds
    },
  });

  // Watch job status to invalidate files and clear active job when finished
  useEffect(() => {
    let timer: any = null;
    if (jobStatusQuery.data) {
      const { status } = jobStatusQuery.data;
      if (status === "completed" || status === "failed") {
        queryClient.invalidateQueries({ queryKey: ["files"] });
        // Clear active job after 5 seconds so the UI can settle
        timer = setTimeout(() => {
          setActiveJobId(null);
        }, 5000);
      }
    }
    return () => {
      if (timer) clearTimeout(timer);
    };
  }, [jobStatusQuery.data, queryClient]);

  const uploadFileMutation = useMutation<UploadResult, Error, File>({
    mutationFn: (file) => {
      setUploadProgress(0);
      return api.uploadFile<UploadResult>("/documents/upload", file, (percent) => {
        setUploadProgress(percent);
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["files"] });
      setTimeout(() => setUploadProgress(0), 1000);
    },
    onError: () => {
      setUploadProgress(0);
    }
  });

  const uploadTextMutation = useMutation<UploadResult, Error, string>({
    mutationFn: (content) => api.post<UploadResult>("/documents/upload/text", { content }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["files"] });
    },
  });

  const uploadUrlMutation = useMutation<UploadResult, Error, string>({
    mutationFn: (url) => api.post<UploadResult>("/documents/upload/url", { url }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["files"] });
    },
  });

  const processMutation = useMutation<{ job_id: string; message: string; total_documents: number }, Error, void>({
    mutationFn: () => api.post<{ job_id: string; message: string; total_documents: number }>("/documents/process"),
    onSuccess: (data) => {
      setActiveJobId(data.job_id);
      queryClient.invalidateQueries({ queryKey: ["files"] });
    },
  });

  const deleteFileMutation = useMutation<any, Error, string>({
    mutationFn: (fileId) => api.delete(`/files/${fileId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["files"] });
    },
  });

  return {
    files: filesQuery.data || [],
    isLoadingFiles: filesQuery.isLoading,
    refetchFiles: filesQuery.refetch,

    uploadFile: uploadFileMutation.mutateAsync,
    isUploadingFile: uploadFileMutation.isPending,
    uploadProgress,

    uploadText: uploadTextMutation.mutateAsync,
    isUploadingText: uploadTextMutation.isPending,

    uploadUrl: uploadUrlMutation.mutateAsync,
    isUploadingUrl: uploadUrlMutation.isPending,

    processDocuments: processMutation.mutateAsync,
    isProcessingStarting: processMutation.isPending,

    activeJob: jobStatusQuery.data || null,
    isPollingJob: !!activeJobId && jobStatusQuery.data?.status !== "completed" && jobStatusQuery.data?.status !== "failed",

    deleteFile: deleteFileMutation.mutateAsync,
    isDeletingFile: deleteFileMutation.isPending,
  };
}
