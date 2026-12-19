/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  experimental: {
    // Allow the backend's OpenRouter request to finish before the proxy closes it.
    proxyTimeout: 150000,
  },
  async rewrites() {
    const defaultBackend = process.env.VERCEL
      ? "https://chatbot-project1-tmrv.onrender.com"
      : "http://127.0.0.1:8000";
    const backendUrl = (process.env.BACKEND_URL || defaultBackend).replace(/\/$/, "");
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
