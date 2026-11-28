import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Hide the floating Next.js dev badge; build and runtime errors still show.
  devIndicators: false,
  // `next build` also emits a minimal server (.next/standalone) for the container image.
  output: "standalone",
  // The video page was called Prepare before; old links keep working.
  async redirects() {
    return [{ source: "/prepare", destination: "/tips", permanent: true }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
