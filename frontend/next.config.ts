import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Enable standalone output for Docker deployment
  // This creates a minimal server bundle in .next/standalone
  output: 'standalone',
  
  // Required for standalone to work properly
  distDir: '.next',
  
  // React compiler (optional - can be removed if causing issues)
  reactCompiler: true,
  
  // Ensure static exports work
  images: {
    unoptimized: true,
  },
};

export default nextConfig;
