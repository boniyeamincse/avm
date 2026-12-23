import type { NextConfig } from "next";

const apiOrigin = process.env.AVM_API_ORIGIN ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  trailingSlash: true,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${apiOrigin}/api/:path*/`,
      },
    ];
  },
};

export default nextConfig;