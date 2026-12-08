"use client";

import React, { useState } from "react";
import { apiFetch } from "@/lib/api";
import { ChevronDown, ChevronUp, Send } from "lucide-react";

const STAFF_CHIPS = [
  "Tổng quan hồ sơ hôm nay",
  "Hồ sơ nào lệch tên",
  "Ngành nào nhiều NV1 nhất",
  "Kiểm tra hồ sơ MDA26-000001",
  "Soạn email nhắc bổ sung học bạ",
];

interface StaffChatMsg {
  sender: "user" | "bot";
  text: string;
  intent?: string;
  confidence?: number;
  referenceData?: any;
  openRef?: boolean;
}

export default function StaffAssistantPage() {
  const [input, setInput] = useState("");
  const [advancedMode, setAdvancedMode] = useState(false);
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<StaffChatMsg[]>([
    {
      sender: "bot",
      text: "Chào cán bộ tuyển sinh! Bạn có thể truy vấn trực tiếp số liệu đợt tuyển sinh, thống kê cảnh báo, tra cứu nhanh mã hồ sơ hoặc soạn mẫu thông báo.",
    },
  ]);

  async function ask(q: string) {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setMessages((p) => [...p, { sender: "user", text: trimmed }]);
    setInput("");
    setLoading(true);
    try {
      const res = await apiFetch("/chat/staff/ask", {
        method: "POST",
        body: JSON.stringify({ question: trimmed, use_ai_advanced: advancedMode }),
      });
      setMessages((p) => [
        ...p,
        {
          sender: "bot",
          text: res.answer,
          intent: res.intent,
          confidence: res.confidence,
          referenceData: res.reference_data,
          openRef: false,
        },
      ]);
    } catch (e: any) {
      setMessages((p) => [...p, { sender: "bot", text: e.message }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="h-[calc(100vh-3rem)] flex flex-col bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-primary-dark">9. Trợ lý nghiệp vụ cán bộ</h1>
          <p className="text-xs text-slate-500">Truy vấn số liệu SQL chính xác kèm hộp Dữ liệu đối chiếu</p>
        </div>
        <div className="flex items-center gap-2 bg-slate-100 p-1 rounded-xl text-xs font-semibold">
          <button
            onClick={() => setAdvancedMode(false)}
            className={`px-3 py-1.5 rounded-lg ${!advancedMode ? "bg-primary text-white" : "text-slate-600"}`}
          >
            Chế độ nhanh (SQL)
          </button>
          <button
            onClick={() => setAdvancedMode(true)}
            className={`px-3 py-1.5 rounded-lg ${advancedMode ? "bg-accent text-white" : "text-slate-600"}`}
          >
            AI nâng cao (Soạn thông báo)
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4 bg-surface">
        {messages.map((m, idx) => (
          <div key={idx} className={`flex flex-col ${m.sender === "user" ? "items-end" : "items-start"}`}>
            <div
              className={`max-w-2xl rounded-2xl px-4 py-3 text-sm whitespace-pre-line ${
                m.sender === "user"
                  ? "bg-primary text-white"
                  : "bg-white border border-slate-200 text-slate-800 shadow-sm"
              }`}
            >
              {m.text}
              {m.referenceData && (
                <div className="mt-2 pt-2 border-t border-slate-100">
                  <button
                    onClick={() =>
                      setMessages((prev) =>
                        prev.map((item, i) => (i === idx ? { ...item, openRef: !item.openRef } : item))
                      )
                    }
                    className="text-xs text-primary font-semibold flex items-center gap-1"
                  >
                    <span>Dữ liệu đối chiếu ({m.intent})</span>
                    {m.openRef ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </button>
                  {m.openRef && (
                    <pre className="mt-1.5 p-2.5 rounded-lg bg-slate-900 text-emerald-300 text-[11px] overflow-x-auto">
                      {JSON.stringify(m.referenceData, null, 2)}
                    </pre>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="px-4 py-2 border-t border-slate-100 flex flex-wrap gap-2 bg-white">
        {STAFF_CHIPS.map((c) => (
          <button
            key={c}
            onClick={() => ask(c)}
            className="text-xs px-3 py-1.5 rounded-full bg-primary-light text-primary font-medium hover:bg-blue-100"
          >
            {c}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(input);
        }}
        className="p-3 border-t border-slate-200 flex gap-2 bg-white"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Nhập câu hỏi thống kê hoặc yêu cầu soạn thông báo..."
          className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 text-sm"
        />
        <button
          type="submit"
          disabled={loading}
          className="px-5 py-2.5 rounded-xl bg-primary text-white font-bold text-sm flex items-center gap-1.5"
        >
          <Send className="w-4 h-4" /> Gửi
        </button>
      </form>
    </div>
  );
}
