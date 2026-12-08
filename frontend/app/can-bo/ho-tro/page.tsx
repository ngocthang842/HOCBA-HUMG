"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export default function SupportAndKnowledgePage() {
  const [tab, setTab] = useState<"tickets" | "kb">("tickets");
  const [data, setData] = useState<any>({ tickets: [], chat_reviews: [], knowledge_docs: [], intent_models: [] });
  const [replyMap, setReplyMap] = useState<Record<number, string>>({});
  const [newDoc, setNewDoc] = useState({ intent: "how_to_register", title: "", question: "", answer: "" });
  const [retraining, setRetraining] = useState(false);
  const [msg, setMsg] = useState("");

  function load() {
    apiFetch("/staff/support")
      .then(setData)
      .catch(() => null);
  }

  useEffect(() => {
    load();
  }, []);

  async function replyTicket(id: number) {
    const content = replyMap[id];
    if (!content?.trim()) return;
    await apiFetch(`/staff/support/tickets/${id}/reply`, {
      method: "POST",
      body: JSON.stringify({ content, status: "RESOLVED" }),
    });
    setMsg("Đã gửi phản hồi phiếu hỗ trợ.");
    load();
  }

  async function addFaq(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/staff/knowledge-docs", {
        method: "POST",
        body: JSON.stringify({
          intent: newDoc.intent,
          role_scope: "candidate",
          title: newDoc.title,
          questions: [newDoc.question],
          answer: newDoc.answer,
          needs_confirmation: newDoc.answer.includes("[CẦN XÁC NHẬN]"),
          is_approved: true,
        }),
      });
      setNewDoc({ intent: "how_to_register", title: "", question: "", answer: "" });
      setMsg("Đã lưu mục Kho tri thức.");
      load();
    } catch (err: any) {
      setMsg(err.message);
    }
  }

  async function triggerRetrain() {
    setRetraining(true);
    setMsg("");
    try {
      const res = await apiFetch("/staff/knowledge-docs/retrain", { method: "POST" });
      setMsg(`Huấn luyện lại thành công! Phiên bản ${res.version} — Macro-F1: ${(res.macro_f1 * 100).toFixed(1)}% (${res.sample_count} mẫu).`);
      load();
    } catch (err: any) {
      setMsg(err.message);
    } finally {
      setRetraining(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-primary-dark">8. Hỗ trợ thí sinh & Kho tri thức</h1>
          <p className="text-xs text-slate-500">Xử lý phiếu hỗ trợ, cải thiện câu hỏi 👎 và huấn luyện lại bộ phân loại ý định</p>
        </div>
        <button
          disabled={retraining}
          onClick={triggerRetrain}
          className="px-4 py-2.5 rounded-xl bg-accent hover:bg-accent-dark text-white text-xs font-bold shadow disabled:opacity-50"
        >
          {retraining ? "Đang huấn luyện lại..." : "Huấn luyện lại Trợ lý (Hot-Reload)"}
        </button>
      </div>

      {msg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium">
          {msg}
        </div>
      )}

      <div className="flex gap-2 bg-white p-1.5 rounded-2xl border border-slate-200 w-fit">
        <button
          onClick={() => setTab("tickets")}
          className={`px-4 py-2 rounded-xl text-xs font-bold ${
            tab === "tickets" ? "bg-primary text-white" : "text-slate-600"
          }`}
        >
          Tab 1: Phiếu hỗ trợ & Câu hỏi cần bổ sung
        </button>
        <button
          onClick={() => setTab("kb")}
          className={`px-4 py-2 rounded-xl text-xs font-bold ${
            tab === "kb" ? "bg-primary text-white" : "text-slate-600"
          }`}
        >
          Tab 2: Kho tri thức (FAQ)
        </button>
      </div>

      {tab === "tickets" ? (
        <div className="grid lg:grid-cols-2 gap-5">
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="font-bold text-sm text-primary-dark">
              Phiếu hỗ trợ từ thí sinh ({data.tickets?.length || 0})
            </h2>
            {(data.tickets || []).length === 0 ? (
              <div className="text-xs text-slate-400">Chưa có phiếu hỗ trợ mới.</div>
            ) : (
              data.tickets.map((t: any) => (
                <div key={t.id} className="p-3.5 rounded-xl border border-slate-200 space-y-2 text-xs">
                  <div className="flex justify-between font-bold">
                    <span>#{t.id} — {t.subject}</span>
                    <span className="text-primary">{t.status}</span>
                  </div>
                  {(t.messages || []).map((m: any) => (
                    <div key={m.id} className="p-2 rounded bg-surface">
                      <strong>{m.sender_role}:</strong> {m.content}
                    </div>
                  ))}
                  <div className="flex gap-2">
                    <input
                      value={replyMap[t.id] || ""}
                      onChange={(e) => setReplyMap((p) => ({ ...p, [t.id]: e.target.value }))}
                      placeholder="Nhập câu trả lời cho thí sinh..."
                      className="flex-1 px-2.5 py-1.5 rounded border"
                    />
                    <button
                      onClick={() => replyTicket(t.id)}
                      className="px-3 py-1.5 rounded bg-primary text-white font-semibold"
                    >
                      Trả lời
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="font-bold text-sm text-primary-dark">
              Câu hỏi thí sinh bấm 👎 hoặc cần bổ sung ({data.chat_reviews?.length || 0})
            </h2>
            {(data.chat_reviews || []).map((c: any) => (
              <div key={c.id} className="p-3 rounded-xl border border-slate-200 text-xs space-y-1">
                <div className="font-bold">Hỏi: {c.question}</div>
                <div className="text-slate-500">Intent dự đoán: {c.predicted_intent} ({Math.round(c.confidence * 100)}%)</div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="space-y-5">
          <form onSubmit={addFaq} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm grid md:grid-cols-4 gap-3 text-xs">
            <input
              required
              value={newDoc.intent}
              onChange={(e) => setNewDoc((p) => ({ ...p, intent: e.target.value }))}
              placeholder="Mã intent (VD: how_to_register)"
              className="px-3 py-2 rounded-xl border"
            />
            <input
              required
              value={newDoc.title}
              onChange={(e) => setNewDoc((p) => ({ ...p, title: e.target.value }))}
              placeholder="Tiêu đề mục hướng dẫn"
              className="px-3 py-2 rounded-xl border"
            />
            <input
              required
              value={newDoc.question}
              onChange={(e) => setNewDoc((p) => ({ ...p, question: e.target.value }))}
              placeholder="Câu hỏi mẫu"
              className="px-3 py-2 rounded-xl border"
            />
            <button type="submit" className="bg-primary text-white font-bold rounded-xl py-2">
              + Thêm vào Kho tri thức
            </button>
            <textarea
              required
              rows={2}
              value={newDoc.answer}
              onChange={(e) => setNewDoc((p) => ({ ...p, answer: e.target.value }))}
              placeholder="Câu trả lời chuẩn (thêm [CẦN XÁC NHẬN] nếu chờ Ban tuyển sinh chốt)..."
              className="md:col-span-4 px-3 py-2 rounded-xl border"
            />
          </form>

          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="font-bold text-sm text-primary-dark">
              Danh sách câu hỏi thường gặp ({data.knowledge_docs?.length || 0})
            </h2>
            <div className="space-y-2 max-h-[420px] overflow-y-auto">
              {(data.knowledge_docs || []).map((d: any) => (
                <div key={d.id} className="p-3.5 rounded-xl border border-slate-200 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-primary-dark">
                      [{d.intent}] {d.title}
                    </span>
                    <div className="flex items-center gap-2">
                      {d.needs_confirmation && (
                        <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-bold">
                          [CẦN XÁC NHẬN]
                        </span>
                      )}
                      <span className={d.is_approved ? "text-emerald-700 font-semibold" : "text-amber-600"}>
                        {d.is_approved ? "Đã duyệt" : "Chờ duyệt"}
                      </span>
                    </div>
                  </div>
                  <p className="text-slate-600">{d.answer}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
