import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "لقيتو · Lguitou",
    short_name: "لقيتو",
    start_url: "/ar",
    display: "standalone",
    lang: "ar-DZ",
    dir: "rtl",
    background_color: "#F5F2E9",
    theme_color: "#1B26D9",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
