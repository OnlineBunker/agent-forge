/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination:
          (process.env.NEXT_PUBLIC_API || "http://localhost:8000") +
          "/api/:path*",
      },
    ];
  },
};
module.exports = nextConfig;
