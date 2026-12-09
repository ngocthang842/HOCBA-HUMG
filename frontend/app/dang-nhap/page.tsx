"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { apiFetch, setAuthSession } from "@/lib/api";

type TabMode = "login" | "register" | "otp" | "reset";

const STAFF_QUICK_ACCOUNTS = [
  { label: "Quản trị (Super Admin)", email: "admin@mda.edu.vn" },
  { label: "Trưởng ban TS", email: "manager@mda.edu.vn" },
  { label: "Cán bộ duyệt", email: "reviewer1@mda.edu.vn" },
  { label: "Cán bộ hỗ trợ", email: "support@mda.edu.vn" },
];

const STUDENT_3Y_ACCOUNTS = [
  { label: "1. Đinh Vân Anh (Đủ 3 lớp)", email: "thisinh@mda.edu.vn" },
  { label: "2. Ngô Quang Yên (Đủ 3 lớp)", email: "yen.nq@mda.edu.vn" },
  { label: "3. Phan Nguyễn Thành Hưng (Đủ 3 lớp)", email: "hung.pnt@mda.edu.vn" },
  { label: "4. Nguyễn Phương Ngân (3 lớp • Sửa điểm)", email: "ngan.np@mda.edu.vn", highlight: true },
  { label: "5. Nguyễn Đăng Nam (Đủ 3 lớp)", email: "nam.nd@mda.edu.vn" },
  { label: "6. Nguyễn Thành Doanh (Đủ 3 lớp)", email: "doanh.nt@mda.edu.vn" },
];

const STUDENT_1Y_ACCOUNTS = [
  { label: "7. Nguyễn Thị Yến Nhi (L12)", email: "nhi.nty@mda.edu.vn" },
  { label: "8. Nguyễn Tấn Dũng (L12)", email: "dung.nt@mda.edu.vn" },
  { label: "9. Trần Văn Tuấn Anh (L12)", email: "anh.tvt@mda.edu.vn" },
  { label: "10. Trần Nguyên Minh Ngọc (L11)", email: "ngoc.tnm@mda.edu.vn" },
  { label: "11. Đỗ Thị Thùy Trang (L11)", email: "trang.dtt@mda.edu.vn" },
  { label: "12. Lê Hùng Thiên (L10)", email: "thien.lh@mda.edu.vn" },
  { label: "13. Phạm Thị Quỳnh Anh (L10)", email: "anh.ptq@mda.edu.vn" },
];

