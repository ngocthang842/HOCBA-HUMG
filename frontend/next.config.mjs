/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  images: {
    unoptimized: true,
  },
  async rewrites() {
    const defaultOrigin = process.env.VERCEL
      ? "http://180.93.195.189:8000"
      : "http://127.0.0.1:8000";
    const rawOrigin = process.env.BACKEND_INTERNAL_URL || defaultOrigin;
    const backendOrigin = rawOrigin.replace(/\/+$/, "");
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendOrigin}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
