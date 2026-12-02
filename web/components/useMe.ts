"use client";

import { useCallback, useEffect, useState } from "react";

import { fetchMe } from "../lib/api.ts";
import type { Me } from "../lib/types.ts";

// The account and plan of this visitor. null while asking, or when it failed.
// refresh() asks again (after a search, after signing in).
export function useMe(): { me: Me | null; refresh: () => void } {
  const [me, setMe] = useState<Me | null>(null);
  const refresh = useCallback(() => {
    fetchMe()
      .then(setMe)
      .catch(() => {});
  }, []);
  useEffect(refresh, [refresh]);
  return { me, refresh };
}
