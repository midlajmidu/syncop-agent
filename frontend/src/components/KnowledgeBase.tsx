import React, { useState } from "react";
import { useDocuments, DocumentFile } from "../hooks/useDocuments";
import { useToast } from "./ui/toast";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Dialog } from "./ui/dialog";
import { 
  Database,
  UploadCloud,
  FileText,
  Globe,
  Plus,
  Trash2,
  Search,
  Loader2,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  File,
  BarChart3,
  HardDrive
} from "lucide-react";
import { cn } from "./ui/button";

export const KnowledgeBase: React.FC = () => {
  const {
    files,
    isLoadingFiles,
    uploadFile,
    isUploadingFile,
    uploadProgress,
    uploadText,
    isUploadingText,
    uploadUrl,
    isUploadingUrl,
    processDocuments,
    isProcessingStarting,
    activeJob,
    isPollingJob,
    deleteFile,
  } = useDocuments();

  const { success, error: toastError } = useToast();

  const [search, setSearch] = useState("");
  const [activeUploadTab, setActiveUploadTab] = useState<"file" | "text" | "url">("file");

  // Inputs
  const [textContent, setTextContent] = useState("");
  const [webUrl, setWebUrl] = useState("");
  const [isUploadDialogOpen, setIsUploadDialogOpen] = useState(false);
  const [fileToUpload, setFileToUpload] = useState<File | null>(null);

  // Stats calculation
  const totalCount = files.length;
  const processedCount = files.filter((f) => f.processed).length;
  const failedCount = files.filter((f) => f.status === "failed").length;

  const totalSizeBytes = files.reduce((acc, f) => acc + (f.file_size || 0), 0);
  const formatSize = (bytes: number) => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + " " + sizes[i];
  };
  
  // Filtered files
  const filteredFiles = files.filter((f) =>
    f.file_name.toLowerCase().includes(search.toLowerCase())
  );

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const dropped = e.dataTransfer.files[0];
      const validTypes = [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
        "text/csv"
      ];
      if (validTypes.includes(dropped.type) || dropped.name.endsWith(".csv") || dropped.name.endsWith(".docx")) {
        setFileToUpload(dropped);
      } else {
        toastError("Unsupported file format. Please upload PDF, DOCX, TXT or CSV.");
      }
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFileToUpload(e.target.files[0]);
    }
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (activeUploadTab === "file") {
        if (!fileToUpload) {
          toastError("Please select a file to upload");
          return;
        }
        await uploadFile(fileToUpload);
        success("Document uploaded successfully!");
        setFileToUpload(null);
      } else if (activeUploadTab === "text") {
        if (textContent.length < 20) {
          toastError("Text content must be at least 20 characters");
          return;
        }
        await uploadText(textContent);
        success("Raw text block saved successfully!");
        setTextContent("");
      } else {
        if (!webUrl.startsWith("http://") && !webUrl.startsWith("https://")) {
          toastError("Please enter a valid website URL");
          return;
        }
        await uploadUrl(webUrl);
        success("URL submitted successfully!");
        setWebUrl("");
      }
      setIsUploadDialogOpen(false);
    } catch (err: any) {
      toastError(err.message || "Failed to upload document");
    }
  };

  const handleTriggerProcess = async () => {
    try {
      await processDocuments();
      success("Vector processing started!");
    } catch (err: any) {
      toastError(err.message || "Failed to trigger document processing");
    }
  };

  const handleDeleteFile = async (id: string) => {
    try {
      await deleteFile(id);
      success("Document deleted successfully");
    } catch (err: any) {
      toastError(err.message || "Failed to delete document");
    }
  };

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6 select-text">
      {/* Page header section */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold font-display text-foreground tracking-tight">Knowledge Center</h2>
          <p className="text-xs text-muted-foreground">Manage files, websites, and text snippets used as agent context</p>
        </div>
        <Button onClick={() => setIsUploadDialogOpen(true)} size="sm" className="flex items-center gap-1.5 shadow-sm shadow-primary/20">
          <Plus size={15} />
          <span>Upload Document</span>
        </Button>
      </div>

      {/* Metrics / Statistics Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 select-none">
        <div className="rounded-xl border border-border bg-card/60 backdrop-blur-md p-4 flex items-center justify-between shadow-sm">
          <div>
            <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">Total Documents</span>
            <p className="text-2xl font-bold font-display text-foreground mt-0.5">{totalCount}</p>
          </div>
          <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center text-primary border border-primary/10">
            <FileText size={18} />
          </div>
        </div>

        <div className="rounded-xl border border-border bg-card/60 backdrop-blur-md p-4 flex items-center justify-between shadow-sm">
          <div>
            <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">Indexed</span>
            <p className="text-2xl font-bold font-display text-foreground mt-0.5">{processedCount}</p>
          </div>
          <div className="h-10 w-10 rounded-lg bg-emerald-500/10 flex items-center justify-center text-emerald-500 border border-emerald-500/10">
            <CheckCircle2 size={18} />
          </div>
        </div>

        <div className="rounded-xl border border-border bg-card/60 backdrop-blur-md p-4 flex items-center justify-between shadow-sm">
          <div>
            <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">Knowledge Size</span>
            <p className="text-2xl font-bold font-display text-foreground mt-0.5">
              {formatSize(totalSizeBytes)}
            </p>
          </div>
          <div className="h-10 w-10 rounded-lg bg-amber-500/10 flex items-center justify-center text-amber-500 border border-amber-500/10">
            <HardDrive size={18} />
          </div>
        </div>
      </div>

      {/* Job status banner if vectorizing is active */}
      {isPollingJob && activeJob && (
        <div className="rounded-xl border border-primary/20 bg-primary/5 p-4 flex flex-col md:flex-row md:items-center justify-between gap-4 select-none animate-pulse-slow">
          <div className="flex items-center gap-3">
            <Loader2 size={18} className="animate-spin text-primary flex-shrink-0" />
            <div>
              <span className="text-xs font-bold text-foreground block">Vector Processing In Progress</span>
              <span className="text-[10px] text-muted-foreground">
                Embedding chunks into Pinecone vector index...
              </span>
            </div>
          </div>
          <div className="flex items-center gap-4 w-full md:w-auto">
            <div className="flex-1 md:w-48 bg-secondary/80 rounded-full h-2 overflow-hidden border border-border">
              <div 
                className="bg-primary h-full transition-all duration-300"
                style={{ 
                  width: `${(activeJob.processed_documents / (activeJob.total_documents || 1)) * 100}%` 
                }}
              />
            </div>
            <span className="text-[10px] font-bold text-muted-foreground tracking-wider">
              {activeJob.processed_documents} / {activeJob.total_documents} Files
            </span>
          </div>
        </div>
      )}

      {/* Complete File list table */}
      <div className="rounded-xl border border-border bg-card/40 backdrop-blur-sm shadow-md overflow-hidden">
        <div className="p-4 border-b border-border/80 flex flex-col md:flex-row gap-3 items-center justify-between select-none">
          {/* Search bar */}
          <div className="relative w-full md:max-w-xs">
            <Search size={14} className="absolute left-3 top-3 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search files..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full bg-secondary/60 rounded-lg py-2 pl-9 pr-3 text-xs placeholder-muted-foreground text-foreground border border-transparent focus:border-border focus:outline-none transition-all duration-200"
            />
          </div>

          {/* Indexing trigger button */}
          {files.some((f) => !f.processed && f.status !== "processing") && (
            <Button 
              onClick={handleTriggerProcess} 
              size="sm" 
              isLoading={isProcessingStarting}
              className="w-full md:w-auto flex items-center gap-1.5"
            >
              <BarChart3 size={14} />
              <span>Index Pending Files</span>
            </Button>
          )}
        </div>

        {isLoadingFiles ? (
          <div className="p-8 text-center animate-pulse space-y-3">
            <div className="h-6 bg-muted/60 rounded-md w-full" />
            <div className="h-6 bg-muted/60 rounded-md w-full" />
            <div className="h-6 bg-muted/60 rounded-md w-full" />
          </div>
        ) : filteredFiles.length === 0 ? (
          /* Empty state */
          <div className="p-12 text-center flex flex-col items-center justify-center select-none">
            <div className="h-12 w-12 rounded-xl bg-muted/60 flex items-center justify-center text-muted-foreground mb-3 border border-border">
              <Database size={20} />
            </div>
            <h4 className="text-sm font-bold text-foreground font-display tracking-tight">No Documents Uploaded</h4>
            <p className="text-xs text-muted-foreground mt-1 max-w-xs leading-relaxed">
              Upload PDF, DOCX, TXT, CSV documents, URLs, or text chunks to build your agent knowledge base.
            </p>
          </div>
        ) : (
          /* Table Layout list */
          <div className="overflow-x-auto select-text">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-secondary/40 border-b border-border/80 text-muted-foreground font-semibold tracking-wider select-none">
                  <th className="p-4">Resource Name</th>
                  <th className="p-4">Source Type</th>
                  <th className="p-4">Indexing Status</th>
                  <th className="p-4">Created Date</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {filteredFiles.map((file) => (
                  <tr key={file.document_id} className="hover:bg-secondary/20 transition-colors">
                    <td className="p-4 font-medium text-foreground truncate max-w-[200px]" title={file.file_name}>
                      {file.file_name}
                    </td>
                    <td className="p-4 select-none">
                      <span className="capitalize px-2 py-0.5 rounded bg-muted/80 text-muted-foreground text-[10px] font-semibold">
                        {file.source_type}
                      </span>
                    </td>
                    <td className="p-4 select-none">
                      {file.processed ? (
                        <div className="flex items-center gap-1.5 text-emerald-500 font-semibold">
                          <CheckCircle2 size={12} />
                          <span>Indexed</span>
                        </div>
                      ) : file.status === "processing" ? (
                        <div className="flex items-center gap-1.5 text-primary font-semibold animate-pulse">
                          <Loader2 size={12} className="animate-spin" />
                          <span>Processing</span>
                        </div>
                      ) : file.status === "failed" ? (
                        <div className="flex items-center gap-1.5 text-red-500 font-semibold">
                          <XCircle size={12} />
                          <span>Failed</span>
                        </div>
                      ) : file.status === "queued" ? (
                        <div className="flex items-center gap-1.5 text-blue-400 font-semibold">
                          <Loader2 size={12} />
                          <span>Queued</span>
                        </div>
                      ) : (
                        <div className="flex items-center gap-1.5 text-amber-500 font-semibold">
                          <AlertTriangle size={12} />
                          <span>Pending</span>
                        </div>
                      )}
                    </td>
                    <td className="p-4 text-muted-foreground select-none">
                      {file.created_at ? new Date(file.created_at).toLocaleDateString() : "Just Now"}
                    </td>
                    <td className="p-4 text-right select-none">
                      <button
                        onClick={() => handleDeleteFile(file.document_id)}
                        className="p-1.5 rounded hover:bg-red-500/10 text-muted-foreground hover:text-red-500 transition-all"
                        title="Delete document"
                      >
                        <Trash2 size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Upload Dialog Portal */}
      <Dialog
        isOpen={isUploadDialogOpen}
        onClose={() => setIsUploadDialogOpen(false)}
        title="Upload Document"
      >
        <div className="space-y-4">
          {/* Tab selector */}
          <div className="flex bg-secondary/80 rounded-lg p-0.5 select-none text-xs font-semibold">
            {[
              { id: "file", label: "Local File", icon: UploadCloud },
              { id: "text", label: "Text Snippet", icon: FileText },
              { id: "url", label: "Web URL", icon: Globe },
            ].map((tab) => {
              const Icon = tab.icon;
              const active = activeUploadTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveUploadTab(tab.id as any)}
                  className={cn(
                    "flex-1 flex items-center justify-center gap-1.5 py-1.5 rounded-md transition-all duration-150",
                    active ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  <Icon size={14} />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          <form onSubmit={handleUploadSubmit} className="space-y-4 pt-2">
            {activeUploadTab === "file" && (
              <div className="space-y-3">
                {/* Drag-and-drop zone */}
                <div
                  onDragOver={handleDragOver}
                  onDrop={handleDrop}
                  className="border-2 border-dashed border-border/80 hover:border-primary/50 bg-secondary/10 hover:bg-primary/5 rounded-xl p-8 text-center cursor-pointer transition-all flex flex-col items-center justify-center select-none"
                  onClick={() => document.getElementById("fileInput")?.click()}
                >
                  <UploadCloud size={32} className="text-muted-foreground mb-3 animate-pulse-slow" />
                  <span className="text-xs font-semibold text-foreground block">
                    {fileToUpload ? fileToUpload.name : "Drag and drop file here"}
                  </span>
                  <span className="text-[10px] text-muted-foreground mt-1">
                    Supports PDF, DOCX, TXT, CSV (Max 15MB)
                  </span>
                  <input
                    id="fileInput"
                    type="file"
                    accept=".pdf,.docx,.txt,.csv"
                    className="hidden"
                    onChange={handleFileChange}
                  />
                </div>
                {fileToUpload && (
                  <div className="flex items-center justify-between p-2 rounded-lg bg-secondary/30 border border-border text-xs">
                    <div className="flex items-center gap-2 truncate">
                      <File size={14} className="text-primary" />
                      <span className="truncate">{fileToUpload.name}</span>
                    </div>
                    <button 
                      type="button" 
                      onClick={() => setFileToUpload(null)}
                      className="text-muted-foreground hover:text-foreground"
                    >
                      Remove
                    </button>
                  </div>
                )}

                {/* Real-time upload progress indicator */}
                {isUploadingFile && uploadProgress > 0 && (
                  <div className="space-y-1 select-none pt-1">
                    <div className="flex items-center justify-between text-[10px] font-bold text-muted-foreground uppercase tracking-wider">
                      <span>Uploading File</span>
                      <span>{uploadProgress}%</span>
                    </div>
                    <div className="w-full bg-secondary/80 rounded-full h-1.5 overflow-hidden border border-border">
                      <div 
                        className="bg-primary h-full transition-all duration-150"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}

            {activeUploadTab === "text" && (
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-muted-foreground tracking-wide uppercase">Raw Text Content</label>
                <textarea
                  placeholder="Paste or write text information you want the agent to remember..."
                  value={textContent}
                  onChange={(e) => setTextContent(e.target.value)}
                  rows={5}
                  className="flex w-full rounded-lg border border-input bg-card/40 px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 border-border transition-all duration-200"
                />
              </div>
            )}

            {activeUploadTab === "url" && (
              <Input
                label="Website URL"
                placeholder="https://example.com/about-us"
                value={webUrl}
                onChange={(e) => setWebUrl(e.target.value)}
              />
            )}

            <Button 
              type="submit" 
              className="w-full mt-4" 
              isLoading={isUploadingFile || isUploadingText || isUploadingUrl}
            >
              Confirm Upload
            </Button>
          </form>
        </div>
      </Dialog>
    </div>
  );
};
