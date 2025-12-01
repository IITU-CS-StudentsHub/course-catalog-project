import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // DEP-03: a self-contained server for a small, non-root runtime image.
  output: "standalone",
  poweredByHeader: false,
  async headers() {
    // Fallback headers for responses that do not pass through proxy.ts (static files, /api).
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