export default function DangNhapPage() {
  const router = useRouter();
  const [mode, setMode] = useState<TabMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [otpTarget, setOtpTarget] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [devOtpHint, setDevOtpHint] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  function redirectAfterAuth(res: any) {
    setAuthSession(res.access_token, res.user);
    const roles: string[] = res.user?.roles || [];
    if (roles.some((r) => r !== "CANDIDATE")) {
      router.push("/can-bo");
    } else {
      router.push("/thi-sinh/dang-ky");
    }
  }

  async function handleEmailLogin(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await apiFetch("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          totp_code: totpCode || undefined,
        }),
      });
      redirectAfterAuth(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await apiFetch("/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password, full_name: fullName, phone }),
      });
      redirectAfterAuth(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleRequestOtp(purpose: "login" | "reset_password") {
    setError("");
    setMessage("");
    try {
      const res = await apiFetch("/auth/otp/request", {
        method: "POST",
        body: JSON.stringify({ target: otpTarget, purpose }),
      });
      setMessage("Đã gửi mã OTP (hiệu lực 10 phút).");
      if (res.dev_otp) setDevOtpHint(`Mã OTP thử nghiệm: ${res.dev_otp}`);
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function handleOtpLogin(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await apiFetch("/auth/otp/verify", {
        method: "POST",
        body: JSON.stringify({
          target: otpTarget,
          code: otpCode,
          full_name: fullName || undefined,
        }),
      });
      redirectAfterAuth(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleResetPassword(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await apiFetch("/auth/password/reset-confirm", {
        method: "POST",
        body: JSON.stringify({
          target: otpTarget,
          code: otpCode,
          new_password: newPassword,
        }),
      });
      setMessage("Đặt lại mật khẩu thành công! Bạn có thể đăng nhập ngay.");
      setMode("login");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleGoogleQuickLogin() {
    setError("");
    setLoading(true);
    try {
      const demoEmail = email || "thisinh.google@gmail.com";
      const res = await apiFetch("/auth/google", {
        method: "POST",
        body: JSON.stringify({
          email: demoEmail,
          full_name: fullName || "Thí sinh Google",
          google_sub: `google-${demoEmail}`,
        }),
      });
      redirectAfterAuth(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleQuickLogin(targetEmail: string) {
    setMode("login");
    setEmail(targetEmail);
    setPassword("Mda@2026!");
    setError("");
    setLoading(true);
    try {
      const res = await apiFetch("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: targetEmail,
          password: "Mda@2026!",
        }),
      });
      redirectAfterAuth(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-lg mx-auto px-4 py-8">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-5">
        <div className="text-center">
          <h1 className="text-xl font-bold text-primary-dark">
            Đăng nhập / Đăng ký xét tuyển MDA
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Hỗ trợ Email, Số điện thoại + OTP hoặc Tài khoản Google
          </p>
        </div>

        {/* Mode Tabs */}
        <div className="grid grid-cols-3 gap-1 bg-slate-100 p-1 rounded-xl text-xs font-semibold">
          <button
            onClick={() => setMode("login")}
            className={`py-2 rounded-lg transition ${
              mode === "login" ? "bg-white text-primary shadow-sm" : "text-slate-600"
            }`}
          >
            Email & Mật khẩu
          </button>
          <button
            onClick={() => setMode("otp")}
            className={`py-2 rounded-lg transition ${
              mode === "otp" ? "bg-white text-primary shadow-sm" : "text-slate-600"
            }`}
          >
            SĐT + OTP
          </button>
          <button
            onClick={() => setMode("register")}
            className={`py-2 rounded-lg transition ${
              mode === "register" ? "bg-white text-primary shadow-sm" : "text-slate-600"
            }`}
          >
            Tạo tài khoản
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium">
            {error}
          </div>
        )}
        {message && (
          <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-medium">
            {message}
          </div>
        )}
        {devOtpHint && (
          <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs font-mono">
            {devOtpHint}
          </div>
        )}

        {mode === "login" && (
          <form onSubmit={handleEmailLogin} className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="email@example.com"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Mật khẩu</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-500 mb-1">
                Mã xác thực 2 bước (chỉ dành cho Quản trị/Trưởng ban nếu đã bật)
              </label>
              <input
                type="text"
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                placeholder="6 chữ số (nếu có)"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setMode("reset")}
                className="text-xs text-primary hover:underline"
              >
                Quên mật khẩu?
              </button>
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-primary hover:bg-primary-dark text-white font-semibold py-2.5 rounded-xl transition"
            >
              {loading ? "Đang xử lý..." : "Đăng nhập"}
            </button>
          </form>
        )}

        {mode === "register" && (
          <form onSubmit={handleRegister} className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Họ và tên thí sinh</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Nguyễn Văn An"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="email@example.com"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Số điện thoại</label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="098xxxxxxx"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Mật khẩu (tối thiểu 6 ký tự)</label>
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-accent hover:bg-accent-dark text-white font-semibold py-2.5 rounded-xl transition"
            >
              {loading ? "Đang tạo tài khoản..." : "Đăng ký tài khoản thí sinh"}
            </button>
          </form>
        )}

        {mode === "otp" && (
          <form onSubmit={handleOtpLogin} className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Số điện thoại hoặc Email
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  required
                  value={otpTarget}
                  onChange={(e) => setOtpTarget(e.target.value)}
                  placeholder="0988123456"
                  className="flex-1 px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
                />
                <button
                  type="button"
                  onClick={() => handleRequestOtp("login")}
                  className="px-3 py-2 rounded-xl bg-primary-light text-primary font-semibold text-xs whitespace-nowrap"
                >
                  Lấy mã OTP
                </button>
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Mã OTP (6 số)</label>
              <input
                type="text"
                required
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value)}
                placeholder="123456"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-primary hover:bg-primary-dark text-white font-semibold py-2.5 rounded-xl transition"
            >
              Xác nhận OTP & Đăng nhập
            </button>
          </form>
        )}

        {mode === "reset" && (
          <form onSubmit={handleResetPassword} className="space-y-3.5">
            <div className="text-xs font-semibold text-slate-700">Khôi phục mật khẩu bằng mã OTP</div>
            <div className="flex gap-2">
              <input
                type="text"
                required
                value={otpTarget}
                onChange={(e) => setOtpTarget(e.target.value)}
                placeholder="Nhập Email hoặc SĐT"
                className="flex-1 px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
              <button
                type="button"
                onClick={() => handleRequestOtp("reset_password")}
                className="px-3 py-2 rounded-xl bg-primary-light text-primary font-semibold text-xs"
              >
                Gửi OTP
              </button>
            </div>
            <input
              type="text"
              required
              value={otpCode}
              onChange={(e) => setOtpCode(e.target.value)}
              placeholder="Mã OTP 6 số"
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
            />
            <input
              type="password"
              required
              minLength={6}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Mật khẩu mới (tối thiểu 6 ký tự)"
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
            />
            <button
              type="submit"
              className="w-full bg-primary text-white font-semibold py-2.5 rounded-xl text-sm"
            >
              Đặt lại mật khẩu
            </button>
          </form>
        )}

        <div className="relative flex py-1 items-center">
          <div className="flex-grow border-t border-slate-200" />
          <span className="shrink mx-3 text-xs text-slate-400">hoặc</span>
          <div className="flex-grow border-t border-slate-200" />
        </div>

        <button
          type="button"
          onClick={handleGoogleQuickLogin}
          className="w-full py-2.5 px-4 rounded-xl border border-slate-300 hover:bg-slate-50 text-sm font-medium text-slate-700 flex items-center justify-center gap-2 transition"
        >
          <span>Tiếp tục với tài khoản Google</span>
        </button>

        {/* Đăng nhập nhanh 1 chạm: 4 vai trò Cán bộ + 13 bộ Học sinh (25 ảnh thật) */}
        <div className="pt-3.5 border-t border-slate-200 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-primary-dark">
              Đăng nhập nhanh 1 chạm (Mật khẩu: <code className="text-primary">Mda@2026!</code>)
            </span>
            <span className="text-[10px] text-slate-400">Bấm tên để vào thẳng</span>
          </div>

          <div>
            <div className="text-[11px] font-semibold text-slate-500 mb-1.5">
              Cổng Cán bộ &amp; Quản trị:
            </div>
            <div className="flex flex-wrap gap-1.5">
              {STAFF_QUICK_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  disabled={loading}
                  onClick={() => handleQuickLogin(acc.email)}
                  className="text-[11px] px-2.5 py-1 rounded-lg bg-indigo-50 hover:bg-primary hover:text-white text-primary-dark border border-indigo-200 font-semibold transition"
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-semibold text-slate-500 mb-1.5">
              6 Bộ Học sinh đủ 3 năm Lớp 10–11–12 (18 ảnh học bạ thật):
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
              {STUDENT_3Y_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  disabled={loading}
                  onClick={() => handleQuickLogin(acc.email)}
                  className={`text-left text-[11px] px-2.5 py-1.5 rounded-lg border font-medium transition truncate ${
                    acc.highlight
                      ? "bg-amber-50 hover:bg-amber-100 text-amber-900 border-amber-300"
                      : "bg-sky-50/70 hover:bg-primary-light hover:text-primary text-slate-800 border-sky-200"
                  }`}
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-semibold text-slate-500 mb-1.5">
              7 Bộ Học sinh lẻ 1 năm (7 ảnh học bạ thật còn lại):
            </div>
            <div className="flex flex-wrap gap-1.5">
              {STUDENT_1Y_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  disabled={loading}
                  onClick={() => handleQuickLogin(acc.email)}
                  className="text-[11px] px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-primary-light hover:text-primary text-slate-700 border border-slate-200 transition"
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
