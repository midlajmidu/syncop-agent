import React, { useState, useEffect, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useConversations, Message } from "../hooks/useConversations";
import { useToast } from "./ui/toast";
import { Button } from "./ui/button";
import {
  Send,
  Sparkles,
  Copy,
  RotateCcw,
  Check,
  Calendar,
  User
} from "lucide-react";
import { cn } from "./ui/button";

export const ChatInterface: React.FC = () => {
  // Read conversationId from URL — undefined means new chat
  const { conversationId: urlConversationId } = useParams<{ conversationId?: string }>();
  const navigate = useNavigate();
  const conversationId = urlConversationId || null;

  const { useMessages, sendMessage, isSending } = useConversations();
  const { data: messages = [], isLoading: isLoadingMessages } = useMessages(conversationId);
  const { success, error: toastError } = useToast();

  const [input, setInput] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [streamingText, setStreamingText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [currentStreamingAnswer, setCurrentStreamingAnswer] = useState("");

  // Process messages for streaming
  const displayMessages = React.useMemo(() => {
    if (!isStreaming || !currentStreamingAnswer) return messages;

    const lastMsg = messages[messages.length - 1];
    if (lastMsg && lastMsg.role === "assistant" && lastMsg.content === currentStreamingAnswer) {
      return messages.map((msg, index) =>
        index === messages.length - 1
          ? { ...msg, content: streamingText }
          : msg
      );
    } else {
      return [
        ...messages,
        {
          _id: "temp-streaming",
          conversation_id: conversationId || "",
          role: "assistant" as const,
          content: streamingText,
          created_at: new Date().toISOString(),
        }
      ];
    }
  }, [messages, isStreaming, currentStreamingAnswer, streamingText, conversationId]);

  // Auto Scroll logic
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [displayMessages, streamingText, isSending]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isSending || isStreaming) return;

    const currentMsg = input;
    setInput("");

    try {
      setCurrentStreamingAnswer("");
      const res = await sendMessage({
        message: currentMsg,
        conversationId: conversationId,
      });

      // If this was a new chat, navigate to the permanent URL for this conversation
      if (!conversationId && res.conversation_id) {
        navigate(`/chat/${res.conversation_id}`, { replace: true });
      }

      // Simulate streaming response UI
      setCurrentStreamingAnswer(res.answer);
      simulateStreaming(res.answer);
    } catch (err: any) {
      toastError(err.message || "Failed to send message");
    }
  };

  const simulateStreaming = (text: string) => {
      setIsStreaming(true);
      setStreamingText("");
      let index = 0;
      const interval = setInterval(() => {
        setStreamingText((prev) => prev + text.charAt(index));
        index++;
        if (index >= text.length) {
          clearInterval(interval);
          setIsStreaming(false);
          setStreamingText("");
          setCurrentStreamingAnswer("");
        }
      }, 10);
    };

  const handleCopy = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    success("Copied to clipboard!");
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleRegenerate = async (lastUserMsg: string) => {
    if (isSending || isStreaming) return;
    try {
      setCurrentStreamingAnswer("");
      const res = await sendMessage({
        message: lastUserMsg,
        conversationId: conversationId,
      });
      setCurrentStreamingAnswer(res.answer);
      simulateStreaming(res.answer);
    } catch (err: any) {
      toastError(err.message || "Failed to regenerate response");
    }
  };

  const getLastUserMessage = () => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i].role === "user") {
        return messages[i].content;
      }
    }
    return null;
  };

  // --- Premium Custom Markdown & Booking Link Parser ---
  const parseMarkdown = (text: string, messageId: string) => {
    const parts = text.split(/(```[\s\S]*?```)/g);

    return parts.map((part, index) => {
      if (part.startsWith("```")) {
        const codeLines = part.slice(3, -3).trim().split("\n");
        const language = codeLines[0].match(/^[a-zA-Z0-9_-]+$/) ? codeLines[0] : "";
        const code = language ? codeLines.slice(1).join("\n") : codeLines.join("\n");

        return (
          <div key={index} className="my-4 rounded-xl border border-border overflow-hidden bg-neutral-900 shadow-lg">
            <div className="flex items-center justify-between px-4 py-2 bg-neutral-950 border-b border-border/40 select-none">
              <span className="text-xs font-semibold uppercase text-neutral-400 tracking-wider">
                {language || "code"}
              </span>
              <button
                onClick={() => handleCopy(code, `${messageId}-code-${index}`)}
                className="flex items-center gap-1.5 text-xs text-neutral-400 hover:text-white transition-colors"
              >
                {copiedId === `${messageId}-code-${index}` ? (
                  <>
                    <Check size={12} className="text-emerald-500" />
                    <span className="text-emerald-500 font-semibold">Copied!</span>
                  </>
                ) : (
                  <>
                    <Copy size={12} />
                    <span>Copy</span>
                  </>
                )}
              </button>
            </div>
            <pre className="p-4 overflow-x-auto text-xs text-emerald-400 font-mono select-text bg-neutral-900/80">
              <code>{code}</code>
            </pre>
          </div>
        );
      }

      const lines = part.split("\n");
      return (
        <div key={index} className="space-y-2 select-text">
          {lines.map((line, lIndex) => {
            const trimmedLine = line.trim();
            if (!trimmedLine) return <div key={lIndex} className="h-2" />;

            const urlRegex = /(https?:\/\/(?:[a-zA-Z0-9-]+\.)?calendly\.com\/[^\s]+)/gi;
            const linkMatch = trimmedLine.match(urlRegex);
            if (linkMatch) {
              const url = linkMatch[0];
              return (
                <div key={lIndex} className="my-4 p-4 rounded-xl bg-primary/5 border border-primary/20 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 shadow-sm">
                  <div className="flex items-center gap-3">
                    <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center text-primary">
                      <Calendar size={20} />
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-foreground font-display">Schedule Your Meeting</h4>
                      <p className="text-xs text-muted-foreground">Select an open slot in the Calendly calendar</p>
                    </div>
                  </div>
                  <a
                    href={url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex h-9 items-center justify-center rounded-lg bg-primary text-primary-foreground px-4 text-xs font-semibold hover:bg-primary/95 transition-all shadow-md active:scale-95"
                  >
                    Open Scheduler
                  </a>
                </div>
              );
            }

            if (/^\d+\.\s/.test(trimmedLine)) {
              const content = trimmedLine.replace(/^\d+\.\s/, "");
              return (
                <div key={lIndex} className="flex gap-2 text-sm pl-2">
                  <span className="font-bold text-primary flex-shrink-0">{trimmedLine.match(/^\d+/)?.[0]}.</span>
                  <span>{parseInlineMarkdown(content)}</span>
                </div>
              );
            }

            if (/^[-*]\s/.test(trimmedLine)) {
              const content = trimmedLine.replace(/^[-*]\s/, "");
              return (
                <div key={lIndex} className="flex gap-2 text-sm pl-2">
                  <span className="text-primary flex-shrink-0">•</span>
                  <span>{parseInlineMarkdown(content)}</span>
                </div>
              );
            }

            return (
              <p key={lIndex} className="text-sm leading-relaxed text-foreground">
                {parseInlineMarkdown(trimmedLine)}
              </p>
            );
          })}
        </div>
      );
    });
  };

  const parseInlineMarkdown = (text: string) => {
    const boldParts = text.split(/(\*\*.*?\*\*)/g);
    return boldParts.map((part, index) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={index} className="font-bold text-foreground font-display">
            {part.slice(2, -2)}
          </strong>
        );
      }
      return part;
    });
  };

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)] w-full overflow-hidden">
      {/* Messages Scroll viewport */}
      <div className="flex-1 overflow-y-auto px-4 py-6 md:px-6 space-y-6">
        {displayMessages.length === 0 && !isSending && !isStreaming ? (
          /* Empty Chat Welcome Screen */
          <div className="h-full flex flex-col items-center justify-center max-w-lg mx-auto text-center animate-fade-in select-none">
            <div className="h-16 w-16 rounded-2xl bg-primary/10 flex items-center justify-center border border-primary/20 text-primary mb-4 animate-bounce">
              <Sparkles size={32} />
            </div>
            <h1 className="text-2xl font-bold font-display text-foreground tracking-tight">
              SyncOps Assistant
            </h1>
            <p className="text-sm text-muted-foreground mt-2 max-w-sm">
              Ask questions, book meetings, send AI-generated emails, or query your Knowledge Base — all powered by local Ollama models.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 w-full mt-8">
              {[
                "What meeting types are available?",
                "Check schedule availability for next Monday",
                "How do I upload a document?",
                "Book a 30 Minute Meeting",
              ].map((suggestion) => (
                <button
                  key={suggestion}
                  onClick={() => setInput(suggestion)}
                  className="p-3 text-left text-xs font-medium border border-border/80 rounded-xl hover:bg-secondary hover:text-foreground text-muted-foreground transition-all duration-150 active:scale-[0.98]"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        ) : (
          /* Conversation Message Bubbles */
          <div className="max-w-3xl mx-auto space-y-6">
            {displayMessages.map((msg, index) => {
              const isUser = msg.role === "user";
              const id = msg._id || `msg-${index}`;

              return (
                <div
                  key={id}
                  className={cn(
                    "group flex gap-4 p-4 rounded-xl border border-transparent transition-colors",
                    isUser
                      ? "bg-secondary/40 justify-end"
                      : "bg-card/20 border-border/40 chat-bubble-assistant"
                  )}
                >
                  {!isUser && (
                    <div className="h-8 w-8 rounded-lg bg-primary/10 flex items-center justify-center text-primary font-bold text-xs flex-shrink-0 border border-primary/20">
                      <Sparkles size={14} />
                    </div>
                  )}

                  <div className="flex-1 space-y-3 min-w-0 max-w-[85%]">
                    {parseMarkdown(msg.content, id)}

                    <div className="flex items-center gap-3 opacity-0 group-hover:opacity-100 transition-opacity select-none pt-2">
                      <button
                        onClick={() => handleCopy(msg.content, id)}
                        className="flex items-center gap-1 text-[10px] font-semibold text-muted-foreground hover:text-foreground transition-colors"
                        title="Copy message"
                      >
                        {copiedId === id ? (
                          <>
                            <Check size={11} className="text-emerald-500" />
                            <span className="text-emerald-500">Copied</span>
                          </>
                        ) : (
                          <>
                            <Copy size={11} />
                            <span>Copy</span>
                          </>
                        )}
                      </button>

                      {index === displayMessages.length - 1 && isUser && (
                        <button
                          onClick={() => handleRegenerate(msg.content)}
                          className="flex items-center gap-1 text-[10px] font-semibold text-muted-foreground hover:text-foreground transition-colors"
                          title="Regenerate reply"
                        >
                          <RotateCcw size={11} />
                          <span>Regenerate</span>
                        </button>
                      )}
                    </div>
                  </div>

                  {isUser && (
                    <div className="h-8 w-8 rounded-lg bg-secondary flex items-center justify-center text-muted-foreground font-bold text-xs flex-shrink-0 border border-border">
                      <User size={14} />
                    </div>
                  )}
                </div>
              );
            })}

            {/* Loaders & Typing Indicator */}
            {isSending && !streamingText && (
              <div className="flex items-center gap-4 p-4 pl-12 text-xs text-muted-foreground animate-pulse select-none">
                <div className="flex space-x-1">
                  <div className="h-1.5 w-1.5 bg-muted-foreground rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
                  <div className="h-1.5 w-1.5 bg-muted-foreground rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
                  <div className="h-1.5 w-1.5 bg-muted-foreground rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
                </div>
                <span>SyncOps Assistant is typing...</span>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input Message Bar */}
      <div className="p-4 bg-card/40 border-t border-border shrink-0 select-none">
        <form onSubmit={handleSend} className="max-w-3xl mx-auto relative flex items-center">
          <input
            type="text"
            placeholder="Ask anything or schedule slots..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isSending || isStreaming}
            className="w-full bg-secondary/60 border border-border/80 rounded-xl py-3 pl-4 pr-12 text-sm placeholder-muted-foreground focus:border-primary focus:outline-none transition-all duration-200 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={!input.trim() || isSending || isStreaming}
            className="absolute right-2.5 p-2 rounded-lg bg-primary text-primary-foreground hover:bg-primary/95 transition-all shadow-md disabled:bg-muted disabled:text-muted-foreground disabled:shadow-none disabled:pointer-events-none active:scale-95"
          >
            <Send size={15} />
          </button>
        </form>
        <p className="text-[10px] text-center text-muted-foreground mt-2 select-none">
          SyncOps Agent uses Ollama, vector search, and live booking APIs.
        </p>
      </div>
    </div>
  );
};
