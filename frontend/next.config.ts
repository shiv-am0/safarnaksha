import type { NextConfig } from "next";

// The browser calls /api/... on the frontend's own origin; Next.js forwards those requests
// to the backend. Same origin means no CORS setup. BACKEND_URL is read when the app is built
// (`next build`) or started in dev (`next dev`).
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
