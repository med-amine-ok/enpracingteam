import type { MetadataRoute } from "next";
import { NAV } from "@/lib/content";

export default function sitemap(): MetadataRoute.Sitemap {
  const baseUrl = process.env.NEXT_PUBLIC_SITE_URL ?? "https://enp-racing-team.vercel.app";
  return ["", ...NAV.map((n) => n.href)].map((path) => ({
    url: `${baseUrl}${path}`,
    changeFrequency: "weekly",
    priority: path ? 0.7 : 1,
  }));
}
