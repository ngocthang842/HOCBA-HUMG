"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export default function UsersAndRbacPage() {
  const [users, setUsers] = useState<any[]>([]);
  const [form, setForm] = useState({
    email: "",
    full_name: "",
    password: "",
    role_code: "REVIEWER",
    scope_type: "ALL",
    scope_value: "*",
  });
  const [totpSetup, setTotpSetup] = useState<any>(null);
  const [totpCode, setTotpCode] = useState("");
  const [msg, setMsg] = useState("");

  function load() {
    apiFetch("/staff/users")
      .then((res) => setUsers(res.items || []))
      .catch(() => null);
  }

  useEffect(() => {
    load();
  }, []);

  async function createStaff(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/staff/users", { method: "POST", body: JSON.stringify(form) });
      setMsg(`Đã tạo tài khoản cán bộ ${form.email}`);
      setForm({ email: "", full_name: "", password: "", role_code: "REVIEWER", scope_type: "ALL", scope_value: "*" });
      load();
    } catch (err: any) {
      setMsg(err.message);
    }
  }

  async function toggleLock(u: any) {
    await apiFetch(`/staff/users/${u.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_locked: !u.is_locked }),
    });
    load();
  }

  async function init2FA() {
    const res = await apiFetch("/auth/2fa/setup", { method: "POST" });
    setTotpSetup(res);
  }

  async function confirm2FA() {
    try {
      await apiFetch("/auth/2fa/enable", {
        method: "POST",
        body: JSON.stringify({ code: totpCode }),
      });
      setMsg("Đã kích hoạt bảo mật 2FA TOTP cho tài khoản của bạn!");
      setTotpSetup(null);
      load();
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-2xl font-bold text-primary-dark">10. Người dùng & Phân quyền RBAC</h1>
          <p className="text-xs text-slate-500">4 cấp cán bộ kèm phạm vi dữ liệu theo Khoa / Ngành & Xác thực 2FA TOTP</p>
        </div>
        <button
          onClick={init2FA}
          className="px-4 py-2 rounded-xl bg-accent text-white text-xs font-bold"
        >
          Thiết lập 2FA TOTP cho tài khoản của tôi
        </button>
      </div>

      {msg && (
        <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary-dark text-xs font-medium">
          {msg}
        </div>
      )}

      {totpSetup && (
        <div className="bg-amber-50 border border-amber-300 rounded-2xl p-4 space-y-2 text-xs">
          <div className="font-bold text-amber-900">Thiết lập Google Authenticator / TOTP 2FA:</div>
          <div>Mã khóa bí mật (Secret): <code className="font-bold">{totpSetup.secret}</code></div>
          <div className="text-slate-500 break-all">{totpSetup.otpauth_uri}</div>
          <div className="flex gap-2 pt-1">
            <input
              value={totpCode}
              onChange={(e) => setTotpCode(e.target.value)}
              placeholder="Nhập 6 số từ ứng dụng Authenticator"
              className="px-3 py-1.5 rounded border bg-white"
            />
            <button
              onClick={confirm2FA}
              className="px-4 py-1.5 rounded bg-primary text-white font-bold"
            >
              Kích hoạt 2FA
            </button>
          </div>
        </div>
      )}

      <form onSubmit={createStaff} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm grid md:grid-cols-6 gap-3 text-xs">
        <input
          required
          value={form.full_name}
          onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))}
          placeholder="Họ tên cán bộ"
          className="px-3 py-2 rounded-xl border"
        />
        <input
          type="email"
          required
          value={form.email}
          onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
          placeholder="Email cán bộ"
          className="px-3 py-2 rounded-xl border"
        />
        <input
          type="password"
          required
          value={form.password}
          onChange={(e) => setForm((p) => ({ ...p, password: e.target.value }))}
          placeholder="Mật khẩu"
          className="px-3 py-2 rounded-xl border"
        />
        <select
          value={form.role_code}
          onChange={(e) => setForm((p) => ({ ...p, role_code: e.target.value }))}
          className="px-3 py-2 rounded-xl border bg-white"
        >
          <option value="REVIEWER">REVIEWER (Cán bộ duyệt)</option>
          <option value="SUPPORT">SUPPORT (Cán bộ hỗ trợ)</option>
          <option value="ADMISSION_MANAGER">ADMISSION_MANAGER (Trưởng ban)</option>
          <option value="SUPER_ADMIN">SUPER_ADMIN (Quản trị)</option>
        </select>
        <div className="flex gap-1">
          <select
            value={form.scope_type}
            onChange={(e) => setForm((p) => ({ ...p, scope_type: e.target.value }))}
            className="px-2 py-2 rounded-xl border bg-white"
          >
            <option value="ALL">ALL</option>
            <option value="FACULTY">KHOA</option>
            <option value="MAJOR">NGÀNH</option>
          </select>
          <input
            value={form.scope_value}
            onChange={(e) => setForm((p) => ({ ...p, scope_value: e.target.value }))}
            placeholder="CNTT / *"
            className="w-20 px-2 py-2 rounded-xl border"
          />
        </div>
        <button type="submit" className="bg-primary text-white font-bold rounded-xl py-2">
          + Tạo cán bộ
        </button>
      </form>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-slate-100 text-left text-xs text-slate-600">
              <th className="py-3 px-4">Họ tên</th>
              <th className="py-3 px-4">Email</th>
              <th className="py-3 px-4">Vai trò</th>
              <th className="py-3 px-4">Phạm vi</th>
              <th className="py-3 px-4">2FA</th>
              <th className="py-3 px-4 text-right">Trạng thái</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="py-3 px-4 font-medium">{u.full_name}</td>
                <td className="py-3 px-4 text-xs">{u.email}</td>
                <td className="py-3 px-4 text-xs font-semibold text-primary-dark">
                  {(u.roles || []).join(", ")}
                </td>
                <td className="py-3 px-4 text-xs">
                  {(u.scopes || []).map((s: any, i: number) => `${s.type}:${s.value}`).join(", ") || "ALL:*"}
                </td>
                <td className="py-3 px-4 text-xs">
                  {u.totp_enabled ? (
                    <span className="text-emerald-700 font-bold">Đã bật</span>
                  ) : (
                    <span className="text-slate-400">Chưa bật</span>
                  )}
                </td>
                <td className="py-3 px-4 text-right">
                  <button
                    onClick={() => toggleLock(u)}
                    className={`px-3 py-1 rounded-lg text-xs font-semibold ${
                      u.is_locked ? "bg-red-100 text-red-700" : "bg-emerald-100 text-emerald-800"
                    }`}
                  >
                    {u.is_locked ? "Đang khóa (Mở)" : "Hoạt động (Khóa)"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
