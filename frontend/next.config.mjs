/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Standalone output keeps the Docker/Electron bundle small.
  output: "standalone",
};

export default nextConfig;
