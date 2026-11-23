import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  experimental: {
    // The dashboard renders the creator's own links, so it must be able to
    // read the response of the resource API.
    proxyTimeout: 10_000,
  },
};

export default nextConfig;
