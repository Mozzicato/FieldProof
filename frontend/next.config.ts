import type { NextConfig } from "next";

// FieldProof's UI is a client application over the FastAPI backend, so the
// server-component caching features are not used.
const nextConfig: NextConfig = {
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
