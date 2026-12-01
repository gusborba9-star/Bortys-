import type { NextConfig } from "next";
import { STATIC_SECURITY_HEADERS } from "./src/lib/security/headers";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // o app não usa imagens otimizadas: sem o serviço, uma porta pública a menos
  images: { unoptimized: true },
  reactStrictMode: true,
  experimental: {
    // os formulários de hoje são pequenos; ampliar só na rota que precisar
    serverActions: { bodySizeLimit: "32kb" },
  },
  async headers() {
    return [{ source: "/:path*", headers: STATIC_SECURITY_HEADERS }];
  },
};

export default nextConfig;
