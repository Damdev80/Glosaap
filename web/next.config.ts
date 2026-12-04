import type { NextConfig } from "next";

const isStaticExport = process.env.GLOSA_WEB_EXPORT === "1";
const backendUrl = (
  process.env.GLOSA_API_BACKEND_URL || "http://127.0.0.1:8085"
).replace(/\/+$/, "");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  ...(isStaticExport
    ? {
        output: "export",
        images: { unoptimized: true },
      }
    : {
        async rewrites() {
          return [
            {
              source: "/api/:path*",
              destination: `${backendUrl}/api/:path*`,
            },
          ];
        },
      }),
};

export default nextConfig;
