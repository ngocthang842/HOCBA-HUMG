"use client";

import React, { useState } from "react";
import { usePathname } from "next/navigation";
import { apiFetch, getAccessToken } from "@/lib/api";
import { MessageCircle, Send, ThumbsDown, ThumbsUp, X } from "lucide-react";

const QUICK_CHIPS = [
  "Cách đăng ký",
  "Chụp học bạ thế nào?",
  "Điểm tự điền bị sai",
  "Hồ sơ của em duyệt chưa?",
  "Điểm chuẩn CNTT",
];

interface ChatMsg {
  id?: number;
  sender: "user" | "bot";
  text: string;
  needsSupport?: boolean;
  feedback?: "up" | "down";
}

export function CandidateChatWidget() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [sessionId, setSessionId] = useState<string>("");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      sender: "bot",
      text: "Chào bạn! Mình là Trợ lý tuyển sinh Trường Đại học Mỏ - Địa chất (mã trường MDA). Bạn cần hỗ trợ gì về đăng ký xét tuyển học bạ?",
    },
  ]);

  if (pathname?.startsWith("/can-bo")) return null;

  async function sendQuestion(q: string) {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setMessages((prev) => [...prev, { sender: "user", text: trimmed }]);
    setInput("");
    setLoading(true);
    try {
      const res = await apiFetch("/chat/candidate/ask", {
        method: "POST",
        body: JSON.stringify({ question: trimmed, session_id: sessionId || undefined }),
      });
      if (res.session_id) setSessionId(res.session_id);
      setMessages((prev) => [
        ...prev,
        {
          id: res.chat_log_id,
          sender: "bot",
          text: res.answer,
          needsSupport: res.needs_support,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          sender: "bot",
          text: "Hệ thống đang bận trong giây lát, bạn vui lòng thử lại nhé.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function sendFeedback(idx: number, chatLogId: number | undefined, fb: "up" | "down") {
    if (!chatLogId) return;
    try {
      await apiFetch("/chat/candidate/feedback", {
        method: "POST",
        body: JSON.stringify({ chat_log_id: chatLogId, feedback: fb }),
      });
      setMessages((prev) =>
        prev.map((m, i) => (i === idx ? { ...m, feedback: fb } : m))
      );
    } catch {}
  }

  async function createTicketFromQuestion(questionText: string) {
    if (!getAccessToken()) {
      setMessages((prev) => [
        ...prev,
        {
          sender: "bot",
          text: "Bạn vui lòng đăng nhập tài khoản để gửi phiếu hỏi tới cán bộ hỗ trợ nhé.",
        },
      ]);
      return;
    }
    try {
      await apiFetch("/candidate/tickets", {
        method: "POST",
        body: JSON.stringify({
          subject: "Câu hỏi từ Trợ lý tuyển sinh",
          content: questionText,
        }),
      });
      setMessages((prev) => [
        ...prev,
        {
          sender: "bot",
          text: "Đã chuyển câu hỏi tới cán bộ hỗ trợ tuyển sinh! Bạn có thể theo dõi phản hồi trong mục Hồ sơ của tôi.",
        },
      ]);
    } catch (e: any) {
      setMessages((prev) => [...prev, { sender: "bot", text: e.message }]);
    }
  }

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {!open ? (
        <button
          onClick={() => setOpen(true)}
          className="flex items-center gap-2 bg-primary hover:bg-primary-dark text-white px-4 py-3 rounded-full shadow-lg transition font-medium"
        >
          <MessageCircle className="w-5 h-5 text-accent" />
          <span>Trợ lý tuyển sinh</span>
        </button>
      ) : (
        <div className="w-[360px] max-w-[92vw] h-[520px] bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden">
          <div className="bg-primary text-white px-4 py-3 flex items-center justify-between">
            <div>
              <div className="font-semibold text-sm">Trợ lý tuyển sinh</div>
              <div className="text-[11px] text-blue-100">Trường Đại học Mỏ - Địa chất (MDA)</div>
            </div>
            <button onClick={() => setOpen(false)} className="p-1 hover:bg-white/10 rounded">
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-3 bg-surface">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`flex flex-col ${m.sender === "user" ? "items-end" : "items-start"}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-sm whitespace-pre-line ${
                    m.sender === "user"
                      ? "bg-primary text-white rounded-br-sm"
                      : "bg-white text-slate-800 border border-slate-200 rounded-bl-sm shadow-sm"
                  }`}
                >
                  {m.text}
                </div>
                {m.sender === "bot" && m.id && (
                  <div className="flex items-center gap-2 mt-1 ml-1">
                    <button
                      onClick={() => sendFeedback(idx, m.id, "up")}
                      className={`p-1 rounded hover:bg-slate-200 ${
                        m.feedback === "up" ? "text-green-600" : "text-slate-400"
                      }`}
                      title="Hữu ích"
                    >
                      <ThumbsUp className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => sendFeedback(idx, m.id, "down")}
                      className={`p-1 rounded hover:bg-slate-200 ${
                        m.feedback === "down" ? "text-red-600" : "text-slate-400"
                      }`}
                      title="Chưa chính xác"
                    >
                      <ThumbsDown className="w-3.5 h-3.5" />
                    </button>
                    {m.needsSupport && (
                      <button
                        onClick={() =>
                          createTicketFromQuestion(messages[idx - 1]?.text || "Cần hỗ trợ xét tuyển")
                        }
                        className="text-xs text-primary underline font-medium"
                      >
                        Gửi câu hỏi cho cán bộ hỗ trợ
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
            {loading && (
              <div className="text-xs text-slate-500 italic px-2">Đang tra cứu thông tin...</div>
            )}
          </div>

          <div className="px-3 py-2 bg-white border-t border-slate-100 flex gap-1.5 overflow-x-auto">
            {QUICK_CHIPS.map((chip) => (
              <button
                key={chip}
                onClick={() => sendQuestion(chip)}
                className="shrink-0 text-xs bg-primary-light text-primary px-2.5 py-1 rounded-full hover:bg-blue-100 transition"
              >
                {chip}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendQuestion(input);
            }}
            className="p-2.5 bg-white border-t border-slate-200 flex items-center gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Nhập câu hỏi về xét tuyển..."
              className="flex-1 text-sm px-3 py-2 rounded-lg border border-slate-300 focus:outline-none focus:border-primary"
            />
            <button
              type="submit"
              disabled={loading}
              className="bg-primary text-white p-2 rounded-lg hover:bg-primary-dark disabled:opacity-50"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
