import type { NextConfig } from "next";

// The browser talks to /api/... on this app's origin and Next forwards those
// requests to the Flask backend, so no CORS setup is needed and the session
// cookie belongs to this origin.
// Admin routes (/api/admin/*) are deliberately NOT forwarded.
const backendUrl = (process.env.BACKEND_URL ?? "http://127.0.0.1:5001").replace(/\/$/, "");

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      { source: "/api/health", destination: `${backendUrl}/api/health` },
      { source: "/api/exercises", destination: `${backendUrl}/api/exercises` },
      { source: "/api/exercises/:path*", destination: `${backendUrl}/api/exercises/:path*` },
      { source: "/api/analyze", destination: `${backendUrl}/api/analyze` },
      { source: "/api/auth/:path*", destination: `${backendUrl}/api/auth/:path*` },
      { source: "/api/me", destination: `${backendUrl}/api/me` },
      { source: "/api/me/:path*", destination: `${backendUrl}/api/me/:path*` },
    ];
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          // The microphone must stay allowed for this site itself.
          { key: "Permissions-Policy", value: "microphone=(self), camera=(), geolocation=()" },
        ],
      },
    ];
  },
};

export default nextConfig;